// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System.Text.Json.Serialization;

namespace WebHdfs.Extensions.FileProviders.Models
{
    [JsonSourceGenerationOptions(UseStringEnumConverter = true)]
    [JsonSerializable(typeof(WebHdfsErrorResponse))]
    [JsonSerializable(typeof(WebHdfsFileStatus))]
    [JsonSerializable(typeof(WebHdfsFileStatus[]))]
    internal partial class WebHdfsJsonSerializerContext : JsonSerializerContext
    {
    }
}
