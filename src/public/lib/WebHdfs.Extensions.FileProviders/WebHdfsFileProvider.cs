// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.Net.Http;
using Microsoft.Extensions.FileProviders;
using Microsoft.Extensions.Primitives;

namespace WebHdfs.Extensions.FileProviders
{
    /// <summary>
    /// Provides an implementation of <see cref="IFileProvider"/> for HDFS through WebHDFS protocol.
    /// This file provider allows accessing HDFS files and directories using the REST API provided
    /// by WebHDFS.
    /// </summary>
    /// <remarks>
    /// WebHDFS is a REST API to access Hadoop Distributed File System (HDFS).
    /// For more information, see:
    /// https://hadoop.apache.org/docs/stable/hadoop-project-dist/hadoop-hdfs/WebHDFS.html.
    /// </remarks>
    public class WebHdfsFileProvider : IFileProvider, IDisposable
    {
        private readonly HttpClient httpClient;
        private readonly bool ownsHttpClient;
        private bool disposedValue;

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class with default
        /// polling interval.
        /// </summary>
        /// <param name="nameNodeUri">
        /// The URI of the HDFS NameNode, including protocol, host and port (e.g.,
        /// http://namenode:9870).
        /// </param>
        /// <remarks>
        /// This constructor creates and owns an internal <see cref="HttpClient"/> instance that is
        /// reused across operations and disposed when <see cref="Dispose()"/> is called.
        /// </remarks>
        /// <example>
        /// <code>
        /// using var provider = new WebHdfsFileProvider(new Uri("http://namenode:9870"));
        /// </code>
        /// </example>
        public WebHdfsFileProvider(Uri nameNodeUri)
            : this(nameNodeUri, TimeSpan.FromSeconds(5))
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class with specified
        /// polling interval.
        /// </summary>
        /// <param name="nameNodeUri">
        /// The URI of the HDFS NameNode, including protocol, host and port (e.g.,
        /// http://namenode:9870).
        /// </param>
        /// <param name="defaultPollingInterval">
        /// The default interval for polling file changes when watching files.
        /// </param>
        /// <remarks>
        /// This constructor creates and owns an internal <see cref="HttpClient"/> instance that is
        /// reused across operations and disposed when <see cref="Dispose()"/> is called.
        /// </remarks>
        /// <example>
        /// <code>
        /// using var provider = new WebHdfsFileProvider(
        ///     new Uri("http://namenode:9870"),
        ///     TimeSpan.FromSeconds(10));
        /// </code>
        /// </example>
        public WebHdfsFileProvider(Uri nameNodeUri, TimeSpan defaultPollingInterval)
            : this(nameNodeUri, defaultPollingInterval, new HttpClient(), disposeClient: true)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class with a
        /// caller-supplied <see cref="HttpClient"/> and default polling interval.
        /// </summary>
        /// <param name="nameNodeUri">
        /// The URI of the HDFS NameNode, including protocol, host and port (e.g.,
        /// http://namenode:9870).
        /// </param>
        /// <param name="httpClient">
        /// The <see cref="HttpClient"/> instance to reuse for WebHDFS requests.
        /// </param>
        /// <param name="disposeClient">
        /// <see langword="true"/> to dispose <paramref name="httpClient"/> when this provider is
        /// disposed; <see langword="false"/> if the caller retains ownership of
        /// <paramref name="httpClient"/>. Defaults to <see langword="false"/>.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="httpClient"/> is <see langword="null"/>.
        /// </exception>
        public WebHdfsFileProvider(
            Uri nameNodeUri,
            HttpClient httpClient,
            bool disposeClient = false)
            : this(nameNodeUri, TimeSpan.FromSeconds(5), httpClient, disposeClient)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class with specified
        /// polling interval and a caller-supplied <see cref="HttpClient"/>.
        /// </summary>
        /// <param name="nameNodeUri">
        /// The URI of the HDFS NameNode, including protocol, host and port (e.g.,
        /// http://namenode:9870).
        /// </param>
        /// <param name="defaultPollingInterval">
        /// The default interval for polling file changes when watching files.
        /// </param>
        /// <param name="httpClient">
        /// The <see cref="HttpClient"/> instance to reuse for WebHDFS requests.
        /// </param>
        /// <param name="disposeClient">
        /// <see langword="true"/> to dispose <paramref name="httpClient"/> when this provider is
        /// disposed; <see langword="false"/> if the caller retains ownership of
        /// <paramref name="httpClient"/>. Defaults to <see langword="false"/>.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="httpClient"/> is <see langword="null"/>.
        /// </exception>
        public WebHdfsFileProvider(
            Uri nameNodeUri,
            TimeSpan defaultPollingInterval,
            HttpClient httpClient,
            bool disposeClient = false)
        {
            this.NameNodeUri = nameNodeUri;
            this.DefaultPollingInterval = defaultPollingInterval;
            this.httpClient = httpClient ?? throw new ArgumentNullException(nameof(httpClient));
            this.ownsHttpClient = disposeClient;
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class with a
        /// caller-supplied <see cref="HttpMessageHandler"/> and default polling interval.
        /// </summary>
        /// <param name="nameNodeUri">
        /// The URI of the HDFS NameNode, including protocol, host and port (e.g.,
        /// http://namenode:9870).
        /// </param>
        /// <param name="handler">
        /// The <see cref="HttpMessageHandler"/> used to create the provider's shared
        /// <see cref="HttpClient"/>.
        /// </param>
        /// <param name="disposeHandler">
        /// <see langword="true"/> to dispose <paramref name="handler"/> when this provider is
        /// disposed; <see langword="false"/> if the caller retains ownership of
        /// <paramref name="handler"/>. Defaults to <see langword="true"/>.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="handler"/> is <see langword="null"/>.
        /// </exception>
        public WebHdfsFileProvider(
            Uri nameNodeUri,
            HttpMessageHandler handler,
            bool disposeHandler = true)
            : this(nameNodeUri, TimeSpan.FromSeconds(5), handler, disposeHandler)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsFileProvider"/> class with specified
        /// polling interval and a caller-supplied <see cref="HttpMessageHandler"/>.
        /// </summary>
        /// <param name="nameNodeUri">
        /// The URI of the HDFS NameNode, including protocol, host and port (e.g.,
        /// http://namenode:9870).
        /// </param>
        /// <param name="defaultPollingInterval">
        /// The default interval for polling file changes when watching files.
        /// </param>
        /// <param name="handler">
        /// The <see cref="HttpMessageHandler"/> used to create the provider's shared
        /// <see cref="HttpClient"/>.
        /// </param>
        /// <param name="disposeHandler">
        /// <see langword="true"/> to dispose <paramref name="handler"/> when this provider is
        /// disposed; <see langword="false"/> if the caller retains ownership of
        /// <paramref name="handler"/>. Defaults to <see langword="true"/>.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="handler"/> is <see langword="null"/>.
        /// </exception>
        public WebHdfsFileProvider(
            Uri nameNodeUri,
            TimeSpan defaultPollingInterval,
            HttpMessageHandler handler,
            bool disposeHandler = true)
            : this(
                nameNodeUri,
                defaultPollingInterval,
                new HttpClient(
                    handler ?? throw new ArgumentNullException(nameof(handler)),
                    disposeHandler),
                disposeClient: true)
        {
        }

        /// <summary>
        /// Gets the URI of the HDFS NameNode used for WebHDFS API calls.
        /// </summary>
        /// <value>The NameNode URI including protocol, host and port.</value>
        public Uri NameNodeUri { get; }

        /// <summary>
        /// Gets or sets the default polling interval used for file change detection.
        /// </summary>
        /// <value>The default polling interval. Default is 5 seconds.</value>
        public TimeSpan DefaultPollingInterval { get; set; }

        /// <inheritdoc/>
        public IDirectoryContents GetDirectoryContents(string subpath)
        {
            var directoryInfo = new WebHdfsFileInfo(
                this.NameNodeUri,
                subpath,
                this.httpClient,
                ownsHttpClient: false);
            if (directoryInfo.Exists && directoryInfo.IsDirectory)
            {
                return new WebHdfsDirectoryContents(directoryInfo);
            }
            else
            {
                return NotFoundDirectoryContents.Singleton;
            }
        }

        /// <inheritdoc/>
        public IFileInfo GetFileInfo(string subpath)
        {
            return new WebHdfsFileInfo(
                this.NameNodeUri,
                subpath,
                this.httpClient,
                ownsHttpClient: false);
        }

        /// <inheritdoc/>
        public IChangeToken Watch(string filter)
        {
            return this.Watch(filter, this.DefaultPollingInterval);
        }

        /// <summary>
        /// Creates a change token for monitoring file changes with a specified polling interval.
        /// </summary>
        /// <param name="filter">
        /// The path to monitor for changes. Glob patterns are not supported.
        /// </param>
        /// <param name="pollingInterval">
        /// The interval between polling operations to detect changes.
        /// </param>
        /// <returns>A <see cref="IChangeToken"/> that represents the file change
        /// monitoring.</returns>
        /// <exception cref="NotSupportedException">
        /// Thrown when the filter contains wildcard patterns (*).
        /// </exception>
        /// <remarks>
        /// This method uses polling to detect file changes by comparing modification times.
        /// WebHDFS does not support real-time file change notifications, so polling is the only
        /// available method.
        /// Glob pattern monitoring is not supported because it would require inefficient
        /// recursive polling of all matching files through multiple HTTP requests.
        /// </remarks>
        public IChangeToken Watch(string filter, TimeSpan pollingInterval)
        {
#if !NETSTANDARD2_0 && !NET462
            if (filter.Contains('*'))
#else
            if (filter.Contains("*"))
#endif
            {
                // WebHDFS API does not provide real-time file change notifications.
                // Implementing glob pattern watching would require:
                // 1. Recursively enumerate all matching file paths (using LISTSTATUS)
                // 2. Create individual polling monitors for each file (using GETFILESTATUS)
                // 3. Periodically repeat the entire process to detect new/deleted files
                // Recursive polling would generate excessive HTTP requests on large file systems.
                throw new NotSupportedException(
                    "WebHDFS does not support efficient glob pattern watching. " +
                    "The protocol lacks real-time change notifications and would require " +
                    "expensive recursive polling of all matching files.");
            }
            else
            {
                return new PollingFileChangeToken(
                    (WebHdfsFileInfo)this.GetFileInfo(filter),
                    pollingInterval);
            }
        }

        /// <inheritdoc/>
        public void Dispose()
        {
            this.Dispose(disposing: true);
            GC.SuppressFinalize(this);
        }

        /// <summary>
        /// Performs application-defined tasks associated with freeing, releasing, or resetting
        /// unmanaged resources.
        /// </summary>
        /// <param name="disposing">
        /// <see langword="true"/> to release both managed and unmanaged resources;
        /// <see langword="false"/> to release only unmanaged resources.
        /// </param>
        protected virtual void Dispose(bool disposing)
        {
            if (!this.disposedValue)
            {
                if (disposing && this.ownsHttpClient)
                {
                    this.httpClient.Dispose();
                }

                this.disposedValue = true;
            }
        }
    }
}
