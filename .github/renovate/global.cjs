module.exports = {
  platform: 'github',
  repositories: ['hcoona/three'],
  onboarding: false,
  requireConfig: 'required',
  binarySource: 'global',
  // Mise safe mode ignores project settings, including idiomatic SDK discovery.
  customEnvVariables: {
    MISE_IDIOMATIC_VERSION_FILE_ENABLE_TOOLS: 'dotnet',
  },
  allowedCommands: [
    String.raw`^bash eng/renovate/update-apm-artifacts\.sh$`,
    String.raw`^pwsh -NoLogo -NoProfile -NonInteractive -File eng/scripts/Update-RenovateGlobalJsonArtifacts\.ps1$`,
    String.raw`^pwsh -NoLogo -NoProfile -NonInteractive -File src/public/app/ImageOcclusionEditor/ImageOcclusionEditorWinUI3/Update-LocalSvgEditor\.ps1 -RefreshPinnedIntegrity$`,
    String.raw`^pwsh -NoLogo -NoProfile -NonInteractive -File src/public/app/ImageOcclusionEditor/script/New-ThirdPartyNotices\.ps1 -SvgEditOnly$`,
    String.raw`^mise -C eng/dotnet-frameworks lock --platform linux-x64,windows-x64 dotnet$`,
    String.raw`^mise install --locked pnpm$`,
    String.raw`^mise run --skip-tools --force update-pnpm-lockfiles$`,
    String.raw`^mise install --locked uv$`,
    String.raw`^mise run --skip-tools --force update-uv-lock$`,
    String.raw`^uv run --no-project python eng/scripts/sync_python_version\.py --write$`,
    String.raw`^uv run --no-project python eng/scripts/update_node_release_schedule\.py$`,
  ],
};
