namespace LiteAgensh.Tests;

internal sealed class DelegateChecks(
    Func<string, CheckSpec, CancellationToken, Task<VerificationResult>> execute
) : IVerificationRunnerFactory
{
    public int StartCount { get; private set; }

    public Task<IVerificationRunner> StartAsync(
        long epoch,
        string workingDirectory,
        CancellationToken cancellationToken
    )
    {
        StartCount++;
        return Task.FromResult<IVerificationRunner>(new Runner(workingDirectory, execute));
    }

    private sealed class Runner(
        string directory,
        Func<string, CheckSpec, CancellationToken, Task<VerificationResult>> execute
    ) : IVerificationRunner
    {
        public Task<VerificationResult> RunAsync(
            CheckSpec command,
            string logPath,
            CancellationToken cancellationToken
        ) => execute(directory, command, cancellationToken);

        public ValueTask DisposeAsync() => ValueTask.CompletedTask;
    }
}
