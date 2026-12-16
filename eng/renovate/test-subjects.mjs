// Exercise the locked Renovate rule and branch generators with the repository config.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';

const cli = pathToFileURL(resolve(process.env.RENOVATE_CLI));
const { getConfig } = await import(new URL('./config/defaults.js', cli));
const { mergeChildConfig } = await import(new URL('./config/utils.js', cli));
const { applyPackageRules } = await import(new URL('./util/package-rules/index.js', cli));
const { branchifyUpgrades } = await import(new URL('./workers/repository/updates/branchify.js', cli));
const { generateBranchConfig } = await import(new URL('./workers/repository/updates/generate.js', cli));
const repositoryConfig = JSON.parse(await readFile('renovate.json', 'utf8'));
const defaults = mergeChildConfig(getConfig(), repositoryConfig);

async function upgrade({
  depName,
  packageName = depName,
  manager,
  packageFile,
  datasource,
  newMajor,
  newVersion,
  updateType = 'major',
}) {
  let result = {
    ...defaults,
    depName,
    packageName,
    manager,
    packageFile,
    datasource,
    updateType,
    isMajor: updateType === 'major',
    isSingleVersion: true,
    newMajor,
    newVersion,
    newValue: newVersion,
    semanticCommits: 'enabled',
    semanticCommitType: 'chore',
    semanticCommitScope: 'deps',
  };
  result = await applyPackageRules(result, 'datasource-merge');
  result = mergeChildConfig(result, result[updateType]);
  return await applyPackageRules(result, 'update-type-merge');
}

function checkSubjects(upgrades, expected) {
  const result = generateBranchConfig(upgrades);
  for (const subject of [result.prTitle, result.commitMessage]) {
    assert.equal(subject, expected);
    const lint = spawnSync('./node_modules/.bin/commitlint', ['--strict', '--config', 'commitlint.config.ts'], {
      input: `${subject}\n`,
      encoding: 'utf8',
    });
    assert.equal(lint.status, 0, `${subject}\n${lint.stdout}\n${lint.stderr}`);
  }
}

test('Ubuntu major title and commit', async () => {
  checkSubjects(
    [
      await upgrade({
        depName: 'ubuntu',
        manager: 'mise',
        packageFile: 'mise.toml',
        datasource: 'docker',
        newMajor: 26,
        newVersion: '26.04',
      }),
    ],
    'chore(deps): Update Dependency Ubuntu to Version 26',
  );
});

test('long Go module major title and commit', async () => {
  const depName = 'go:github.com/editorconfig-checker/editorconfig-checker/v3/cmd/editorconfig-checker';
  checkSubjects(
    [
      await upgrade({
        depName,
        packageName: depName.slice(3),
        manager: 'mise',
        packageFile: 'mise.toml',
        datasource: 'go',
        newMajor: 4,
        newVersion: '4.0.0',
      }),
    ],
    'chore(deps): Update Dependency Editorconfig Checker to Version 4',
  );
});

test('SVG-Edit minor title and commit', async () => {
  checkSubjects(
    [
      await upgrade({
        depName: 'svgedit',
        manager: 'custom.regex',
        packageFile: 'src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/Update-LocalSvgEditor.ps1',
        datasource: 'npm',
        newMajor: 7,
        newVersion: '7.5.0',
        updateType: 'minor',
      }),
    ],
    'chore(deps): Update Dependency SVG-Edit to Version 7.5.0',
  );
});

for (const [name, depNames] of [
  ['NuGet client patches reach one native restore candidate', ['NuGet.Credentials', 'NuGet.Protocol']],
  ['A NuGet client patch can reach native restore on its own', ['NuGet.Protocol']],
]) {
  test(name, async () => {
    const { branches } = await branchifyUpgrades(
      { ...defaults, errors: [], warnings: [], semanticCommits: 'enabled' },
      {
        nuget: [
          {
            packageFile: 'Directory.Packages.props',
            deps: depNames.map((depName) => ({
              depName,
              packageName: depName,
              depType: 'nuget',
              datasource: 'nuget',
              currentValue: '8.0.0',
              updates: [{ updateType: 'patch', newVersion: '8.0.1', newValue: '8.0.1' }],
            })),
          },
        ],
      },
    );
    const updates = branches.filter(({ isLockFileMaintenance }) => !isLockFileMaintenance);
    assert.equal(updates.length, 1, `Expected one branch for ${depNames.join(', ')}`);
    const [branch] = updates;
    assert.deepEqual(branch.upgrades.map(({ depName }) => depName).sort(), depNames);
    assert.ok(branch.minimumGroupSize <= depNames.length, 'The available updates must be enough to open the branch');
    assert.ok(branch.upgrades.every(({ skipArtifactsUpdate }) => !skipArtifactsUpdate));
  });
}

test('grouped major title and commit', async () => {
  const entries = ['Microsoft.Extensions.Hosting', 'Microsoft.Extensions.Logging'].map((depName) =>
    upgrade({
      depName,
      manager: 'nuget',
      packageFile: 'Directory.Packages.props',
      datasource: 'nuget',
      newMajor: 11,
      newVersion: '11.0.0',
    }),
  );
  checkSubjects(await Promise.all(entries), 'chore(deps): Update Microsoft.Extensions Packages to Version 11 (Major)');
});

test('grouped different major versions retain a title-case discriminator', async () => {
  const entries = [
    { depName: 'Microsoft.Extensions.Hosting', newMajor: 11, newVersion: '11.0.0' },
    { depName: 'Microsoft.Extensions.Logging', newMajor: 12, newVersion: '12.0.0' },
  ].map((item) => upgrade({ ...item, manager: 'nuget', packageFile: 'Directory.Packages.props', datasource: 'nuget' }));
  checkSubjects(await Promise.all(entries), 'chore(deps): Update Microsoft.Extensions Packages (Major)');
});
