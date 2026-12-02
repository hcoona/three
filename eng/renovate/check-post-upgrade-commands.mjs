import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [cliEntry, repositoryPath, globalPath] = process.argv.slice(2);
const cliUrl = pathToFileURL(resolve(cliEntry));
const requireFromRenovate = createRequire(cliUrl);
const { getOptions } = await import(new URL('./config/options/index.js', cliUrl));
const { getAllowedParents } = await import(new URL('./config/options/scopes.js', cliUrl));
const taskOption = getOptions().find((option) => option.name === 'postUpgradeTasks');
const taskParents = taskOption && getAllowedParents(taskOption);
if (!taskParents?.includes('.') || !taskParents.includes('packageRules')) {
  throw new Error('Unexpected postUpgradeTasks scopes in the locked Renovate CLI.');
}

// These global options contain complete repo configs. Other objects such as
// customDatasources and manager-specific data are not configuration scopes.
const configObjects = new Set(taskParents.filter((parent) => parent !== '.'));
configObjects.add('force');
configObjects.add('onboardingConfig');
const configArrays = new Set(['packageRules', 'repositories']);

// Renovate uses the installed RE2 addon when available and RegExp otherwise.
let Regex = RegExp;
try {
  const RE2 = requireFromRenovate('re2');
  new RE2('.*').test('ready');
  Regex = RE2;
} catch {
  // Mirror Renovate's fallback when the optional native addon cannot load.
}

const { default: globalExport } = await import(pathToFileURL(resolve(globalPath)));
const globalConfig = typeof globalExport === 'function' ? await globalExport() : globalExport;
const repositoryConfig = JSON.parse(await readFile(repositoryPath, 'utf8'));

const patterns = (globalConfig.allowedCommands ?? []).map((pattern, index) => {
  try {
    return new Regex(pattern);
  } catch (error) {
    throw new Error(`${globalPath}: allowedCommands[${index}] is invalid: ${error.message}`, {
      cause: error,
    });
  }
});

function checkCommands(config, location) {
  for (const [index, command] of (config.postUpgradeTasks?.commands ?? []).entries()) {
    const label = `${location}.postUpgradeTasks.commands[${index}]`;
    // Renovate skips empty commands and authorizes templates after expansion.
    if (command === '') continue;
    if (command.includes('{{')) {
      console.warn(`${label}: Renovate checks this template's expanded value at runtime.`);
    } else if (!patterns.some((pattern) => pattern.test(command))) {
      console.error(`${label}: ${JSON.stringify(command)} does not match ${globalPath} allowedCommands.`);
      process.exitCode = 1;
    }
  }
}

function checkConfig(config, file, scope = '') {
  const location = scope ? `${file}: ${scope}` : file;
  checkCommands(config, location);
  for (const [key, value] of Object.entries(config)) {
    const child = scope ? `${scope}.${key}` : key;
    if (configArrays.has(key) && Array.isArray(value)) {
      for (const [index, item] of value.entries()) {
        if (item && typeof item === 'object' && !Array.isArray(item)) {
          checkConfig(item, file, `${child}[${index}]`);
        }
      }
    } else if (configObjects.has(key) && value && typeof value === 'object' && !Array.isArray(value)) {
      checkConfig(value, file, child);
    }
  }
}

checkConfig(globalConfig, globalPath);
checkConfig(repositoryConfig, repositoryPath);
