// Exercise the locked Renovate rule and branch generators with the repository config.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';

const cli = pathToFileURL(resolve(process.env.RENOVATE_CLI));
const { getConfig } = await import(new URL('./config/defaults.js', cli));
const { GlobalConfig } = await import(new URL('./config/global.js', cli));
const { applyDatasourceDefaultConfig, getManagerConfig } = await import(new URL('./config/index.js', cli));
const { resolveConfigPresets } = await import(new URL('./config/presets/index.js', cli));
const { mergeChildConfig } = await import(new URL('./config/utils.js', cli));
const { api: nuget } = await import(new URL('./modules/versioning/nuget/index.js', cli));
const { applyPackageRules } = await import(new URL('./util/package-rules/index.js', cli));
const { getManagerPackageFiles } = await import(new URL('./workers/repository/extract/manager-files.js', cli));
const { branchifyUpgrades } = await import(new URL('./workers/repository/updates/branchify.js', cli));
GlobalConfig.set({ localDir: process.cwd(), platform: 'local', dryRun: 'extract' });
const repositoryConfig = JSON.parse(await readFile('renovate.json', 'utf8'));
const { config } = await resolveConfigPresets(repositoryConfig);
const defaults = mergeChildConfig(getConfig(), config);

// Supply available updates at the lookup boundary; Renovate decides which branches they belong to.
function release(newVersion, options) {
  return { updateType: 'patch', newVersion, newValue: newVersion, ...options };
}

function dep(depName, datasource, currentValue, newVersion, { packageName = depName, ...update } = {}) {
  return {
    depName,
    packageName,
    depType: datasource === 'nuget' ? 'nuget' : undefined,
    datasource,
    currentValue,
    updates: [release(newVersion, update)],
  };
}

function file(packageFile, ...deps) {
  return { packageFile, deps };
}

// Keep the managers' own dependency types and lockfile associations, including workspace inheritance.
async function manifests(manager, candidates) {
  const files = await getManagerPackageFiles({
    ...getManagerConfig(defaults, manager),
    manager,
    fileList: Object.keys(candidates),
  });
  for (const { packageFile, deps } of files) {
    for (const dependency of deps) {
      const update = candidates[packageFile][dependency.depName];
      dependency.updates = update ? [{ ...update }] : [];
    }
  }
  return files;
}

async function propose(packageFiles) {
  const { branches } = await branchifyUpgrades({ ...defaults, errors: [], warnings: [] }, packageFiles);
  return Object.groupBy(branches, (branch) => (branch.isLockFileMaintenance ? 'maintenance' : 'updates'));
}

function checkSubjects(branch, expected) {
  assert.equal(branch.prTitle, expected);
  assert.equal(branch.commitMessage, expected);
  const lint = spawnSync('./node_modules/.bin/commitlint', ['--strict', '--config', 'commitlint.config.ts'], {
    input: `${branch.prTitle}\n`,
    encoding: 'utf8',
  });
  assert.equal(lint.status, 0, `${expected}\n${lint.stdout}\n${lint.stderr}`);
}

async function checkSingleProposal(packageFiles, expected) {
  const { updates } = await propose(packageFiles);
  assert.equal(updates.length, 1);
  checkSubjects(updates[0], expected);
}

function checkBatch(updates, groupName, members, { minimum = 1, native = true, task } = {}) {
  const branch = updates.find((candidate) => candidate.groupName === groupName);
  assert.deepEqual(branch?.upgrades.map(({ depName }) => depName).sort(), members, groupName);
  assert.equal(branch.minimumGroupSize, minimum, groupName);
  assert.equal(branch.recreateClosed, true, groupName);
  checkSubjects(branch, `chore(deps): Update ${groupName}`);
  for (const { depName, skipArtifactsUpdate, postUpgradeTasks } of branch.upgrades) {
    assert.equal(skipArtifactsUpdate, !native, depName);
    if (task) assert.ok(postUpgradeTasks.commands.includes(task), `${depName}: ${task}`);
  }
  return branch;
}

const props = 'Directory.Packages.props';
const renderer = 'src/public/lib/hexo-renderer-asciidoc';
const digest = { updateType: 'digest', newDigest: 'a'.repeat(40) };
const projection = 'uv run --no-project python eng/scripts/sync_python_version.py --write';

test('Ubuntu major title and commit', async () => {
  const ubuntu = dep('ubuntu', 'docker', '24.04', '26.04', { updateType: 'major', newMajor: 26 });
  await checkSingleProposal(
    { mise: [file('mise.toml', ubuntu)] },
    'chore(deps): Update Dependency Ubuntu to Version 26',
  );
});

test('Tokenizers major update waits for late wheels and passes Commitlint', async () => {
  const tokenizers = dep('tokenizers', 'pypi', '0.23.3', '1.0.0', { updateType: 'major', newMajor: 1 });
  const { updates } = await propose({ pep621: [file('pyproject.toml', tokenizers)] });
  assert.equal(updates.length, 1);
  checkSubjects(updates[0], 'chore(deps): Update Dependency Tokenizers to Version 1');
  assert.equal(updates[0].upgrades[0].minimumReleaseAge, '4 days');
});

test('long Go module major title and commit', async () => {
  const name = 'github.com/editorconfig-checker/editorconfig-checker/v3/cmd/editorconfig-checker';
  const checker = dep(`go:${name}`, 'go', '3.4.0', '4.0.0', { packageName: name, updateType: 'major', newMajor: 4 });
  await checkSingleProposal(
    { mise: [file('mise.toml', checker)] },
    'chore(deps): Update Dependency Editorconfig Checker to Version 4',
  );
});

test('SVG-Edit minor title and commit', async () => {
  const script = 'src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/Update-LocalSvgEditor.ps1';
  const editor = dep('svgedit', 'npm', '7.4.0', '7.5.0', { updateType: 'minor', newMajor: 7 });
  await checkSingleProposal(
    { regex: [file(script, editor)] },
    'chore(deps): Update Dependency SVG-Edit to Version 7.5.0',
  );
});

for (const [name, depNames] of [
  ['NuGet client patches reach one native restore candidate', ['NuGet.Credentials', 'NuGet.Protocol']],
  ['A NuGet client patch can reach native restore on its own', ['NuGet.Protocol']],
]) {
  test(name, async () => {
    const { updates } = await propose({
      nuget: [file(props, ...depNames.map((depName) => dep(depName, 'nuget', '8.0.0', '8.0.1')))],
    });
    assert.equal(updates.length, 1, `Expected one branch for ${depNames.join(', ')}`);
    checkBatch(updates, '.NET Dependencies', depNames);
  });
}

test('Repository pins, mise tools, Python and Ruby update independently', async () => {
  const image = 'mcr.microsoft.com/devcontainers/base';
  const checkout = dep('actions/checkout', 'github-tags', 'v7.0.1', 'v7.0.1', digest);
  const go = release('1.27.5', { newValue: 'latest', isLockfileUpdate: true });
  const python = release('3.14.11', { newValue: '3.14', isLockfileUpdate: true });
  const rspec = release('3.13.2');
  const { updates } = await propose({
    'github-actions': [file('.github/workflows/ci.yml', checkout)],
    devcontainer: [
      file('.devcontainer/devcontainer.json', dep(image, 'docker', '2.0.0', '2.1.0', { updateType: 'minor' })),
    ],
    mise: await manifests('mise', { 'mise.toml': { go, python }, [`${renderer}/.mise.toml`]: { go } }),
    bundler: await manifests('bundler', {
      'src/public/lib/asciidoctor-latexmath/Gemfile': { rake: release('13.3.1'), rspec },
      'tests/private/app/workflow-delivery/Native/Ruby/Gemfile': { rspec },
    }),
  });
  assert.equal(updates.length, 6);
  const pins = checkBatch(updates, 'Repository Tooling', ['actions/checkout', image]);
  for (const pin of pins.upgrades) assert.deepEqual(pin.postUpgradeTasks.commands, []);
  assert.equal(checkBatch(updates, 'Mise Tools', ['go']).packageFile, 'mise.toml');
  assert.equal(checkBatch(updates, 'Hexo Mise Tools', ['go']).packageFile, `${renderer}/.mise.toml`);
  checkBatch(updates, 'Python Runtime', ['python'], { task: projection });
  checkBatch(updates, 'Ruby Dependencies', ['rake', 'rspec']);
  checkBatch(updates, 'Workflow Delivery Ruby Dependencies', ['rspec']);
});

const ciWorkflow = '.github/workflows/ci.yml';
const renovateWorkflow = '.github/workflows/renovate.yml';

function miseWorkflows(candidates) {
  return manifests('github-actions', { [ciWorkflow]: candidates, [renovateWorkflow]: candidates });
}

test('Action digests do not apply to version inputs before lookup', async () => {
  const manager = getManagerConfig(defaults, 'github-actions');
  for (const packageFile of [ciWorkflow, renovateWorkflow]) {
    const [{ deps }] = await manifests('github-actions', { [packageFile]: {} });
    const expected = { 'jdx/mise': false, 'jdx/mise-action': true, 'actions/checkout': true };
    if (packageFile === ciWorkflow) expected.node = false;
    for (const [name, pinDigests] of Object.entries(expected)) {
      const dependency = deps.find(({ depName }) => depName === name);
      assert.equal(dependency?.depType, pinDigests ? 'action' : 'uses-with', name);
      const input = await applyDatasourceDefaultConfig({ ...manager, packageFile, ...dependency });
      const policy = await applyPackageRules(input, 'pre-lookup');
      assert.equal(policy.enabled, true, name);
      assert.equal(policy.pinDigests, pinDigests, name);
      assert.equal(policy.minimumReleaseAge, '3 days', name);
      if (name === 'node') assert.notEqual(policy.groupName, 'Mise CLI');
    }
  }
});

test('Mise CLI pins update together apart from the setup action', async () => {
  const version = '2026.12.1';
  const files = await miseWorkflows({
    'jdx/mise': release(version, { updateType: 'minor' }),
    'jdx/mise-action': digest,
  });
  const names = files.flatMap(({ deps }) => deps.map(({ depName }) => depName));
  const pins = (pkg) => names.filter((name) => name === pkg);
  const { updates } = await propose({ 'github-actions': files });
  assert.equal(updates.length, 2);
  const mise = checkBatch(updates, 'Mise CLI', pins('jdx/mise'));
  const action = checkBatch(updates, 'Repository Tooling', pins('jdx/mise-action'));
  assert.deepEqual(new Set(mise.upgrades.map((pin) => pin.packageFile)), new Set([ciWorkflow, renovateWorkflow]));
  assert.equal(new Set(mise.upgrades.map((pin) => pin.currentValue)).size, 1);
  for (const pin of mise.upgrades) {
    assert.equal(pin.newValue, version);
    assert.equal(pin.minimumReleaseAge, '3 days');
  }
  for (const pin of action.upgrades) {
    assert.match(pin.currentDigest, /^[a-f0-9]{40}$/);
    assert.equal(pin.newDigest, digest.newDigest);
    assert.equal(pin.minimumReleaseAge, null);
  }
});

test('Mise CLI year rollovers keep a grouped title and commit', async () => {
  const major = release('2027.1.1', { updateType: 'major', newMajor: 2027 });
  await checkSingleProposal(
    { 'github-actions': await miseWorkflows({ 'jdx/mise': major }) },
    'chore(deps): Update Mise CLI (Major)',
  );
});

test('Standalone npm and scripts stay outside pnpm and uv batches', async () => {
  const pnpm = release('12.29.1');
  const hexo = release('8.1.3');
  const site = `${renderer}/examples/hexo-site/package.json`;
  const { updates } = await propose({
    npm: await manifests('npm', {
      'eng/renovate/package.json': { renovate: release('45.30.3') },
      'package.json': { '@commitlint/cli': release('21.0.1') },
      'pnpm-workspace.yaml': { prettier: release('3.10.3') },
      [`${renderer}/package.json`]: { hexo },
      [site]: { hexo, node: release('22.22.1') },
    }),
    mise: await manifests('mise', {
      'mise.toml': { pnpm, uv: release('0.13.16') },
      [`${renderer}/.mise.toml`]: { pnpm },
    }),
    pep621: await manifests('pep621', { 'pyproject.toml': { pytest: release('9.0.1') } }),
    pep723: await manifests('pep723', { 'eng/scripts/check_reuse_licenses.py': { reuse: release('6.3.1') } }),
  });
  assert.equal(updates.length, 5);
  const standalone = checkBatch(updates, 'Renovate CLI', ['renovate']);
  const scripts = checkBatch(updates, 'Python Scripts', ['reuse']);
  assert.deepEqual(standalone.postUpgradeTasks.commands, []);
  assert.deepEqual(scripts.postUpgradeTasks.commands, []);
  const locks = { task: 'mise run --skip-tools --force update-pnpm-lockfiles' };
  checkBatch(updates, 'JavaScript Dependencies', ['@commitlint/cli', 'hexo', 'pnpm', 'pnpm', 'prettier'], locks);
  const demo = checkBatch(updates, 'Hexo Demo Ecosystem', ['hexo', 'node'], locks);
  assert.ok(demo.upgrades.every(({ packageFile }) => packageFile === site));
  const python = checkBatch(updates, 'Python Dependencies', ['pytest', 'uv'], {
    task: 'mise run --skip-tools --force update-uv-lock',
  });
  const uvUpdate = python.upgrades.find((upgrade) => upgrade.depName === 'uv');
  assert.ok(uvUpdate.postUpgradeTasks.commands.includes(projection));
});

async function proposeDotnetTools(catalogVersion) {
  const nbgv = release('3.11.203-beta');
  return propose({
    nuget: await manifests('nuget', {
      [props]: { 'NuGet.Protocol': release('8.0.2') },
      '.config/dotnet-tools.json': { cyclonedx: release('6.3.3'), nbgv },
      'Directory.Build.props': { 'Nerdbank.GitVersioning': nbgv },
    }),
    npm: await manifests('npm', {
      'package.json': {},
      'pnpm-workspace.yaml': { 'nerdbank-gitversioning': release(catalogVersion) },
    }),
  });
}

test('Local .NET tools stay separate except for NBGV', async () => {
  const { updates } = await proposeDotnetTools('3.11.203-beta');
  assert.equal(updates.length, 3);
  checkBatch(updates, '.NET Dependencies', ['NuGet.Protocol']);
  checkBatch(updates, '.NET Tools', ['cyclonedx']);
  checkBatch(updates, 'Nerdbank.GitVersioning', ['Nerdbank.GitVersioning', 'nbgv', 'nerdbank-gitversioning'], {
    minimum: 3,
  });
});

test('NBGV cannot mix NuGet and npm releases to satisfy the three pins', async () => {
  const { updates } = await proposeDotnetTools('3.11.204-beta');
  const groups = updates.filter((branch) => branch.groupName === 'Nerdbank.GitVersioning');
  assert.deepEqual(groups.map((branch) => branch.upgrades.length).sort(), [1, 2]);
  for (const branch of groups) assert.ok(branch.upgrades.length < branch.minimumGroupSize);
});

const csharp = 'Microsoft.CodeAnalysis.CSharp';
const workspaces = 'Microsoft.CodeAnalysis.CSharp.Workspaces';

test('Roslyn admits only a matching 5.12 servicing pair', async () => {
  // The same parsed release can be written differently in a NuGet range.
  const pair = [
    dep(csharp, 'nuget', '5.12.0', '5.12.1'),
    dep(workspaces, 'nuget', '[5.12.0,5.13.0)', '5.12.1', { newValue: '[5.12.1,5.13.0)' }),
  ];
  const candidates = ['5.11.9', '5.12.0', '5.12.1', '5.12.2', '5.13.0'];
  for (const pkg of pair) {
    const { allowedVersions } = await applyPackageRules({ ...defaults, manager: 'nuget', packageFile: props, ...pkg });
    const allowed = candidates.filter((version) => nuget.matches(version, allowedVersions));
    assert.deepEqual(allowed, ['5.12.0', '5.12.1', '5.12.2'], pkg.depName);
  }
  const { updates } = await propose({
    nuget: [
      file(props, ...pair, dep(`${csharp}.Scripting`, 'nuget', '5.12.0', '5.12.1')),
      file('Directory.Build.props', dep(csharp, 'nuget', '5.12.0', '5.12.1')),
    ],
  });
  assert.equal(updates.length, 2);
  const roslyn = checkBatch(updates, 'Roslyn Compiler Packages', [csharp, workspaces], { minimum: 2 });
  assert.ok(roslyn.upgrades.every(({ packageFile }) => packageFile === props));
  checkBatch(updates, '.NET Dependencies', [csharp, `${csharp}.Scripting`]);
});

test('Mismatched Roslyn patches cannot satisfy the pair minimum', async () => {
  const { updates } = await propose({
    nuget: [file(props, dep(csharp, 'nuget', '5.12.0', '5.12.1'), dep(workspaces, 'nuget', '5.12.0', '5.12.2'))],
  });
  assert.deepEqual(updates.map((branch) => branch.newVersion).sort(), ['5.12.1', '5.12.2']);
  for (const branch of updates) {
    assert.equal(branch.upgrades.length, 1);
    assert.equal(branch.minimumGroupSize, 2);
  }
});

test('A Roslyn alert can open anytime apart from its peer and maintenance', async () => {
  const fix = dep(csharp, 'nuget', '5.12.0', '5.12.1', { isVulnerabilityAlert: true, newMajor: 5 });
  const { updates, maintenance } = await propose({
    nuget: [file(props, fix, dep(workspaces, 'nuget', '5.12.0', '5.12.1'))],
  });
  assert.equal(updates.length, 2);
  const alert = updates.find((branch) => branch.isVulnerabilityAlert);
  assert.equal(alert.upgrades.length, 1);
  assert.equal(alert.depName, csharp);
  assert.ok(!alert.groupName);
  assert.equal(alert.minimumGroupSize, 1);
  assert.deepEqual(alert.schedule, ['at any time']);
  checkBatch(updates, 'Roslyn Compiler Packages', [workspaces], { minimum: 2 });
  assert.equal(maintenance.length, 1);
  const types = maintenance[0].upgrades.map(({ updateType }) => updateType);
  assert.deepEqual(types, ['lockFileMaintenance']);
});

test('HK runtime and schema share a recurring title and commit', async () => {
  const nested = `${renderer}/.mise.toml`;
  const schema = 'src/private/lib/hk/Config.pkl';
  const { updates } = await propose({
    mise: await manifests('mise', {
      'mise.toml': { 'aqua:jdx/hk': release('2.16.1', { isSingleVersion: true }) },
      [nested]: { 'aqua:jdx/hk': release('2.16.1', { newValue: 'latest', isLockfileUpdate: true }) },
    }),
    regex: [file(schema, dep('jdx/hk', 'github-releases', '2.16.0', '2.16.1', { isSingleVersion: true }))],
  });
  assert.equal(updates.length, 1);
  const branch = checkBatch(updates, 'HK Runtime and Schema', ['aqua:jdx/hk', 'aqua:jdx/hk', 'jdx/hk']);
  assert.deepEqual(branch.upgrades.map(({ packageFile }) => packageFile).sort(), ['mise.toml', schema, nested]);
});

test('APM tags and digests share a deployment', async () => {
  const plugin = 'microsoft/win-dev-skills/plugins/winui';
  const tag = dep(plugin, 'github-tags', 'v0.7.1', 'v0.7.2', { packageName: 'microsoft/win-dev-skills' });
  const ref = dep('plugins/dotnet-test', 'github-digest', 'main', 'main', { packageName: 'dotnet/skills', ...digest });
  const { updates } = await propose({
    apm: [file('apm.yml', tag)],
    regex: [file('apm.yml', ref)],
  });
  assert.equal(updates.length, 1);
  checkBatch(updates, 'APM Plugins', [plugin, 'plugins/dotnet-test'], {
    native: false,
    task: 'bash eng/renovate/update-apm-artifacts.sh',
  });
});

for (const [name, loggingMajor, expected] of [
  ['grouped major title and commit', 11, 'chore(deps): Update Microsoft.Extensions Packages to Version 11 (Major)'],
  [
    'grouped different major versions retain a title-case discriminator',
    12,
    'chore(deps): Update Microsoft.Extensions Packages (Major)',
  ],
]) {
  test(name, async () => {
    const major = (pkg, newMajor) =>
      dep(`Microsoft.Extensions.${pkg}`, 'nuget', '10.0.0', `${newMajor}.0.0`, { updateType: 'major', newMajor });
    await checkSingleProposal({ nuget: [file(props, major('Hosting', 11), major('Logging', loggingMajor))] }, expected);
  });
}
