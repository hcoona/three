// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System.Text.Json;
using System.Text.Json.Serialization;

namespace WebHdfs.Extensions.FileProviders.Models
{
    /// <summary>
    /// File type enumeration based on WebHDFS API specification.
    /// </summary>
    internal enum WebHdfsFileType
    {
        /// <summary>
        /// Unspecified or unknown file type.
        /// </summary>
        Unspecified = 0,

        /// <summary>
        /// Regular file.
        /// </summary>
        FILE = 1,

        /// <summary>
        /// Directory.
        /// </summary>
        DIRECTORY = 2,

        /// <summary>
        /// Symbolic link.
        /// </summary>
        SYMLINK = 3,
    }

    /// <summary>
    /// Represents the status of a file or directory in WebHDFS.
    /// Only includes essential fields for maximum compatibility across HDFS versions.
    /// </summary>
    internal class WebHdfsFileStatus
    {
        /// <summary>
        /// Gets or sets the number of bytes in a file. Zero for directories.
        /// </summary>
        [JsonPropertyName("length")]
        [JsonRequired]
        public long Length { get; set; }

        /// <summary>
        /// Gets or sets the modification time as Unix timestamp in milliseconds.
        /// </summary>
        [JsonPropertyName("modificationTime")]
        [JsonRequired]
        public long ModificationTime { get; set; }

        /// <summary>
        /// Gets or sets the inode identity, when supplied by the backend.
        /// </summary>
        [JsonPropertyName("fileId")]
        public long? FileId { get; set; }

        /// <summary>
        /// Gets or sets the path suffix (relative to the requested path).
        /// May be null for some API responses.
        /// </summary>
        [JsonPropertyName("pathSuffix")]
        public string? PathSuffix { get; set; }

        /// <summary>
        /// Gets or sets the type name sent by WebHDFS.
        /// </summary>
        [JsonPropertyName("type")]
        [JsonRequired]
        public string? WireType { get; set; }

        internal WebHdfsFileType Type => this.WireType switch
        {
            nameof(WebHdfsFileType.FILE) => WebHdfsFileType.FILE,
            nameof(WebHdfsFileType.DIRECTORY) => WebHdfsFileType.DIRECTORY,
            nameof(WebHdfsFileType.SYMLINK) => WebHdfsFileType.SYMLINK,
            _ => WebHdfsFileType.Unspecified,
        };

        internal static WebHdfsFileStatus ParseJson(string json)
        {
            using var document = JsonDocument.Parse(json);
            var element = ReadProperty(document.RootElement, "FileStatus");
            return element.Deserialize(WebHdfsJsonSerializerContext.Default.WebHdfsFileStatus)
                ?? throw new JsonException("The WebHDFS file status is null.");
        }

        internal static WebHdfsFileStatus[] ParseListJson(string json)
        {
            using var document = JsonDocument.Parse(json);
            var statuses = ReadProperty(document.RootElement, "FileStatuses");
            var element = ReadProperty(statuses, "FileStatus");
            return element.Deserialize(WebHdfsJsonSerializerContext.Default.WebHdfsFileStatusArray)
                ?? throw new JsonException("The WebHDFS directory listing is null.");
        }

        private static JsonElement ReadProperty(JsonElement element, string name)
        {
            if (element.ValueKind != JsonValueKind.Object ||
                !element.TryGetProperty(name, out var value))
            {
                throw new JsonException($"The WebHDFS response lacks the '{name}' property.");
            }

            return value;
        }
    }
}
