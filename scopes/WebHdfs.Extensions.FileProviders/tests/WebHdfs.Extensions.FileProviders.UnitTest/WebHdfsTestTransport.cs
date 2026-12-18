// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.Collections.Concurrent;
using System.Globalization;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace WebHdfs.Extensions.FileProviders.UnitTest
{
    internal sealed class WebHdfsTestTransport : HttpMessageHandler
    {
        public const long ModificationTime = 1700000000000;

        private readonly ConcurrentQueue<Uri> requests = new ConcurrentQueue<Uri>();
        private readonly Func<Uri, CancellationToken, Task<HttpResponseMessage>> respond;

        public WebHdfsTestTransport(Func<Uri, HttpResponseMessage> respond)
            : this((uri, _) => Task.FromResult(respond(uri)))
        {
        }

        public WebHdfsTestTransport(Func<Uri, CancellationToken, Task<HttpResponseMessage>> respond)
        {
            this.respond = respond;
        }

        public Uri[] RequestUris => this.requests.ToArray();

        public static HttpResponseMessage FileStatus(
            string type = "FILE",
            long length = 11,
            long? fileId = null,
            long modificationTime = ModificationTime)
        {
            return Json(
                "{\"FileStatus\":" +
                    StatusEntry(string.Empty, type, length, fileId, modificationTime) + "}");
        }

        public static HttpResponseMessage ListStatus(params string[] entries)
        {
            return Json("{\"FileStatuses\":{\"FileStatus\":[" + string.Join(",", entries) + "]}}");
        }

        public static string StatusEntry(
            string name,
            string type = "FILE",
            long length = 11,
            long? fileId = null,
            long modificationTime = ModificationTime)
        {
            string identity = fileId.HasValue
                ? string.Create(CultureInfo.InvariantCulture, $",\"fileId\":{fileId.Value}")
                : string.Empty;
            string metadata = string.Create(
                CultureInfo.InvariantCulture,
                $"\"length\":{length},\"modificationTime\":{modificationTime}{identity}");
            return $"{{\"pathSuffix\":{JsonSerializer.Serialize(name)},\"type\":\"{type}\"," +
                metadata + "}";
        }

        public static HttpResponseMessage Error(
            HttpStatusCode status, string exception, string message)
        {
            return Json(
                $"{{\"RemoteException\":{{\"exception\":{JsonSerializer.Serialize(exception)}," +
                    $"\"message\":{JsonSerializer.Serialize(message)}}}}}",
                status);
        }

        public static HttpResponseMessage Json(
            string json, HttpStatusCode status = HttpStatusCode.OK)
        {
            return new HttpResponseMessage(status)
            {
                Content = new StringContent(json, Encoding.UTF8, "application/json"),
            };
        }

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            var uri = request.RequestUri!;
            this.requests.Enqueue(uri);
            return this.respond(uri, cancellationToken);
        }
    }
}
