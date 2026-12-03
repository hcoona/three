// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Http;
using System.Threading;
using Microsoft.Extensions.FileProviders;
using Microsoft.Extensions.Primitives;
using WebHdfs.Extensions.FileProviders.Models;

namespace WebHdfs.Extensions.FileProviders
{
    /// <summary>
    /// Provides read-only access to a mounted HDFS directory through WebHDFS.
    /// </summary>
    public class WebHdfsFileProvider : IFileProvider, IDisposable
    {
        private static readonly TimeSpan DefaultInterval = TimeSpan.FromSeconds(5);
        private readonly HttpClient httpClient;
        private readonly bool ownsHttpClient;
        private readonly WebHdfsProtocol protocol;
        private readonly HashSet<PollingFileChangeToken> activeTokens =
            new HashSet<PollingFileChangeToken>();

        private long defaultPollingTicks;
        private int disposed;

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts the HDFS root with a five-second default polling interval.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        public WebHdfsFileProvider(Uri nameNodeUri)
            : this(nameNodeUri, DefaultInterval)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts the HDFS root with an owned HTTP client.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        /// <param name="defaultPollingInterval">The default interval for new watches.</param>
        public WebHdfsFileProvider(Uri nameNodeUri, TimeSpan defaultPollingInterval)
            : this(nameNodeUri, "/", defaultPollingInterval)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts the HDFS root with a supplied HTTP client and the default polling interval.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        /// <param name="httpClient">The client to reuse for WebHDFS requests.</param>
        /// <param name="disposeClient">Whether the provider owns the supplied client.</param>
        public WebHdfsFileProvider(Uri nameNodeUri, HttpClient httpClient, bool disposeClient)
            : this(nameNodeUri, DefaultInterval, httpClient, disposeClient)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts the HDFS root with a caller-supplied HTTP client.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        /// <param name="defaultPollingInterval">The default interval for new watches.</param>
        /// <param name="httpClient">The client to reuse for WebHDFS requests.</param>
        /// <param name="disposeClient">Whether the provider owns the supplied client.</param>
        public WebHdfsFileProvider(
            Uri nameNodeUri,
            TimeSpan defaultPollingInterval,
            HttpClient httpClient,
            bool disposeClient = false)
            : this(nameNodeUri, "/", defaultPollingInterval, httpClient, disposeClient)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts the HDFS root with a supplied HTTP handler and the default polling interval.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        /// <param name="handler">The HTTP handler used by the provider's client.</param>
        /// <param name="disposeHandler">Whether the provider owns the supplied handler.</param>
        public WebHdfsFileProvider(Uri nameNodeUri, HttpMessageHandler handler, bool disposeHandler)
            : this(nameNodeUri, DefaultInterval, handler, disposeHandler)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts the HDFS root with a caller-supplied HTTP handler.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        /// <param name="defaultPollingInterval">The default interval for new watches.</param>
        /// <param name="handler">The HTTP handler used by the provider's client.</param>
        /// <param name="disposeHandler">Whether the provider owns the supplied handler.</param>
        public WebHdfsFileProvider(
            Uri nameNodeUri,
            TimeSpan defaultPollingInterval,
            HttpMessageHandler handler,
            bool disposeHandler = true)
            : this(nameNodeUri, "/", defaultPollingInterval, handler, disposeHandler)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts a directory with an owned HTTP client.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        /// <param name="root">The absolute HDFS path of the mount.</param>
        /// <param name="defaultPollingInterval">The default interval for new watches.</param>
        public WebHdfsFileProvider(Uri nameNodeUri, string root, TimeSpan defaultPollingInterval)
            : this(nameNodeUri, root, defaultPollingInterval, null, null, disposeTransport: true)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts a directory with a caller-supplied HTTP client.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        /// <param name="root">The absolute HDFS path of the mount.</param>
        /// <param name="defaultPollingInterval">The default interval for new watches.</param>
        /// <param name="httpClient">The client to reuse for WebHDFS requests.</param>
        /// <param name="disposeClient">Whether the provider owns the supplied client.</param>
        public WebHdfsFileProvider(
            Uri nameNodeUri,
            string root,
            TimeSpan defaultPollingInterval,
            HttpClient httpClient,
            bool disposeClient = false)
            : this(
                nameNodeUri,
                root,
                defaultPollingInterval,
                httpClient ?? throw new ArgumentNullException(nameof(httpClient)),
                null,
                disposeClient)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class
        /// that mounts a directory with a caller-supplied HTTP handler.
        /// </summary>
        /// <param name="nameNodeUri">The HTTP or HTTPS base URI before <c>/webhdfs/v1</c>.</param>
        /// <param name="root">The absolute HDFS path of the mount.</param>
        /// <param name="defaultPollingInterval">The default interval for new watches.</param>
        /// <param name="handler">The HTTP handler used by the provider's client.</param>
        /// <param name="disposeHandler">Whether the provider owns the supplied handler.</param>
        public WebHdfsFileProvider(
            Uri nameNodeUri,
            string root,
            TimeSpan defaultPollingInterval,
            HttpMessageHandler handler,
            bool disposeHandler = true)
            : this(
                nameNodeUri,
                root,
                defaultPollingInterval,
                null,
                handler ?? throw new ArgumentNullException(nameof(handler)),
                disposeHandler)
        {
        }

        private WebHdfsFileProvider(
            Uri nameNodeUri,
            string root,
            TimeSpan defaultPollingInterval,
            HttpClient? httpClient,
            HttpMessageHandler? handler,
            bool disposeTransport)
        {
            this.NameNodeUri = nameNodeUri ?? throw new ArgumentNullException(nameof(nameNodeUri));
            if (!nameNodeUri.IsAbsoluteUri ||
                (nameNodeUri.Scheme != Uri.UriSchemeHttp &&
                    nameNodeUri.Scheme != Uri.UriSchemeHttps))
            {
                throw new ArgumentException(
                    "The endpoint must be an absolute HTTP or HTTPS URI.", nameof(nameNodeUri));
            }

            string? normalizedRoot = WebHdfsPath.Normalize(
                root ?? throw new ArgumentNullException(nameof(root)));
            if (root.Length == 0 || !WebHdfsPath.IsSeparator(root[0]) || normalizedRoot is null)
            {
                throw new ArgumentException(
                    "The mount root must be an absolute HDFS path.", nameof(root));
            }

            this.Root = "/" + normalizedRoot;
            this.DefaultPollingInterval = defaultPollingInterval;
            bool usesDefaultTransport = httpClient is null && handler is null;
            this.httpClient = httpClient ?? new HttpClient(
                handler ?? new HttpClientHandler { AllowAutoRedirect = false }, disposeTransport);
            this.ownsHttpClient = httpClient is null || disposeTransport;
            this.protocol = new WebHdfsProtocol(nameNodeUri, this.httpClient, usesDefaultTransport);
        }

        /// <summary>
        /// Gets the configured WebHDFS endpoint base URI.
        /// </summary>
        public Uri NameNodeUri { get; }

        /// <summary>
        /// Gets the normalized, absolute HDFS path of the mount.
        /// </summary>
        public string Root { get; }

        /// <summary>
        /// Gets or sets the default watch interval. A nonpositive interval disables polling.
        /// </summary>
        public TimeSpan DefaultPollingInterval
        {
            get => TimeSpan.FromTicks(Interlocked.Read(ref this.defaultPollingTicks));
            set => Interlocked.Exchange(ref this.defaultPollingTicks, value.Ticks);
        }

        internal bool IsDisposed => Volatile.Read(ref this.disposed) != 0;

        /// <inheritdoc/>
        public IDirectoryContents GetDirectoryContents(string subpath)
        {
            this.ThrowIfDisposed();
            string? relativePath = WebHdfsPath.Normalize(subpath);
            if (relativePath is null)
            {
                return NotFoundDirectoryContents.Singleton;
            }

            string logicalPath = WebHdfsPath.Join(this.Root, relativePath);
            var listing = this.protocol.ListDirectory(logicalPath);
            if (listing is null)
            {
                return NotFoundDirectoryContents.Singleton;
            }

            var entries = new List<IFileInfo>(listing.Length);
            foreach (var entry in listing)
            {
                if (entry.Type != WebHdfsFileType.SYMLINK)
                {
                    entries.Add(new WebHdfsFileInfo(
                        this, WebHdfsPath.Join(logicalPath, entry.PathSuffix!), entry));
                }
            }

            return new WebHdfsDirectoryContents(entries);
        }

        /// <inheritdoc/>
        public IFileInfo GetFileInfo(string subpath)
        {
            this.ThrowIfDisposed();
            string? relativePath = WebHdfsPath.Normalize(subpath);
            if (relativePath is null || WebHdfsPath.HasTrailingSeparator(subpath))
            {
                return new NotFoundFileInfo(WebHdfsPath.GetLeafName(subpath));
            }

            if (relativePath.Length == 0)
            {
                return new NotFoundFileInfo(string.Empty);
            }

            string logicalPath = WebHdfsPath.Join(this.Root, relativePath);
            var status = this.protocol.GetStatus(logicalPath);
            return status?.Type == WebHdfsFileType.FILE
                ? new WebHdfsFileInfo(this, logicalPath, status)
                : new NotFoundFileInfo(WebHdfsPath.GetLogicalLeafName(logicalPath));
        }

        /// <inheritdoc/>
        public IChangeToken Watch(string filter) => this.Watch(filter, this.DefaultPollingInterval);

        /// <summary>
        /// Watches an exact path or a case-sensitive, single-directory file glob.
        /// </summary>
        /// <param name="filter">The path or glob relative to the mount root.</param>
        /// <param name="pollingInterval">The poll interval. Nonpositive values disable it.</param>
        /// <returns>
        /// A one-shot change token, or <see cref="NullChangeToken"/> for unsupported watches.
        /// </returns>
        public IChangeToken Watch(string filter, TimeSpan pollingInterval)
        {
            if (pollingInterval <= TimeSpan.Zero || this.IsDisposed)
            {
                return NullChangeToken.Singleton;
            }

            var watch = WebHdfsWatchFilter.Create(this.Root, filter);
            if (watch is null)
            {
                return NullChangeToken.Singleton;
            }

            var token = new PollingFileChangeToken(
                this, () => watch.Observe(this.protocol), pollingInterval);
            return this.IsDisposed ? NullChangeToken.Singleton : token;
        }

        /// <inheritdoc/>
        public void Dispose()
        {
            this.Dispose(disposing: true);
            GC.SuppressFinalize(this);
        }

        internal Stream OpenFile(string logicalPath)
        {
            this.ThrowIfDisposed();
            return this.protocol.OpenFile(logicalPath);
        }

        internal bool TrackToken(PollingFileChangeToken token)
        {
            lock (this.activeTokens)
            {
                return !this.IsDisposed && this.activeTokens.Add(token);
            }
        }

        internal void UntrackToken(PollingFileChangeToken token)
        {
            lock (this.activeTokens)
            {
                this.activeTokens.Remove(token);
            }
        }

        /// <summary>
        /// Stops polling and releases HTTP transport owned by the provider.
        /// </summary>
        /// <param name="disposing">Whether managed resources should be released.</param>
        protected virtual void Dispose(bool disposing)
        {
            if (!disposing || Interlocked.Exchange(ref this.disposed, 1) != 0)
            {
                return;
            }

            PollingFileChangeToken[] tokens;
            lock (this.activeTokens)
            {
                tokens = new PollingFileChangeToken[this.activeTokens.Count];
                this.activeTokens.CopyTo(tokens);
                this.activeTokens.Clear();
            }

            foreach (var token in tokens)
            {
                token.StopPolling();
            }

            if (this.ownsHttpClient)
            {
                this.httpClient.Dispose();
            }
        }

        private void ThrowIfDisposed()
        {
#if NET8_0_OR_GREATER
            ObjectDisposedException.ThrowIf(this.IsDisposed, this);
#else
            if (this.IsDisposed)
            {
                throw new ObjectDisposedException(nameof(WebHdfsFileProvider));
            }
#endif
        }
    }
}
