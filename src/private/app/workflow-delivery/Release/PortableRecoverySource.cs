using System.Text.Json;
using WorkflowDelivery.Destinations;
using WorkflowDelivery.Ecosystems;
using WorkflowDelivery.Platform;

namespace WorkflowDelivery.Release;

internal sealed record PortableRecoverySource(string RunId, string ArtifactId)
{
    internal ReleasePreparationResult Bind(ReleasePreparationResult original,
        byte[] runMetadata, byte[] artifactMetadata, string repository, string originals)
    {
        ReleaseSubject subject = original.Prepared.Subject;
        if (repository != GithubReleaseDestination.Repository || subject.DryRun ||
            original.RecoverySource is not null ||
            ReleaseUnitCatalog.AdmitGithubRelease(subject).Unit.Portable is null)
            throw new InvalidDataException("Expected a live portable Release preparation.");

        using JsonDocument runDocument = StrictJson.Parse(runMetadata);
        using JsonDocument artifactDocument = StrictJson.Parse(artifactMetadata);
        JsonElement run = runDocument.RootElement;
        JsonElement artifact = artifactDocument.RootElement;
        JsonElement origin = artifact.GetProperty("workflow_run");
        string? digest = artifact.GetProperty("digest").GetString();
        JsonElement sourceRepository = run.GetProperty("repository");
        string repositoryId = sourceRepository.GetProperty("id").GetRawText();
        string branch = run.GetProperty("head_branch").GetString() ?? "";
        if (sourceRepository.GetProperty("full_name").GetString() != repository ||
            run.GetProperty("head_repository").GetProperty("id").GetRawText() != repositoryId ||
            run.GetProperty("id").GetRawText() != RunId ||
            run.GetProperty("path").GetString() !=
                ".github/workflows/workflow-delivery-v3-github-release.yml" ||
            run.GetProperty("event").GetString() != "workflow_dispatch" ||
            run.GetProperty("run_attempt").GetInt32() != 1 ||
            run.GetProperty("status").GetString() != "completed" ||
            run.GetProperty("head_sha").GetString() != subject.Revision ||
            subject.SelectedRef != "refs/heads/" + branch ||
            artifact.GetProperty("id").GetRawText() != ArtifactId ||
            artifact.GetProperty("name").GetString() != $"github-release-prepared-{RunId}-1" ||
            artifact.GetProperty("expired").GetBoolean() ||
            digest is not { Length: 71 } ||
            !digest.StartsWith("sha256:", StringComparison.Ordinal) ||
            !digest[7..].All(Uri.IsHexDigit) ||
            origin.GetProperty("id").GetRawText() != RunId ||
            origin.GetProperty("repository_id").GetRawText() != repositoryId ||
            origin.GetProperty("head_repository_id").GetRawText() != repositoryId ||
            origin.GetProperty("head_sha").GetString() != subject.Revision ||
            origin.GetProperty("head_branch").GetString() != branch)
            throw new InvalidDataException(
                "Unexpected provenance for retained portable preparation.");

        ReleaseAdapters.GithubRelease.ValidatePreparation(original);
        ReleaseEngine.VerifyOriginals(original.Prepared, originals);
        return original with { RecoverySource = this };
    }
}
