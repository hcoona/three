using System.Text.Json;
using ImageOcclusionEditorWinUI3.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace ImageOcclusionEditor.NativeScenarios;

public partial class App : Application
{
    private Window? _window;
    private WebView2? _webView;

    public App() => InitializeComponent();

    protected override async void OnLaunched(LaunchActivatedEventArgs args)
    {
        string directory = Path.Combine(
            Path.GetTempPath(), "image-occlusion-scenarios-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            await RunAsync(directory).WaitAsync(TimeSpan.FromSeconds(45));
            Console.WriteLine("PASS: bridge arguments and local resource isolation");
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            Environment.ExitCode = 1;
        }
        finally
        {
            _webView?.Close();
            _window?.Close();
            try { Directory.Delete(directory, recursive: true); }
            catch (IOException)
            {
                Console.Error.WriteLine(
                    "Could not remove temporary scenario directory: " + directory);
            }
            catch (UnauthorizedAccessException)
            {
                Console.Error.WriteLine(
                    "Could not remove temporary scenario directory: " + directory);
            }
            Exit();
        }
    }

    private async Task RunAsync(string directory)
    {
        byte[] png = Convert.FromBase64String(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8A" +
            "AwMCAO+jRZkAAAAASUVORK5CYII=");
        string selected = Path.Combine(directory, "selected.png");
        string sibling = Path.Combine(directory, "sibling.png");
        await File.WriteAllBytesAsync(selected, png);
        await File.WriteAllBytesAsync(sibling, png);

        var webView = new WebView2();
        _webView = webView;
        _window = new Window { Content = webView };
        _window.Activate();
        using var bridge = new SvgEditorBridge(webView);
        var ready = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        bridge.Ready += (_, _) => ready.TrySetResult();
        Uri editorUri = SvgEditorNavigationBuilder.Build(1, 1);
        await bridge.InitializeAsync(Path.Combine(directory, "profile"), editorUri, selected);
        await ready.Task;

        if (webView.CoreWebView2.Settings.AreHostObjectsAllowed)
            throw new InvalidOperationException("Host objects were enabled.");
        await ExpectAsync(
            webView, "location.origin", "https://" + SvgEditorNavigationBuilder.EditorHost);
        string svg = "<svg xmlns=\"http://www.w3.org/2000/svg\">" +
            "<text>O'Reilly \\\\ folder\r\n雪</text></svg>";
        await bridge.SetSvgContentAsync(svg);
        await ExpectAsync(webView, "window.receivedSvg", svg);
        if (await bridge.GetSvgContentAsync() != svg)
            throw new InvalidOperationException("SVG round trip changed the input.");
        var saveRequested = new TaskCompletionSource(
            TaskCreationOptions.RunContinuationsAsynchronously);
        bridge.SaveRequested += (_, _) => saveRequested.TrySetResult();
        await webView.CoreWebView2.ExecuteScriptAsync("location.hash = 'copy'");
        if (await bridge.GetSvgContentAsync() != svg)
            throw new InvalidOperationException("SVG content changed after fragment navigation.");
        await webView.CoreWebView2.ExecuteScriptAsync("window.chrome.webview.postMessage('save')");
        await saveRequested.Task.WaitAsync(TimeSpan.FromSeconds(5));
        var background = new Uri(SvgEditorNavigationBuilder.BackgroundUrl);
        await bridge.SetBackgroundAsync(background);
        await ExpectAsync(webView, "window.receivedBackground[0]", "");
        await ExpectAsync(webView, "window.receivedBackground[1]", background.AbsoluteUri);
        var quotedUri = new Uri("https://example.invalid/O'Reilly%20images/a%5Cb.png");
        await bridge.SetBackgroundAsync(quotedUri);
        await ExpectAsync(webView, "window.receivedBackground[1]", quotedUri.AbsoluteUri);
        await ExpectImageAsync(webView, background.AbsoluteUri, true);
        await ExpectImageAsync(webView, background.AbsoluteUri, true);
        await ExpectImageAsync(webView, new Uri(sibling).AbsoluteUri, false);
        await ExpectImageAsync(
            webView,
            "https://" + SvgEditorNavigationBuilder.BackgroundHost + "/sibling.png",
            false);
    }

    private static async Task ExpectAsync(WebView2 webView, string expression, string expected)
    {
        string result = await webView.CoreWebView2.ExecuteScriptAsync(expression);
        if (JsonSerializer.Deserialize(
            result, ImageOcclusionEditorWinUI3.JsonContext.Default.String) != expected)
            throw new InvalidOperationException(
                "Unexpected value for " + expression + ": " + result);
    }

    private static async Task ExpectImageAsync(WebView2 webView, string url, bool expected)
    {
        string argument = JsonSerializer.Serialize(
            url, ImageOcclusionEditorWinUI3.JsonContext.Default.String);
        await webView.CoreWebView2.ExecuteScriptAsync("window.loadImage(" + argument + ")");
        for (int attempt = 0; attempt < 100; attempt++)
        {
            string result = await webView.CoreWebView2.ExecuteScriptAsync("window.imageResult");
            if (result is "true" or "false")
            {
                if ((result == "true") != expected)
                    throw new InvalidOperationException(
                        "Unexpected image load result for " + url + ": " + result);
                return;
            }
            await Task.Delay(100);
        }
        throw new TimeoutException("Image load did not complete: " + url);
    }
}
