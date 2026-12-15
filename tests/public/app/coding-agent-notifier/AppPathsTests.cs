using Xunit;

namespace Hcoona.CodingAgentNotifier.Tests;

public sealed class AppPathsTests
{
    [Fact]
    public void GetSessionLogPathStoresHookLogInsideSessionDirectory()
    {
        string workspacePath = Path.Combine(Path.GetTempPath(), "workspace-root");
        string sessionId = "session-123";

        string logPath = AppPaths.GetSessionLogPath(workspacePath, sessionId);

        Assert.Equal(
            Path.Combine(
                Path.GetFullPath(workspacePath),
                ".copilot",
                "notifications",
                "sessions",
                AppPaths.GetSessionDirectoryName(sessionId),
                AppConstants.SessionLogFileName),
            logPath);
    }

    [Fact]
    public void GetUserLogPathNormalizesInstallRoot()
    {
        string root = Path.Combine(Path.GetTempPath(), "old", "..", "install-root");

        Assert.Equal(
            Path.Combine(Path.GetTempPath(), "install-root", "user-command.log"),
            AppPaths.GetUserLogPath(root));
    }

    [Fact]
    public void ResolveUserPathsUsesManagedHookFileAndVsCodeSettingsTargets()
    {
        string installRoot = Path.Combine(Path.GetTempPath(), "install-root");
        string desktopVsCodeSettingsPath = Path.Combine(
            Path.GetTempPath(),
            "vscode-user",
            "settings.json");
        string serverVsCodeSettingsPath = Path.Combine(
            Path.GetTempPath(),
            "vscode-server-machine",
            "settings.json");
        string copilotCliHookFilePath = Path.Combine(
            Path.GetTempPath(),
            "copilot",
            "hooks",
            AppConstants.CopilotCliHookFileName);

        UserInstallationPaths resolvedPaths = AppPaths.ResolveUserPaths(
            new UserPathOverrides
            {
                InstallRoot = new DirectoryInfo(installRoot),
                CopilotCliHookFilePath = new FileInfo(copilotCliHookFilePath),
                VsCodeSettingsPaths =
                [
                    new FileInfo(desktopVsCodeSettingsPath),
                    new FileInfo(serverVsCodeSettingsPath),
                    new FileInfo(desktopVsCodeSettingsPath),
                ],
            });

        Assert.Equal(
            Path.Combine(Path.GetFullPath(installRoot), AppConstants.ManagedHookFileName),
            resolvedPaths.ManagedHookFilePath);
        Assert.Equal(
            Path.GetFullPath(copilotCliHookFilePath),
            resolvedPaths.CopilotCliHookFilePath);
        Assert.Equal(
            [
                Path.GetFullPath(desktopVsCodeSettingsPath),
                Path.GetFullPath(serverVsCodeSettingsPath),
            ],
            resolvedPaths.VsCodeSettingsPaths);
    }

    [Fact]
    public void CleanupIncludesBothDefaultPathsRegardlessOfTheCurrentEditor()
    {
        var paths = AppPaths.ResolveUserPaths(new InstallCommandOptions());
        Assert.Equal(
            [
                Path.GetFullPath(AppPaths.GetDefaultVsCodeSettingsPath()),
                Path.GetFullPath(AppPaths.GetDefaultVsCodeServerSettingsPath()),
            ],
            paths.VsCodeSettingsPaths);
    }

    [Fact]
    public void GetCopilotCliExtensionFilePathUsesSiblingExtensionsDirectoryForHooksPath()
    {
        string copilotHome = Path.Combine(Path.GetTempPath(), "copilot-home");
        string hookFilePath = Path.Combine(
            copilotHome,
            "hooks",
            AppConstants.CopilotCliHookFileName);

        string extensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(hookFilePath);

        Assert.Equal(
            Path.Combine(
                Path.GetFullPath(copilotHome),
                "extensions",
                AppConstants.CopilotCliExtensionDirectoryName,
                AppConstants.CopilotCliExtensionFileName),
            extensionFilePath);
    }

    [Fact]
    public void GetCopilotCliExtensionFilePathDoesNotTreatArbitraryParentAsCopilotHome()
    {
        string hookFilePath = Path.Combine(Path.GetTempPath(), "custom-hook.json");

        string extensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(hookFilePath);

        Assert.Equal(
            AppPaths.GetDefaultCopilotCliExtensionFilePath(),
            extensionFilePath);
    }

    [Fact]
    public void GetCopilotCliExtensionFilePathDoesNotUseFileSystemRootAsCopilotHome()
    {
        string fileSystemRoot = Path.GetPathRoot(Path.GetTempPath())
            ?? throw new InvalidOperationException("The temporary path has no filesystem root.");
        string hookFilePath = Path.Combine(
            fileSystemRoot,
            "hooks",
            AppConstants.CopilotCliHookFileName);

        string extensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(hookFilePath);

        Assert.Equal(
            AppPaths.GetDefaultCopilotCliExtensionFilePath(),
            extensionFilePath);
    }

    [Fact]
    public void GetCopilotCliExtensionFilePathUsesPlatformCaseSensitivity()
    {
        if (!OperatingSystem.IsLinux())
        {
            return;
        }

        string hookFilePath = Path.Combine(
            Path.GetTempPath(),
            "copilot-home",
            "Hooks",
            AppConstants.CopilotCliHookFileName);

        string extensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(hookFilePath);

        Assert.Equal(
            AppPaths.GetDefaultCopilotCliExtensionFilePath(),
            extensionFilePath);
    }

    [Fact]
    public void ValidateUserArtifactPathCollisionsIncludesDerivedExtensionPath()
    {
        string root = Path.Combine(Path.GetTempPath(), "copilot-path-collision");
        string copilotCliHookFilePath = Path.Combine(
            root,
            "copilot",
            "hooks",
            AppConstants.CopilotCliHookFileName);
        string extensionFilePath = AppPaths.GetCopilotCliExtensionFilePath(
            copilotCliHookFilePath);
        UserInstallationPaths paths = new(
            root,
            Path.Combine(root, AppPaths.GetManagedExecutableName()),
            extensionFilePath,
            copilotCliHookFilePath,
            [],
            AppPaths.GetUserLogPath(root));

        string? validationError = AppPaths.ValidateUserArtifactPathCollisions(paths);

        Assert.NotNull(validationError);
    }

    [Fact]
    public void ValidateUserArtifactPathCollisionsAcceptsNonCollidingManagedLayout()
    {
        string root = Path.Combine(Path.GetTempPath(), "copilot-valid-layout");
        UserInstallationPaths paths = new(
            root,
            Path.Combine(root, AppPaths.GetManagedExecutableName()),
            Path.Combine(root, AppConstants.ManagedHookFileName),
            Path.Combine(root, "copilot", "hooks", AppConstants.CopilotCliHookFileName),
            [Path.Combine(root, "settings.json")],
            AppPaths.GetUserLogPath(root));

        string? validationError = AppPaths.ValidateUserArtifactPathCollisions(paths);

        Assert.Null(validationError);
    }

    [Fact]
    public void ValidateUserArtifactPathCollisionsRejectsFilesInsideEventSpool()
    {
        string root = Path.Combine(Path.GetTempPath(), "copilot-spool-collision");
        string installedBinaryPath = Path.Combine(root, AppPaths.GetManagedExecutableName());
        string eventSpoolDirectory = AppPaths.GetCopilotCliEventSpoolDirectory(
            installedBinaryPath);
        UserInstallationPaths paths = new(
            root,
            installedBinaryPath,
            Path.Combine(root, AppConstants.ManagedHookFileName),
            Path.Combine(root, "copilot", "hooks", AppConstants.CopilotCliHookFileName),
            [Path.Combine(eventSpoolDirectory, "settings.json")],
            AppPaths.GetUserLogPath(root));

        string? validationError = AppPaths.ValidateUserArtifactPathCollisions(paths);

        Assert.NotNull(validationError);
    }

    [Fact]
    public void ValidateUserArtifactPathCollisionsRejectsSourceInsideEventSpool()
    {
        string root = Path.Combine(Path.GetTempPath(), "copilot-source-spool-collision");
        string installedBinaryPath = Path.Combine(root, AppPaths.GetManagedExecutableName());
        string eventSpoolDirectory = AppPaths.GetCopilotCliEventSpoolDirectory(
            installedBinaryPath);
        UserInstallationPaths paths = new(
            root,
            installedBinaryPath,
            Path.Combine(root, AppConstants.ManagedHookFileName),
            Path.Combine(root, "copilot", "hooks", AppConstants.CopilotCliHookFileName),
            [],
            AppPaths.GetUserLogPath(root));

        string? validationError = AppPaths.ValidateUserArtifactPathCollisions(
            paths,
            Path.Combine(eventSpoolDirectory, "candidate-binary"));

        Assert.NotNull(validationError);
    }

    [Fact]
    public void ValidateUserArtifactPathCollisionsRejectsSymlinkAliases()
    {
        if (!OperatingSystem.IsLinux())
        {
            return;
        }

        DirectoryInfo installRoot = Directory.CreateTempSubdirectory();
        try
        {
            string installedBinaryPath = Path.Combine(
                installRoot.FullName,
                AppPaths.GetManagedExecutableName());
            string managedHookFileAliasPath = Path.Combine(
                installRoot.FullName,
                AppConstants.ManagedHookFileName);
            File.WriteAllText(installedBinaryPath, "binary");
            File.CreateSymbolicLink(managedHookFileAliasPath, installedBinaryPath);

            UserInstallationPaths paths = new(
                installRoot.FullName,
                installedBinaryPath,
                managedHookFileAliasPath,
                Path.Combine(installRoot.FullName, AppConstants.CopilotCliHookFileName),
                [],
                AppPaths.GetUserLogPath(installRoot.FullName));

            string? validationError = AppPaths.ValidateUserArtifactPathCollisions(paths);

            Assert.NotNull(validationError);
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }

    [Fact]
    public void ValidateUserArtifactPathCollisionsRejectsAnExistingHookAsASettingsPath()
    {
        DirectoryInfo installRoot = Directory.CreateTempSubdirectory();
        try
        {
            string managedHookFilePath = Path.Combine(
                installRoot.FullName,
                AppConstants.ManagedHookFileName);
            File.WriteAllText(managedHookFilePath, "{}");
            UserInstallationPaths paths = new(
                installRoot.FullName,
                Path.Combine(installRoot.FullName, AppPaths.GetManagedExecutableName()),
                managedHookFilePath,
                Path.Combine(installRoot.FullName, AppConstants.CopilotCliHookFileName),
                [managedHookFilePath],
                AppPaths.GetUserLogPath(installRoot.FullName));

            string? validationError = AppPaths.ValidateUserArtifactPathCollisions(paths);

            Assert.NotNull(validationError);
        }
        finally
        {
            installRoot.Delete(recursive: true);
        }
    }
}
