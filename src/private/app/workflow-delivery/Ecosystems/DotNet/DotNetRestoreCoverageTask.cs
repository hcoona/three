using System.Text.Json;
using Microsoft.Build.Evaluation;
using Microsoft.Build.Execution;
using Microsoft.Build.Framework;
using Microsoft.Build.Graph;
using WorkflowDelivery.Repository;

namespace WorkflowDelivery.CI;

// Inspect the same evaluated entry identities and project references used for compilation.
public sealed class DotNetRestoreCoverageTask : ITask
{
    public IBuildEngine BuildEngine { get; set; } = null!;
    public ITaskHost HostObject { get; set; } = null!;
    [Required]
    public string RequestFile { get; set; } = "";

    public bool Execute()
    {
        DotNetNodeIdentity[] identities = JsonSerializer.Deserialize(File.ReadAllText(RequestFile),
            DotNetNativeJson.Default.DotNetNodeIdentityArray)
            ?? throw new InvalidDataException("Missing native restore coverage request.");
        using var collection = new ProjectCollection();
        var graph = new ProjectGraph(identities.Select(identity =>
            new ProjectGraphEntryPoint(identity.Project, identity.Globals)), collection,
            (path, globals, projects) => new ProjectInstance(path, globals, null, projects));
        foreach (ProjectGraphNode node in graph.ProjectNodes)
        {
            ProjectInstance project = node.ProjectInstance;
            if (DotNetOwnership.IsManagedProject(project) &&
                !string.Equals(project.GetPropertyValue("IsCrossTargetingBuild"), "true",
                    StringComparison.OrdinalIgnoreCase))
                DotNetConfigurationInputs.RequireRestoredTarget(project);
        }
        return true;
    }
}
