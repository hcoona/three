import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [cliEntry, repositoryPath, globalPath] = process.argv.slice(2);
const requireFromRenovate = createRequire(resolve(cliEntry));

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

for (const [config, location] of [
  [globalConfig, globalPath],
  [repositoryConfig, repositoryPath],
]) {
  checkCommands(config, location);
  for (const [index, rule] of (config.packageRules ?? []).entries()) {
    checkCommands(rule, `${location}: packageRules[${index}]`);
  }
}
