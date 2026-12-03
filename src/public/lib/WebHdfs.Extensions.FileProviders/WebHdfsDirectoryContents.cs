// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System.Collections;
using System.Collections.Generic;
using Microsoft.Extensions.FileProviders;

namespace WebHdfs.Extensions.FileProviders
{
    /// <summary>
    /// Represents a materialized WebHDFS directory listing.
    /// </summary>
    public sealed class WebHdfsDirectoryContents : IDirectoryContents
    {
        private readonly IReadOnlyList<IFileInfo> entries;

        internal WebHdfsDirectoryContents(IReadOnlyList<IFileInfo> entries)
        {
            this.entries = entries;
        }

        /// <inheritdoc/>
        public bool Exists => true;

        /// <inheritdoc/>
        public IEnumerator<IFileInfo> GetEnumerator() => this.entries.GetEnumerator();

        /// <inheritdoc/>
        IEnumerator IEnumerable.GetEnumerator() => this.GetEnumerator();
    }
}
