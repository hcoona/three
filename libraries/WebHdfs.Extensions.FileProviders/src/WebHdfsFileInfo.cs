// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System;
using System.IO;
using Microsoft.Extensions.FileProviders;
using WebHdfs.Extensions.FileProviders.Models;

namespace WebHdfs.Extensions.FileProviders
{
    /// <summary>
    /// Represents metadata captured by a WebHDFS file provider at lookup or listing time.
    /// </summary>
    public sealed class WebHdfsFileInfo : IFileInfo
    {
        private readonly WebHdfsFileProvider provider;
        private readonly string logicalPath;

        internal WebHdfsFileInfo(
            WebHdfsFileProvider provider, string logicalPath, WebHdfsFileStatus status)
        {
            this.provider = provider;
            this.logicalPath = logicalPath;
            int relativeStart = provider.Root == "/" ? 1 : provider.Root.Length + 1;
            this.RelativePath = logicalPath.Substring(relativeStart);
            this.Name = WebHdfsPath.GetLogicalLeafName(logicalPath);
            this.LastModified = DateTimeOffset.FromUnixTimeMilliseconds(status.ModificationTime);
            this.IsDirectory = status.Type == WebHdfsFileType.DIRECTORY;
            this.Length = this.IsDirectory ? -1 : status.Length;
        }

        /// <summary>
        /// Gets the configured WebHDFS endpoint base URI.
        /// </summary>
        public Uri NameNodeUri => this.provider.NameNodeUri;

        /// <summary>
        /// Gets the normalized path relative to the provider's mount root.
        /// </summary>
        public string RelativePath { get; }

        /// <inheritdoc/>
        public bool Exists => true;

        /// <inheritdoc/>
        public long Length { get; }

        /// <inheritdoc/>
        public string? PhysicalPath => null;

        /// <inheritdoc/>
        public string Name { get; }

        /// <inheritdoc/>
        public DateTimeOffset LastModified { get; }

        /// <inheritdoc/>
        public bool IsDirectory { get; }

        /// <inheritdoc/>
        /// <remarks>
        /// Opens the file currently at this path. The stream length can differ from the
        /// captured <see cref="Length"/>. The caller owns the returned stream.
        /// </remarks>
        public Stream CreateReadStream()
        {
            if (this.IsDirectory)
            {
                throw new InvalidOperationException("A directory cannot be opened as a stream.");
            }

            return this.provider.OpenFile(this.logicalPath);
        }
    }
}
