namespace WorkflowDelivery.Tests;

internal static class DeliveryModelOracle
{
    internal static IEnumerable<string[]> Rows(string module)
    {
        string directory = Environment.GetEnvironmentVariable("WORKFLOW_DELIVERY_TLC_ORACLES")
            ?? throw new InvalidOperationException(
                "Run the adopted Workflow Delivery oracle verification.");
        return File.ReadLines(
            Path.Combine(directory, module + ".txt")).Select(row => row.Split('|'));
    }
}
