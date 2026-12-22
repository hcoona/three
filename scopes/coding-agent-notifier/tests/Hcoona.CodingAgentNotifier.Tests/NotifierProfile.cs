namespace Hcoona.CodingAgentNotifier.Tests;

// Shared only by the nonparallel collection that consults environment variables.
public sealed class NotifierProfile : IDisposable
{
    private readonly string? previousHome = Environment.GetEnvironmentVariable("HOME");
    private readonly string? previousCopilot = Environment.GetEnvironmentVariable("COPILOT_HOME");
    private readonly DirectoryInfo home;

    public NotifierProfile()
    {
        if (Environment.GetEnvironmentVariable("TG_BOT_TOKEN") is not null
            || Environment.GetEnvironmentVariable("TG_CHAT_ID") is not null)
        {
            throw new InvalidOperationException("Run Notifier tests without Telegram overrides.");
        }

        home = Directory.CreateTempSubdirectory();
        Environment.SetEnvironmentVariable("COPILOT_HOME", Path.Join(home.FullName, ".copilot"));
        if (OperatingSystem.IsLinux())
        {
            Environment.SetEnvironmentVariable("HOME", home.FullName);
            if (Environment.GetFolderPath(Environment.SpecialFolder.UserProfile) != home.FullName)
            {
                Dispose();
                throw new InvalidOperationException("Expected a private Linux test profile.");
            }
        }
    }

    public void Dispose()
    {
        Environment.SetEnvironmentVariable("COPILOT_HOME", previousCopilot);
        if (OperatingSystem.IsLinux())
        {
            Environment.SetEnvironmentVariable("HOME", previousHome);
        }

        home.Delete(recursive: true);
    }
}
