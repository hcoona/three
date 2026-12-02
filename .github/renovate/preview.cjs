// The local platform reads manifests from disk and stops after dependency lookup.
const { binarySource, onboarding, requireConfig } = require('./global.cjs');

module.exports = {
  binarySource,
  onboarding,
  requireConfig,
  platform: 'local',
  repositories: [],
  dryRun: 'lookup',
  allowedCommands: [],
  allowScripts: false,
  allowPlugins: false,
  allowedUnsafeExecutions: [],
  internalHostAccess: 'block',
  useCloudMetadataServices: false,
  exitCodeForErrors: true,
};
