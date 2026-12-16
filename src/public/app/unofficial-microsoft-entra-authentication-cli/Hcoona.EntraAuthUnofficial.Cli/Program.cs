using Hcoona.EntraAuthUnofficial.Windows;

namespace Hcoona.EntraAuthUnofficial.Cli;

internal static class Program
{
    private static int Main(string[] arguments)
    {
        var entry = TimeProvider.System.GetTimestamp();
        return WindowsProcess.Run(arguments, entry);
    }
}
