using Microsoft.UI.Dispatching;
using Microsoft.UI.Xaml;

namespace ImageOcclusionEditor.NativeScenarios;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        Environment.ExitCode = 1;
        WinRT.ComWrappersSupport.InitializeComWrappers();
        Application.Start(args =>
        {
            SynchronizationContext.SetSynchronizationContext(
                new DispatcherQueueSynchronizationContext(DispatcherQueue.GetForCurrentThread()));
            _ = new App();
        });
    }
}
