// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using Microsoft.Extensions.FileProviders;
using WebHdfs.Extensions.FileProviders.Models;

namespace WebHdfs.Extensions.FileProviders
{
    /// <summary>
    /// Represents the contents of a directory in HDFS accessed through WebHDFS protocol.
    /// </summary>
    /// <remarks>
    /// This class implements <see cref="IDirectoryContents"/> to provide enumerable access
    /// to files and subdirectories within an HDFS directory via the WebHDFS REST API.
    /// </remarks>
    public class WebHdfsDirectoryContents : IDirectoryContents, IDisposable
    {
        private readonly WebHdfsFileInfo directoryInfo;
        private bool disposedValue;

        /// <summary>
        /// Initializes a new instance of the <see cref="WebHdfsDirectoryContents"/> class.
        /// </summary>
        /// <param name="directoryInfo">
        /// The <see cref="WebHdfsFileInfo"/> representing the directory to enumerate.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="directoryInfo"/> is null.
        /// </exception>
        public WebHdfsDirectoryContents(WebHdfsFileInfo directoryInfo)
        {
            this.directoryInfo = directoryInfo;
        }

        /// <inheritdoc/>
        public bool Exists => this.directoryInfo.Exists;

        /// <inheritdoc/>
        public IEnumerator<IFileInfo> GetEnumerator()
        {
            var responseContent = this.directoryInfo.GetFileStatuses().GetAwaiter().GetResult();
            using (var document = JsonDocument.Parse(responseContent))
            {
                var fileStatusArray = document.RootElement
                    .GetProperty("FileStatuses")
                    .GetProperty("FileStatus");

                var fileStatuses = JsonSerializer.Deserialize(
                    fileStatusArray.GetRawText(),
                    WebHdfsJsonSerializerContext.Default.WebHdfsFileStatusArray);

                bool shareHttpClient = !this.directoryInfo.OwnsHttpClient;
                return (fileStatuses ?? Array.Empty<WebHdfsFileStatus>()).Select(
                    s => new WebHdfsFileInfo(
                        this.directoryInfo.NameNodeUri,
                        Path.Combine(
                            this.directoryInfo.RelativePath, s.PathSuffix ?? string.Empty),
                        s,
                        shareHttpClient ? this.directoryInfo.HttpClient : new HttpClient(),
                        ownsHttpClient: !shareHttpClient) as IFileInfo).GetEnumerator();
            }
        }

        /// <inheritdoc/>
        IEnumerator IEnumerable.GetEnumerator()
        {
            return this.GetEnumerator();
        }

        /// <inheritdoc/>
        public void Dispose()
        {
            // 不要更改此代码。请将清理代码放入“Dispose(bool disposing)”方法中
            this.Dispose(disposing: true);
            GC.SuppressFinalize(this);
        }

        /// <summary>
        /// Performs application-defined tasks associated with freeing, releasing, or resetting
        /// unmanaged resources.
        /// </summary>
        /// <param name="disposing">true if disposing; otherwise, false.</param>
        protected virtual void Dispose(bool disposing)
        {
            if (!this.disposedValue)
            {
                if (disposing)
                {
                    this.directoryInfo.Dispose();
                }

                this.disposedValue = true;
            }
        }
    }
}
