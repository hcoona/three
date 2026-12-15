using System.Text;

namespace Hcoona.CodingAgentNotifier;

internal static class AppFileSystem
{
    private const UnixFileMode OwnerOnlyDirectoryMode =
        UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute;

    private const UnixFileMode OwnerOnlyFileMode =
        UnixFileMode.UserRead | UnixFileMode.UserWrite;

    public static void AppendAllText(string path, string content, Encoding encoding)
    {
        EnsureParentDirectory(path);

        using FileStream stream = OpenFileStream(path, FileMode.OpenOrCreate, FileShare.Read);

        EnsureOwnerOnlyFileMode(path);
        stream.Seek(0, SeekOrigin.End);

        using StreamWriter writer = new(stream, encoding, bufferSize: 1024, leaveOpen: false);
        writer.Write(content);
    }

    public static FileStream CreateNewFile(string path)
        => OpenFileStream(path, FileMode.CreateNew, FileShare.None);

    private static void EnsureParentDirectory(string path)
    {
        string? directoryPath = Path.GetDirectoryName(path);
        if (string.IsNullOrWhiteSpace(directoryPath))
        {
            return;
        }

        if (OperatingSystem.IsWindows())
        {
            Directory.CreateDirectory(directoryPath);
            return;
        }

        Directory.CreateDirectory(directoryPath, OwnerOnlyDirectoryMode);
        File.SetUnixFileMode(directoryPath, OwnerOnlyDirectoryMode);
    }

    private static void EnsureOwnerOnlyFileMode(string path)
    {
        if (OperatingSystem.IsWindows())
        {
            return;
        }

        File.SetUnixFileMode(path, OwnerOnlyFileMode);
    }

    private static FileStream OpenFileStream(string path, FileMode mode, FileShare share)
    {
        FileStreamOptions options = new() { Mode = mode, Access = FileAccess.Write, Share = share };
        if (!OperatingSystem.IsWindows())
        {
            options.UnixCreateMode = OwnerOnlyFileMode;
        }

        return new FileStream(path, options);
    }
}
