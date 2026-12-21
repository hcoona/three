using System.Text;
using System.Text.Json;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Eng.Tests;

// Keep the process boundary intact. The table of cases controls what Git,
// Pkl and the filesystem report without editing the real checkout.
internal sealed class Workspace(bool ignoreCase = false) : IFiles
{
    private static readonly string Root = Path.Join(Path.GetTempPath(), "example checkout");
    private readonly Dictionary<string, byte[]> documents = new(ignoreCase ? StringComparer.OrdinalIgnoreCase : StringComparer.Ordinal);
    private readonly HashSet<string> directories = new(ignoreCase ? StringComparer.OrdinalIgnoreCase : StringComparer.Ordinal);
    public HashSet<string> Denied { get; } = [];
    public HashSet<string> UnreadableFiles { get; } = [];
    public HashSet<string> FailFirstRead { get; } = [];
    public HashSet<string> Links { get; } = [];
    public List<string> Visits { get; } = [];
    public int Exports { get; private set; }
    public int Scans { get; private set; }
    public Catalog Catalog { get; } = new([], [], []);
    public Task<ProcessOutput>? PendingExport { get; set; }
    public ProcessOutput? Export { get; set; }
    public ProcessOutput? Listing { get; set; }

    public void Add(string name, string text)
    {
        documents[name] = Encoding.UTF8.GetBytes(text);
        MakeDirectory(new RepoPath(name).Parent.Value);
    }

    public void MakeDirectory(string name)
    {
        foreach (var ancestor in new RepoPath(name).Ancestors())
        {
            directories.Add(ancestor.Value);
        }
    }

    public Task<Result> Run(string? query, string caller = ".", bool includeScopes = false, bool layout = false) =>
        Eng.Program.RunAsync(query, Path.Join(Root, caller), RunChild, this, includeScopes || layout, layout);

    public Task<Result> Trace(ReadDocuments reader, string? query = null) =>
        Eng.Program.RunAsync(query, Root, RunChild, this, documents: reader);

    public static ProcessOutput Output(string text, int code = 0, string stderr = "") =>
        new(code, Encoding.UTF8.GetBytes(text), stderr);

    private Task<ProcessOutput> RunChild(string cwd, string executable, params string[] args)
    {
        if (executable == "git" && args is ["rev-parse", "--show-toplevel"])
        {
            return Task.FromResult(Output(Root + "\n"));
        }

        Assert.AreEqual(Root, cwd);
        if (executable == "pkl")
        {
            Exports++;
            CollectionAssert.AreEqual(new[] { "eval", "--no-project", "--root-dir", ".",
                "--allowed-modules", "pkl:,file:", "--allowed-resources", "^$", "repo/verification/catalog/Export.pkl" }, args);
            return PendingExport ?? Task.FromResult(Export ?? Output(JsonSerializer.Serialize(Catalog, JsonSerializerOptions.Web)));
        }

        Assert.AreEqual("git", executable);
        CollectionAssert.AreEqual(new[] { "ls-files", "-z", "--cached", "--others", "--exclude-standard" }, args);
        Scans++;
        return Task.FromResult(Listing ?? Output(string.Concat(documents.Keys.Select(name => name + "\0"))));
    }

    private string Visit(string path)
    {
        var relative = Path.GetRelativePath(Root, path).Replace(Path.DirectorySeparatorChar, '/');
        Visits.Add(relative);
        if (Denied.Contains(relative))
        {
            throw new UnauthorizedAccessException(relative);
        }

        return relative;
    }

    public FileAttributes Attributes(string path)
    {
        var name = Visit(path);
        if (Links.Contains(name))
        {
            return FileAttributes.ReparsePoint;
        }

        if (directories.Contains(name))
        {
            return FileAttributes.Directory;
        }

        return documents.ContainsKey(name) ? FileAttributes.Normal : throw new FileNotFoundException(name);
    }

    public byte[] Read(string path)
    {
        var name = Visit(path);
        if (FailFirstRead.Remove(name))
        {
            throw new IOException($"Transient read failure: {name}");
        }

        return UnreadableFiles.Contains(name) ? throw new UnauthorizedAccessException(name) : documents[name];
    }

    public IEnumerable<string> Entries(string directory)
    {
        var path = new RepoPath(Visit(directory));
        return directories.Concat(documents.Keys).Union(Links)
            .Where(item => new RepoPath(item).Parent == path && item != ".")
            .Select(item => Path.Join(Root, item));
    }
}
