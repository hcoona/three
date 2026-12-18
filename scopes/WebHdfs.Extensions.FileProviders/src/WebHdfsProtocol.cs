// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System;
using System.IO;
using System.Net;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using WebHdfs.Extensions.FileProviders.Models;

namespace WebHdfs.Extensions.FileProviders
{
    internal sealed class WebHdfsProtocol
    {
        private static readonly char[] LineEndings = { '\r', '\n' };
        private static readonly long EarliestTimestamp =
            DateTimeOffset.MinValue.ToUnixTimeMilliseconds();

        private static readonly long LatestTimestamp =
            DateTimeOffset.MaxValue.ToUnixTimeMilliseconds();

        private readonly string endpoint;
        private readonly HttpClient client;
        private readonly bool followOpenRedirects;

        public WebHdfsProtocol(Uri nameNodeUri, HttpClient client, bool followOpenRedirects)
        {
            this.endpoint = nameNodeUri.GetLeftPart(UriPartial.Path).TrimEnd('/') + "/webhdfs/v1";
            this.client = client;
            this.followOpenRedirects = followOpenRedirects;
        }

        public WebHdfsFileStatus? GetStatus(string logicalPath)
        {
            var status = RunSynchronously(() => this.ReadMetadataAsync(
                logicalPath, "GETFILESTATUS", WebHdfsFileStatus.ParseJson));
            if (status is not null)
            {
                ValidateStatus(status);
            }

            return status;
        }

        public WebHdfsFileStatus[]? ListDirectory(string logicalPath)
        {
            var entries = RunSynchronously(() => this.ReadMetadataAsync(
                logicalPath, "LISTSTATUS", WebHdfsFileStatus.ParseListJson));
            if (entries is null)
            {
                return null;
            }

            bool hasTargetStatus = false;
            foreach (var entry in entries)
            {
                if (entry?.PathSuffix is not string name ||
                    (name.Length != 0 && !WebHdfsPath.IsChildName(name)))
                {
                    throw new JsonException(
                        "A WebHDFS listing entry must have a valid path suffix.");
                }

                ValidateStatus(entry);
                hasTargetStatus |= name.Length == 0;
            }

            // A valid status for the target itself can also appear in a torn NameNode listing.
            return hasTargetStatus ? null : entries;
        }

        public Stream OpenFile(string logicalPath) =>
            RunSynchronously(() => this.OpenFileAsync(logicalPath));

        private static T RunSynchronously<T>(Func<Task<T>> operation)
        {
            // Caller-provided async HTTP handlers can capture the current UI or test context.
            bool hasDefaultContext = SynchronizationContext.Current is null &&
                TaskScheduler.Current == TaskScheduler.Default;
            var task = hasDefaultContext
                ? operation()
                : Task.Run(operation);
            return task.GetAwaiter().GetResult();
        }

        private static void ValidateStatus(WebHdfsFileStatus status)
        {
            if (status.Type == WebHdfsFileType.Unspecified || status.Length < 0 ||
                status.ModificationTime < EarliestTimestamp ||
                status.ModificationTime > LatestTimestamp)
            {
                throw new JsonException(
                    "The WebHDFS file status has an invalid type, length, or modification time.");
            }
        }

        private static async Task<bool> TryAcceptResponseAsync(
            HttpResponseMessage response, string logicalPath)
        {
            var status = response.StatusCode;
            if (status == HttpStatusCode.OK)
            {
                return true;
            }

            WebHdfsRemoteException? remote = null;
            if ((int)status >= 400 && response.Content is not null)
            {
                try
                {
                    string json = await response.Content.ReadAsStringAsync().ConfigureAwait(false);
                    remote = JsonSerializer.Deserialize(
                        json, WebHdfsJsonSerializerContext.Default.WebHdfsErrorResponse)
                            ?.RemoteException;
                }
                catch (JsonException)
                {
                    // A gateway can return a non-WebHDFS error body. Its status is still a fault.
                }
            }

            if (IsAuthoritativeAbsence(status, logicalPath, remote))
            {
                return false;
            }

            string message = $"WebHDFS returned HTTP {(int)status} ({status}).";
            if (remote?.Message is string detail)
            {
                message += " " + FirstLine(detail);
            }

#if NET5_0_OR_GREATER
            throw new HttpRequestException(message, inner: null, status);
#else
            throw new HttpRequestException(message);
#endif
        }

        private static bool IsAuthoritativeAbsence(
            HttpStatusCode status, string logicalPath, WebHdfsRemoteException? remote)
        {
            if (status == HttpStatusCode.NotFound)
            {
                return remote?.Exception == "FileNotFoundException";
            }

            if (status is not (HttpStatusCode.Forbidden or HttpStatusCode.InternalServerError))
            {
                return false;
            }

            switch (remote?.Exception)
            {
                case "UnresolvedPathException":
                    return true;
                case "IOException" when status == HttpStatusCode.InternalServerError &&
                    remote.Message is string symlinkMessage:
                    string expected = $"Path {logicalPath} contains a symlink and " +
                        "symlink resolution is disabled (fs.client.resolve.remote.symlinks).";
                    return FirstLine(symlinkMessage) == expected;
                case "AccessControlException" when remote.Message is string accessMessage:
                    return IdentifiesFileAncestor(FirstLine(accessMessage), logicalPath);
                default:
                    return false;
            }
        }

        private static string FirstLine(string message)
        {
            int lineEnd = message.IndexOfAny(LineEndings);
            return lineEnd < 0 ? message : message.Substring(0, lineEnd);
        }

        private static bool IdentifiesFileAncestor(string message, string logicalPath)
        {
            const string Suffix = " (is not a directory)";
            if (!message.EndsWith(Suffix, StringComparison.Ordinal))
            {
                return false;
            }

            string ancestor = message.Substring(0, message.Length - Suffix.Length);
            return ancestor.Length > 0 && ancestor.Length < logicalPath.Length &&
                logicalPath.StartsWith(ancestor, StringComparison.Ordinal) &&
                (ancestor == "/" || logicalPath[ancestor.Length] == '/');
        }

        private static bool IsDowngrade(Uri original, Uri destination) =>
            original.Scheme == Uri.UriSchemeHttps && destination.Scheme == Uri.UriSchemeHttp;

        private static Uri ReadRedirect(Uri original, Uri? location)
        {
            if (location is null || !Uri.TryCreate(original, location, out var target) ||
                (target.Scheme != Uri.UriSchemeHttp && target.Scheme != Uri.UriSchemeHttps) ||
                target.UserInfo.Length != 0 || IsDowngrade(original, target))
            {
#if NET5_0_OR_GREATER
                throw new HttpRequestException(
                    "WebHDFS OPEN returned an invalid or insecure redirect.",
                    inner: null,
                    HttpStatusCode.TemporaryRedirect);
#else
                throw new HttpRequestException(
                    "WebHDFS OPEN returned an invalid or insecure HTTP 307 redirect.");
#endif
            }

            return target;
        }

        private async Task<T?> ReadMetadataAsync<T>(
            string logicalPath, string operation, Func<string, T> parse)
            where T : class
        {
            var uri = this.BuildUri(logicalPath, operation);
            using var response = await this.client.GetAsync(uri).ConfigureAwait(false);
            if (!await TryAcceptResponseAsync(response, logicalPath).ConfigureAwait(false))
            {
                return null;
            }

            string json = response.Content is null
                ? string.Empty
                : await response.Content.ReadAsStringAsync().ConfigureAwait(false);
            return parse(json);
        }

        private async Task<Stream> OpenFileAsync(string logicalPath)
        {
            var uri = this.BuildUri(logicalPath, "OPEN");
            var response = await this.client.GetAsync(uri, HttpCompletionOption.ResponseHeadersRead)
                .ConfigureAwait(false);

            try
            {
                if (this.followOpenRedirects &&
                    response.StatusCode == HttpStatusCode.TemporaryRedirect)
                {
                    var redirect = ReadRedirect(uri, response.Headers.Location);
                    response.Dispose();
                    response = await this.client.GetAsync(
                        redirect, HttpCompletionOption.ResponseHeadersRead)
                        .ConfigureAwait(false);
                }

                if (response.RequestMessage?.RequestUri is Uri finalUri &&
                    IsDowngrade(uri, finalUri))
                {
                    throw new HttpRequestException(
                        "WebHDFS OPEN was redirected from HTTPS to HTTP.");
                }

                if (!await TryAcceptResponseAsync(response, logicalPath).ConfigureAwait(false))
                {
                    throw new FileNotFoundException(
                        "The file can no longer be opened.",
                        WebHdfsPath.GetLogicalLeafName(logicalPath));
                }

                var content = response.Content ??
                    throw new IOException("The WebHDFS OPEN response has no content.");
                long? contentLength = response.Headers.TransferEncodingChunked == true
                    ? null
                    : content.Headers.ContentLength;
                var stream = await content.ReadAsStreamAsync().ConfigureAwait(false);
                return new WebHdfsResponseStream(response, stream, contentLength);
            }
            catch
            {
                response.Dispose();
                throw;
            }
        }

        private Uri BuildUri(string logicalPath, string operation)
        {
            string[] encodedSegments = Array.ConvertAll(
                logicalPath.Split('/'), Uri.EscapeDataString);
            string encodedPath = string.Join("/", encodedSegments);
            return new Uri(this.endpoint + encodedPath + "?op=" + operation);
        }
    }
}
