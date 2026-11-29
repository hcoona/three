using System.Diagnostics;
using System.Globalization;
using System.Numerics;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using GitHub.Copilot;
using GitHub.Copilot.Rpc;

namespace LiteAgensh;

// The pinned SDK marks the typed metadata, usage and native limits APIs experimental.
#pragma warning disable GHCP001

internal sealed partial class CopilotRuntimeFactory
{
    private sealed partial class PeerSession(
        RunContext run,
        string peer,
        string id,
        bool created,
        RecoveryBoundary? original
    ) : IPeerSession
    {
        private const string ServerName = "lite-agensh";
        private static readonly string[] WorktreeTools =
        [
            "view",
            "edit",
            "create",
            "glob",
            "grep",
            "apply_patch",
        ];
        private readonly object gate = new();
        private readonly string cwd = run.PeerPath(peer);
        private readonly double limit = NativeCap(run.Config.RunAiCreditAllowance);
        private readonly bool trusted = run.Config.NativePermissionPolicy == "trusted";
        private CopilotSession? session;
        private ActiveTurn? turn;
        private string? failure;
        private long boundChannel;
        private bool bindAttempted;
        private bool sent;
        private long revision;
        private long? lastReading;

        public string Id => id;

        private CopilotSession Session =>
            session ?? throw Unavailable("The peer session is not attached.");

        internal async Task OpenAsync(CopilotClient client, CancellationToken token)
        {
            SessionConfigBase setup = created
                ? new SessionConfig { SessionId = Id }
                : new ResumeSessionConfig
                {
                    ContinuePendingWork = false,
                    AllowTranscriptRecovery = false,
                };
            setup.WorkingDirectory = cwd;
            setup.Model = run.Config.NativeModel;
            setup.ReasoningEffort = run.Config.NativeArguments switch
            {
                [] => null,
                [_, var effort] => effort,
                [var option] => option.Split('=', 2)[1],
                _ => throw Unavailable("The reasoning-effort setting is invalid."),
            };
            setup.SessionLimits = new SessionLimitsConfig { MaxAiCredits = limit };
            setup.PermissionMode = PermissionMode.Manual;
            setup.OnPermissionRequest = DecidePermissionAsync;
            setup.OnEvent = Observe;
            setup.EnableConfigDiscovery = false;
            setup.EnableFileHooks = false;
            setup.EnableSkills = false;
            setup.ManageScheduleEnabled = false;
            setup.EnableHostGitOperations = false;
            setup.EnableOnDemandInstructionDiscovery = false;
            setup.SkipCustomInstructions = true;
            setup.EnableSessionStore = false;
            setup.CustomAgents = [];
            setup.HookDirectories = [];
            setup.PluginDirectories = [];
            setup.AgentDirectories = [];
            setup.SkillDirectories = [];
            setup.IncludedBuiltinSkills = [];
            setup.OrganizationCustomInstructions = "";
            setup.Autopilot = new() { ContinuationEnabled = false };
            setup.AvailableTools = new ToolSet()
                .AddBuiltIn(trusted ? ["*"] : WorktreeTools)
                .AddMcp("*");
            setup.ExcludedTools = new ToolSet().AddBuiltIn("task");
            setup.Tools = [];
            setup.McpServers = new Dictionary<string, McpServerConfig>();
            setup.DisabledMcpServers = ["github"];

            session = setup is SessionConfig fresh
                ? await client
                    .CreateSessionAsync(fresh, token)
                    .WaitAsync(token)
                    .ConfigureAwait(false)
                : await client
                    .ResumeSessionAsync(Id, (ResumeSessionConfig)setup, token)
                    .WaitAsync(token)
                    .ConfigureAwait(false);
            if (
                Session.SessionId != Id
                || Session.TranscriptRecovery is not null
                || Session.PermissionModeResult is not { Success: true, Mode: var mode }
                || mode != PermissionMode.Manual
            )
            {
                throw Unavailable(
                    "Copilot did not establish the requested exclusive session or permission mode."
                );
            }

            await VerifyConfigurationAsync(token).ConfigureAwait(false);
            var installedServers = await Session
                .Rpc.Mcp.ListConfiguredAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            var liveServers = await Session
                .Rpc.Mcp.ListAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            if (
                installedServers.Servers.Any(server => server.Enabled)
                || liveServers.Servers.Any(server =>
                    server.Status == McpServerStatus.Connected
                    || server.Status == McpServerStatus.Pending
                )
                || !await IsIdleAsync(token).ConfigureAwait(false)
            )
            {
                throw Unavailable(
                    "Copilot attached with an active tool, configured MCP server or pending work."
                );
            }

            lock (gate)
            {
                RequireHealthy();
            }
        }

        private async Task VerifyConfigurationAsync(CancellationToken token)
        {
            var metadata = await Session
                .Rpc.Metadata.SnapshotAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            if (
                metadata.SessionId != Id
                || metadata.IsRemote
                || metadata.AlreadyInUse
                || metadata.CurrentMode == MetadataSnapshotCurrentMode.Autopilot
                || !Path.IsPathFullyQualified(metadata.WorkingDirectory)
                || !StatePaths.Same(
                    StatePaths.Canonical(metadata.WorkingDirectory),
                    StatePaths.Canonical(cwd)
                )
                || string.IsNullOrWhiteSpace(metadata.SelectedModel)
                || (
                    run.Config.NativeModel is { } model
                    && !model.Equals(metadata.SelectedModel, StringComparison.OrdinalIgnoreCase)
                )
                || metadata.SessionLimits?.MaxAiCredits != limit
            )
            {
                throw Unavailable(
                    "Copilot reported a different session, worktree, model or credit limit."
                );
            }

            var mode = await Session
                .Rpc.Permissions.GetModeAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            var approval = await Session
                .Rpc.Permissions.GetAllowAllAsync(token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            if (mode.Mode != PermissionMode.Manual || approval.Active || approval.AutoApproval)
            {
                throw Unavailable("Copilot is not using the required manual permission handling.");
            }
        }

        public async Task BindAsync(long channel, CancellationToken cancellationToken)
        {
            lock (gate)
            {
                RequireHealthy();
                if (bindAttempted || channel <= 0)
                {
                    throw Unavailable(
                        "The peer already attempted its channel binding or has no reserved channel."
                    );
                }

                bindAttempted = true;
            }

            using var deadline = Deadline(15, cancellationToken);
            var token = deadline.Token;
            var launch = PlatformChild.Self(
                "mcp",
                "--state",
                run.Config.StatePath,
                "--actor",
                peer,
                "--channel",
                channel.ToString(CultureInfo.InvariantCulture)
            );

            var config = JsonSerializer.SerializeToElement<McpServerConfig>(
                new McpStdioServerConfig
                {
                    Command = launch.FileName,
                    Args = [.. launch.ArgumentList],
                    WorkingDirectory = cwd,
                    Tools = ["*"],
                },
                Wire.Json
            );
            await Session
                .Rpc.Mcp.StartServerAsync(ServerName, config, token)
                .WaitAsync(token)
                .ConfigureAwait(false);
            while (true)
            {
                token.ThrowIfCancellationRequested();
                var servers = await Session
                    .Rpc.Mcp.ListAsync(token)
                    .WaitAsync(token)
                    .ConfigureAwait(false);
                var helper = servers.Servers.SingleOrDefault(server => server.Name == ServerName);
                if (helper?.Status == McpServerStatus.Failed)
                {
                    throw Unavailable("Copilot reported that its peer MCP helper failed to start.");
                }

                if (helper?.Status == McpServerStatus.Connected && Registered(channel))
                {
                    var tools = await Session
                        .Rpc.Mcp.ListToolsAsync(ServerName, token)
                        .WaitAsync(token)
                        .ConfigureAwait(false);
                    if (tools.Tools.Count != 0)
                    {
                        lock (gate)
                        {
                            RequireHealthy();
                            boundChannel = channel;
                        }

                        return;
                    }
                }

                await Task.Delay(50, token).ConfigureAwait(false);
            }
        }

        private bool Registered(long channel) =>
            run.Store.Read(db =>
                db.Number(
                    """
                    SELECT COUNT(*)
                    FROM effect_scopes JOIN peers ON peers.peer=$2
                    WHERE effect_scopes.scope_id=$1 AND effect_scopes.state='Active'
                      AND effect_scopes.pid IS NOT NULL AND effect_scopes.start_ticks IS NOT NULL
                      AND peers.chan_token=$3 AND peers.saved_session_id=$4
                    """,
                    "channel:" + peer,
                    peer,
                    channel,
                    Id
                ) == 1
            );
    }
}

#pragma warning restore GHCP001
