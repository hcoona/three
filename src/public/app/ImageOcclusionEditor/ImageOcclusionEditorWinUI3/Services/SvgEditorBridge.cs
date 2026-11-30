/*
 * ImageOcclusionEditorWinUI3 - A WinUI 3 application for creating image occlusion cards
 * Copyright (C) 2025 Shuai Zhang
 *
 * This file contains code derived from ImageOcclusionEditor by SuperMemo Community,
 * which is licensed under the MIT License.
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 */

using System;
using System.IO;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.UI.Xaml.Controls;
using Microsoft.Web.WebView2.Core;

namespace ImageOcclusionEditorWinUI3.Services
{
    internal sealed class SvgEditorBridge : IDisposable
    {
        private const string KeyboardShortcutScript = @"
                (function() {
                    if (window.imageOcclusionKeyHandler) {
                        document.removeEventListener(
                            'keydown', window.imageOcclusionKeyHandler, true);
                        document.removeEventListener(
                            'keyup', window.imageOcclusionKeyHandler, true);
                    }

                    window.imageOcclusionHandlerActive = true;

                    window.imageOcclusionKeyHandler = function(e) {
                        if (!window.imageOcclusionHandlerActive) return;

                        if (e.key === 'Escape') {
                            e.preventDefault();
                            e.stopPropagation();
                            e.stopImmediatePropagation();
                            if (window.chrome && window.chrome.webview) {
                                window.chrome.webview.postMessage('cancel');
                            }
                            return false;
                        }
                        else if (e.ctrlKey && e.shiftKey && (e.key === 'S' || e.key === 's')) {
                            e.preventDefault();
                            e.stopPropagation();
                            e.stopImmediatePropagation();
                            if (window.chrome && window.chrome.webview) {
                                window.chrome.webview.postMessage('save');
                            }
                            return false;
                        }
                        else if (e.ctrlKey && !e.shiftKey && (e.key === 'S' || e.key === 's')) {
                            e.preventDefault();
                            e.stopPropagation();
                            e.stopImmediatePropagation();
                            if (window.chrome && window.chrome.webview) {
                                window.chrome.webview.postMessage('saveExit');
                            }
                            return false;
                        }
                    };

                    document.addEventListener('keydown', window.imageOcclusionKeyHandler, true);
                    window.addEventListener('keydown', window.imageOcclusionKeyHandler, true);

                    window.addEventListener('keyup', function(e) {
                        if (!window.imageOcclusionHandlerActive) return;

                        if (e.key === 'Escape' ||
                            (e.ctrlKey && (e.key === 'S' || e.key === 's'))) {
                            e.preventDefault();
                            e.stopPropagation();
                        }
                    }, true);

                    console.log('Image Occlusion keyboard shortcuts injected successfully');

                    setTimeout(function() {
                        if (
                            window.imageOcclusionHandlerActive &&
                            window.chrome &&
                            window.chrome.webview
                        ) {
                            console.log('Keyboard shortcut handler still active');
                        }
                    }, 5000);
                })();
            ";

        private readonly WebView2 _webView;
        private bool _isReady;
        private bool _disposed;
        private string? _editorUri;
        private byte[]? _backgroundBytes;

        public SvgEditorBridge(WebView2 webView)
        {
            _webView = webView ?? throw new ArgumentNullException(nameof(webView));
            _webView.NavigationCompleted += HandleNavigationCompleted;
            _webView.WebMessageReceived += HandleWebMessageReceived;
        }

        public event EventHandler? Ready;
        public event EventHandler? SaveRequested;
        public event EventHandler? SaveAndExitRequested;
        public event EventHandler? CancelRequested;

        public bool IsReady => _isReady;

        public async Task InitializeAsync(
            string userDataFolder,
            Uri targetUri,
            string backgroundFilePath)
        {
            ObjectDisposedException.ThrowIf(_disposed, this);
            if (string.IsNullOrWhiteSpace(userDataFolder))
            {
                throw new ArgumentException(
                    "User data folder cannot be null or whitespace.",
                    nameof(userDataFolder));
            }

            ArgumentNullException.ThrowIfNull(targetUri);

            ArgumentException.ThrowIfNullOrWhiteSpace(backgroundFilePath);
            byte[] backgroundBytes = await File.ReadAllBytesAsync(backgroundFilePath);
            if (_disposed)
            {
                return;
            }

            _backgroundBytes = backgroundBytes;
            _editorUri = targetUri.AbsoluteUri;
            Directory.CreateDirectory(userDataFolder);

            var environment = await CoreWebView2Environment.CreateWithOptionsAsync(
                browserExecutableFolder: null,
                userDataFolder: userDataFolder,
                options: null);
            if (_disposed)
            {
                return;
            }

            await _webView.EnsureCoreWebView2Async(environment);
            if (_disposed)
            {
                return;
            }

            ConfigureWebView();

            _isReady = false;
            _webView.CoreWebView2.Navigate(targetUri.AbsoluteUri);
        }

        public async Task InjectKeyboardShortcutsAsync()
        {
            EnsureReady();
            await _webView.CoreWebView2.ExecuteScriptAsync(KeyboardShortcutScript);
        }

        public async Task SetBackgroundAsync(Uri backgroundImageUri)
        {
            ArgumentNullException.ThrowIfNull(backgroundImageUri);

            EnsureReady();
            string argument = JsonSerializer.Serialize(
                backgroundImageUri.AbsoluteUri,
                ImageOcclusionEditorWinUI3.JsonContext.Default.String);
            string script = $"svgEditor.setBackground(\"\", {argument})";
            await _webView.CoreWebView2.ExecuteScriptAsync(script);
        }

        public async Task SetSvgContentAsync(string svg)
        {
            ArgumentNullException.ThrowIfNull(svg);

            EnsureReady();

            string argument = JsonSerializer.Serialize(
                svg,
                ImageOcclusionEditorWinUI3.JsonContext.Default.String);
            string script = $"svgEditor.loadSvgString({argument})";
            string result = await _webView.CoreWebView2.ExecuteScriptAsync(script);

            if (result == "false")
            {
                throw new InvalidOperationException("Failed to set SVG in browser.");
            }
        }

        public async Task<string> GetSvgContentAsync()
        {
            EnsureReady();
            string result = await _webView.CoreWebView2.ExecuteScriptAsync(
                "svgEditor.svgCanvas.svgCanvasToString()");
            return JsonSerializer.Deserialize(
                result,
                ImageOcclusionEditorWinUI3.JsonContext.Default.String) ?? string.Empty;
        }

        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            _isReady = false;
            _backgroundBytes = null;
            _editorUri = null;
            _webView.NavigationCompleted -= HandleNavigationCompleted;
            _webView.WebMessageReceived -= HandleWebMessageReceived;
            if (_webView.CoreWebView2 is { } core)
            {
                core.NavigationStarting -= HandleNavigationStarting;
                core.NewWindowRequested -= HandleNewWindowRequested;
                core.WebResourceRequested -= HandleWebResourceRequested;
            }
        }

        private void ConfigureWebView()
        {
            var settings = _webView.CoreWebView2.Settings;
            settings.AreHostObjectsAllowed = false;
            settings.IsWebMessageEnabled = true;
            settings.AreDevToolsEnabled = false;
            settings.IsGeneralAutofillEnabled = false;

            var core = _webView.CoreWebView2;
            core.SetVirtualHostNameToFolderMapping(
                SvgEditorNavigationBuilder.EditorHost,
                Path.Combine(AppContext.BaseDirectory, "svg-edit"),
                CoreWebView2HostResourceAccessKind.Deny);
            core.AddWebResourceRequestedFilter(
                "https://" + SvgEditorNavigationBuilder.BackgroundHost + "/*",
                CoreWebView2WebResourceContext.All,
                CoreWebView2WebResourceRequestSourceKinds.Document);
            core.WebResourceRequested += HandleWebResourceRequested;
            core.NavigationStarting += HandleNavigationStarting;
            core.NewWindowRequested += HandleNewWindowRequested;
        }

        private void HandleNavigationCompleted(
            object? sender,
            CoreWebView2NavigationCompletedEventArgs e)
        {
            if (!e.IsSuccess || !IsEditorUri(_webView.CoreWebView2.Source))
            {
                return;
            }

            if (_isReady)
            {
                return;
            }

            _isReady = true;
            Ready?.Invoke(this, EventArgs.Empty);
        }

        private void HandleWebMessageReceived(
            object? sender,
            CoreWebView2WebMessageReceivedEventArgs e)
        {
            if (!IsEditorUri(e.Source) || !IsEditorUri(_webView.CoreWebView2.Source))
            {
                return;
            }

            string message = e.TryGetWebMessageAsString();

            switch (message?.ToLowerInvariant())
            {
                case "cancel":
                    CancelRequested?.Invoke(this, EventArgs.Empty);
                    break;
                case "save":
                    SaveRequested?.Invoke(this, EventArgs.Empty);
                    break;
                case "saveexit":
                    SaveAndExitRequested?.Invoke(this, EventArgs.Empty);
                    break;
            }
        }

        private bool IsEditorUri(string uri)
        {
            if (_editorUri is null)
            {
                return false;
            }

            int fragmentIndex = uri.IndexOf('#');
            ReadOnlySpan<char> documentUri = fragmentIndex < 0
                ? uri.AsSpan()
                : uri.AsSpan(0, fragmentIndex);
            return documentUri.Equals(_editorUri.AsSpan(), StringComparison.Ordinal);
        }

        private void HandleNavigationStarting(
            CoreWebView2 sender,
            CoreWebView2NavigationStartingEventArgs e)
        {
            if (!IsEditorUri(e.Uri))
            {
                e.Cancel = true;
                return;
            }

            _isReady = false;
        }

        private void HandleNewWindowRequested(
            CoreWebView2 sender,
            CoreWebView2NewWindowRequestedEventArgs e)
        {
            e.Handled = true;
        }

        private void HandleWebResourceRequested(
            CoreWebView2 sender,
            CoreWebView2WebResourceRequestedEventArgs e)
        {
            var environment = sender.Environment;
            if (!string.Equals(
                    e.Request.Uri,
                    SvgEditorNavigationBuilder.BackgroundUrl,
                    StringComparison.Ordinal) ||
                !string.Equals(e.Request.Method, "GET", StringComparison.Ordinal) ||
                e.ResourceContext != CoreWebView2WebResourceContext.Image ||
                _backgroundBytes is null)
            {
                e.Response = environment.CreateWebResourceResponse(
                    null, 404, "Not Found", "Cache-Control: no-store");
                return;
            }

            // WebView2 retains the stream for asynchronous consumption. The stream
            // holds only managed memory and no open file handle.
            var stream = new MemoryStream(_backgroundBytes, writable: false)
                .AsRandomAccessStream();
            e.Response = environment.CreateWebResourceResponse(
                stream,
                200,
                "OK",
                "Content-Type: image/png\r\nX-Content-Type-Options: nosniff\r\n" +
                "Cache-Control: no-store");
        }

        private void EnsureReady()
        {
            if (!_isReady || _webView.CoreWebView2 is null ||
                !IsEditorUri(_webView.CoreWebView2.Source))
            {
                throw new InvalidOperationException("WebView2 is not ready.");
            }
        }
    }
}
