using System.ComponentModel;
using Amazon.Runtime;

namespace AptRepositoryPublisher;

internal static class Program
{
    private static async Task<int> Main(string[] args)
    {
        if (args is ["--help"] or ["-h"] or ["publish", "--help"])
        {
            Console.WriteLine(RepositoryOptions.Usage);
            return 0;
        }

        using var cancellation = new CancellationTokenSource();
        Console.CancelKeyPress += Cancel;
        try
        {
            var options = RepositoryOptions.Parse(args);
            string access = RequiredEnvironment("AWS_ACCESS_KEY_ID");
            string secret = RequiredEnvironment("AWS_SECRET_ACCESS_KEY");
            string? session = Environment.GetEnvironmentVariable("AWS_SESSION_TOKEN");
            AWSCredentials credentials = string.IsNullOrEmpty(session)
                ? new BasicAWSCredentials(access, secret)
                : new SessionAWSCredentials(access, secret, session);
            using var client = R2ObjectStore.CreateClient(options.Endpoint, credentials);
            var store = new R2ObjectStore(client, options.Bucket);
            return await PublishAsync(options, store, cancellation.Token).ConfigureAwait(false);
        }
        catch (OperationCanceledException) when (cancellation.IsCancellationRequested)
        {
            Console.Error.WriteLine("Cancelled. Rerun the same input to reconcile publication.");
            return 130;
        }
        catch (AmazonServiceException ex)
        {
            Console.Error.WriteLine($"S3 request failed ({(int)ex.StatusCode} {ex.ErrorCode}).");
            return 1;
        }
        catch (Exception ex) when (ex is HttpRequestException or OperationCanceledException
            or TimeoutException)
        {
            Console.Error.WriteLine("Origin request incomplete. Rerun the same input.");
            return 1;
        }
        catch (Exception ex) when (ex is IOException or InvalidDataException or ArgumentException
            or FormatException or InvalidOperationException or UnauthorizedAccessException
            or OverflowException or Win32Exception or AmazonClientException)
        {
            Console.Error.WriteLine(ex.Message);
            return 1;
        }
        finally
        {
            Console.CancelKeyPress -= Cancel;
        }

        void Cancel(object? sender, ConsoleCancelEventArgs e)
        {
            e.Cancel = true;
            cancellation.Cancel();
        }
    }

    internal static Task<int> PublishAsync(string[] args, IObjectStore store, CancellationToken ct)
        => PublishAsync(RepositoryOptions.Parse(args), store, ct);

    private static async Task<int> PublishAsync(
        RepositoryOptions options, IObjectStore store, CancellationToken caller)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(caller);
        deadline.CancelAfter(options.Timeout);
        CancellationToken ct = deadline.Token;
        var workspace = Directory.CreateTempSubdirectory("apt-publisher-");
        try
        {
            var tools = new DebianTools(options.Keyring, options.SigningKey, workspace.FullName);
            var publisher = new Publisher(store, options, tools);
            string snapshot = Path.Combine(workspace.FullName, "input.deb");
            foreach (string file in options.Files)
            {
                // Metadata, digest and every retried PUT must describe the very same bytes.
                using (var source = File.OpenRead(file))
                using (var copy = File.Create(snapshot))
                {
                    await source.CopyToAsync(copy, ct).ConfigureAwait(false);
                }

                bool added = await publisher.PublishAsync(snapshot, ct).ConfigureAwait(false);
                string label = string.Concat(Path.GetFileName(file)
                    .Select(c => char.IsControl(c) ? '?' : c));
                string status = added ? "Published" : "Already published";
                Console.WriteLine($"{status} {label} in {options.Suite}/{options.Component}.");
            }

            return 0;
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested &&
                                                !caller.IsCancellationRequested)
        {
            Console.Error.WriteLine("Publication timed out. Rerun the same input to reconcile.");
            return 1;
        }
        finally
        {
            workspace.Delete(recursive: true);
        }
    }

    private static string RequiredEnvironment(string name) =>
        Environment.GetEnvironmentVariable(name) is { Length: > 0 } value
            ? value : throw new ArgumentException($"Missing environment variable {name}.");
}
