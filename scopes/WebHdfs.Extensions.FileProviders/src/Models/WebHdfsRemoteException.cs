// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System.Text.Json.Serialization;

namespace WebHdfs.Extensions.FileProviders.Models
{
    /// <summary>
    /// Represents the remote exception details from a WebHDFS error response.
    /// </summary>
    internal class WebHdfsRemoteException
    {
        /// <summary>
        /// Gets or sets the Java exception's simple class name.
        /// </summary>
        [JsonPropertyName("exception")]
        public string? Exception { get; set; }

        /// <summary>
        /// Gets or sets the exception message.
        /// </summary>
        /// <remarks>
        /// This is the primary error message returned by the WebHDFS server.
        /// </remarks>
        [JsonPropertyName("message")]
        public string? Message { get; set; }
    }
}
