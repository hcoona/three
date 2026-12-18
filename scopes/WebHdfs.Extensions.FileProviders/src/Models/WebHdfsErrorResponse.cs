// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System.Text.Json.Serialization;

namespace WebHdfs.Extensions.FileProviders.Models
{
    /// <summary>
    /// Represents a WebHDFS error response according to the official WebHDFS REST API
    /// specification.
    /// </summary>
    /// <remarks>
    /// Based on the RemoteException JSON Schema from:
    /// https://hadoop.apache.org/docs/stable/hadoop-project-dist/hadoop-hdfs/WebHDFS.html
    /// (RemoteException JSON schema).
    ///
    /// Only includes essential properties for maximum compatibility across HDFS versions.
    /// </remarks>
    internal class WebHdfsErrorResponse
    {
        /// <summary>
        /// Gets or sets the remote exception details.
        /// </summary>
        [JsonPropertyName(nameof(RemoteException))]
        public WebHdfsRemoteException? RemoteException { get; set; }
    }
}
