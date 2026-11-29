// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System.Text.Json.Serialization;

namespace WebHdfs.Extensions.FileProviders.Models
{
    /// <summary>
    /// Represents the remote exception details from a WebHDFS error response.
    /// </summary>
    /// <remarks>
    /// Contains only the essential 'message' property as specified in the WebHDFS documentation.
    /// The 'exception' and 'javaClassName' properties are optional and omitted for compatibility.
    /// </remarks>
    internal class WebHdfsRemoteException
    {
        /// <summary>
        /// Gets or sets the exception message.
        /// </summary>
        /// <remarks>
        /// This is the primary error message returned by the WebHDFS server.
        /// </remarks>
        [JsonPropertyName("message")]
#if !NETSTANDARD2_0 && !NET462
        public string? Message { get; set; }
#else
        public string Message { get; set; }
#endif
    }
}
