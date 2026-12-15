using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace EngineeringHarness;

internal sealed class ContraryEvidenceException(string message)
    : InvalidOperationException(message);

internal sealed record Receipt(string Snapshot, [property: JsonRequired] bool Matched);

internal sealed class Advisory(string root, Journey journey, string directory)
{
    private readonly string file =
        Path.Combine(directory, $"engineering-harness-{journey.Id}.json");

    internal void Track(Action verify)
    {
        // An interrupted or incomplete retry must not leave an earlier match in force.
        File.Delete(file);
        var before = Snapshot();
        try
        {
            verify();
        }
        catch (ContraryEvidenceException)
        {
            Save(matched: false);
            throw;
        }

        Save(matched: true);

        void Save(bool matched)
        {
            if (before != Snapshot())
                throw new InvalidOperationException(
                    $"Stale: {journey.Id} inputs changed during verification.");
            File.WriteAllBytes(file, JsonSerializer.SerializeToUtf8Bytes(
                new Receipt(before, matched), OutputJson.Default.Receipt));
        }
    }

    internal (bool Current, string Message) Read()
    {
        var status = Status();
        var step = status switch
        {
            "Current" => "The last check matched these inputs. This is not approval.",
            "Contrary" => "Investigate the conflicting observation or model violation.",
            "Stale" => "Inputs changed since the last check.",
            _ => "No complete check was found for this task.",
        };
        var message = $"{status}: {journey.Id}. {step} {journey.Question} {journey.Limit}";
        if (status == "Current")
            return (true, message);

        return (false, message + $" Use 'verify {journey.Id} --state <same-directory>'." +
            " Before asking the owner to choose a solution or implementing it, show a current" +
            " result that distinguishes observable outcomes, what it rules out and what remains" +
            " open. Only if formal checking is impractical, explain the gap, substitute evidence" +
            " and remaining uncertainty. Existing obligations still apply. Clarification and" +
            " authorization can proceed.");
    }

    private string Status()
    {
        try
        {
            var receipt = JsonSerializer.Deserialize(
                File.ReadAllBytes(file), OutputJson.Default.Receipt);
            if (receipt?.Snapshot is not { Length: 64 })
                return "Incomplete";
            if (receipt.Snapshot != Snapshot())
                return "Stale";

            return receipt.Matched ? "Current" : "Contrary";
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
            or JsonException)
        {
            return "Incomplete";
        }
    }

    private string Snapshot()
    {
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        hash.AppendData(typeof(Advisory).Module.ModuleVersionId.ToByteArray());
        hash.AppendData(Encoding.UTF8.GetBytes(journey.Id));
        foreach (var path in journey.Inputs.Select(input => input.File).Distinct()
            .Append("eng/scripts/tla.py"))
        {
            using var stream = File.OpenRead(Path.Combine(root, path));
            hash.AppendData(SHA256.HashData(stream));
        }

        return Convert.ToHexString(hash.GetHashAndReset());
    }
}
