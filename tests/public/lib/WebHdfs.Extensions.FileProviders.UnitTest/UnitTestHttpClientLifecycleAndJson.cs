// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using WebHdfs.Extensions.FileProviders.Models;
using Xunit;

namespace WebHdfs.Extensions.FileProviders.UnitTest
{
    public class UnitTestHttpClientLifecycleAndJson
    {
        private const string FileStatusJson = """
            {
              "FileStatus": {
                "length": 11,
                "modificationTime": 1700000000000,
                "pathSuffix": "",
                "type": "FILE"
              }
            }
            """;

        private const string DirectoryStatusJson = """
            {
              "FileStatus": {
                "length": 0,
                "modificationTime": 1700000000000,
                "pathSuffix": "",
                "type": "DIRECTORY"
              }
            }
            """;

        private const string DirectoryListJson = """
            {
              "FileStatuses": {
                "FileStatus": [
                  {
                    "length": 5,
                    "modificationTime": 1700000000001,
                    "pathSuffix": "a.txt",
                    "type": "FILE"
                  },
                  {
                    "length": 0,
                    "modificationTime": 1700000000002,
                    "pathSuffix": "sub",
                    "type": "DIRECTORY"
                  }
                ]
              }
            }
            """;

        private const string NotFoundErrorJson = """
            {
              "RemoteException": {
                "exception": "FileNotFoundException",
                "javaClassName": "java.io.FileNotFoundException",
                "message": "File does not exist: /missing.txt"
              }
            }
            """;

        private static readonly Uri NameNodeUri = new Uri("http://namenode.test:9870");

        [Fact]
        public void ProviderReusesSuppliedHttpMessageHandlerAcrossOperations()
        {
            using var handler = new StubWebHdfsHandler();
            using var provider = new WebHdfsFileProvider(
                NameNodeUri,
                handler,
                disposeHandler: false);

            var fileInfo = (WebHdfsFileInfo)provider.GetFileInfo("/data/hello.txt");
            Assert.True(fileInfo.Exists);
            Assert.False(fileInfo.IsDirectory);
            Assert.Equal(11, fileInfo.Length);

            using (var stream = fileInfo.CreateReadStream())
            using (var reader = new StreamReader(stream))
            {
                Assert.Equal("hello world", reader.ReadToEnd());
            }

            // Disposing WebHdfsFileInfo must not dispose the provider's shared HttpClient/handler.
            fileInfo.Dispose();
            Assert.False(handler.IsDisposed);

            using var contents = (WebHdfsDirectoryContents)provider.GetDirectoryContents("/data");
            Assert.True(contents.Exists);
            var entries = contents.ToList();
            Assert.Equal(2, entries.Count);

            var childFile = (WebHdfsFileInfo)entries.Single(e => e.Name == "a.txt");
            Assert.False(childFile.IsDirectory);
            using (var childStream = childFile.CreateReadStream())
            using (var childReader = new StreamReader(childStream))
            {
                Assert.Equal("hello world", childReader.ReadToEnd());
            }

            childFile.Dispose();
            Assert.False(handler.IsDisposed);

            // Watch should also reuse the shared HttpClient.
            var token = provider.Watch("/data/hello.txt");
            Assert.False(token.HasChanged);

            Assert.Contains(
                handler.RequestUris,
                u => u.AbsoluteUri.Contains("OP=GETFILESTATUS", StringComparison.Ordinal));
            Assert.Contains(
                handler.RequestUris,
                u => u.AbsoluteUri.Contains("OP=LISTSTATUS", StringComparison.Ordinal));
            Assert.Contains(
                handler.RequestUris,
                u => u.AbsoluteUri.Contains("OP=OPEN", StringComparison.Ordinal));
            Assert.True(handler.RequestUris.Count >= 6);
        }

        [Fact]
        public async Task ProviderDisposeRespectsDisposeClientFalse()
        {
            using var handler = new StubWebHdfsHandler();
            using var client = new HttpClient(handler, disposeHandler: false);

            var provider = new WebHdfsFileProvider(NameNodeUri, client, disposeClient: false);
            var fileInfo = (WebHdfsFileInfo)provider.GetFileInfo("/data/hello.txt");
            Assert.True(fileInfo.Exists);
            fileInfo.Dispose();
            provider.Dispose();

            // Caller-owned HttpClient must remain usable after provider.Dispose().
            using var response = await client.GetAsync(
                new Uri(NameNodeUri, "/webhdfs/v1/data/hello.txt?OP=GETFILESTATUS"));
            Assert.Equal(HttpStatusCode.OK, response.StatusCode);
            Assert.False(handler.IsDisposed);
        }

        [Fact]
        public async Task ProviderDisposeRespectsDisposeClientTrue()
        {
            using var handler = new StubWebHdfsHandler();
            var client = new HttpClient(handler, disposeHandler: true);

            var provider = new WebHdfsFileProvider(NameNodeUri, client, disposeClient: true);
            provider.Dispose();

            Assert.True(handler.IsDisposed);
            await Assert.ThrowsAsync<ObjectDisposedException>(() =>
                client.GetAsync(
                    new Uri(NameNodeUri, "/webhdfs/v1/data/hello.txt?OP=GETFILESTATUS")));
        }

        [Fact]
        public void ProviderDisposeRespectsDisposeHandlerTrueAndFalse()
        {
            var ownedHandler = new StubWebHdfsHandler();
            var owningProvider = new WebHdfsFileProvider(
                NameNodeUri,
                ownedHandler,
                disposeHandler: true);
            owningProvider.Dispose();
            Assert.True(ownedHandler.IsDisposed);

            using var externalHandler = new StubWebHdfsHandler();
            var nonOwningProvider = new WebHdfsFileProvider(
                NameNodeUri,
                externalHandler,
                disposeHandler: false);
            nonOwningProvider.Dispose();
            Assert.False(externalHandler.IsDisposed);
        }

        [Fact]
        public void ProviderConstructorsValidateNullHttpClientAndHandler()
        {
            Assert.Throws<ArgumentNullException>(() =>
                new WebHdfsFileProvider(NameNodeUri, (HttpClient)null!, disposeClient: false));
            Assert.Throws<ArgumentNullException>(() =>
                new WebHdfsFileProvider(NameNodeUri, TimeSpan.FromSeconds(1), (HttpClient)null!));
            Assert.Throws<ArgumentNullException>(() =>
                new WebHdfsFileProvider(
                    NameNodeUri,
                    (HttpMessageHandler)null!,
                    disposeHandler: true));
            Assert.Throws<ArgumentNullException>(() =>
                new WebHdfsFileProvider(
                    NameNodeUri,
                    TimeSpan.FromSeconds(1),
                    (HttpMessageHandler)null!));
        }

        [Fact]
        public void ProviderDefaultSecondArgumentResolvesUnambiguouslyToTimeSpan()
        {
            using var provider = new WebHdfsFileProvider(NameNodeUri, default);
            Assert.Equal(TimeSpan.Zero, provider.DefaultPollingInterval);
        }

        [Fact]
        public void StandaloneDirectoryContentsGivesChildrenIndependentHttpClients()
        {
            using var handler = new StubWebHdfsHandler();
            var standaloneClient = new HttpClient(handler, disposeHandler: true);
            var directoryInfo = new WebHdfsFileInfo(
                NameNodeUri,
                "/data",
                standaloneClient,
                ownsHttpClient: true);

            var contents = new WebHdfsDirectoryContents(directoryInfo);
            var entries = contents.Cast<WebHdfsFileInfo>().ToList();
            Assert.Equal(2, entries.Count);

            // Disposing the standalone listing disposes the parent's HttpClient.
            contents.Dispose();
            Assert.True(handler.IsDisposed);

            // Standalone children must own independent HttpClients so they are not invalidated.
            foreach (var child in entries)
            {
                Assert.True(child.OwnsHttpClient);
                Assert.NotSame(standaloneClient, child.HttpClient);
                child.Dispose();
            }
        }

        [Fact]
        public void ProviderBackedDirectoryContentsSharesHttpClientAfterListingDispose()
        {
            using var handler = new StubWebHdfsHandler();
            using var provider = new WebHdfsFileProvider(
                NameNodeUri,
                handler,
                disposeHandler: false);

            var contents = (WebHdfsDirectoryContents)provider.GetDirectoryContents("/data");
            var entries = contents.Cast<WebHdfsFileInfo>().ToList();
            contents.Dispose();

            Assert.False(handler.IsDisposed);

            var childFile = entries.Single(e => e.Name == "a.txt");
            Assert.False(childFile.OwnsHttpClient);
            using (var stream = childFile.CreateReadStream())
            using (var reader = new StreamReader(stream))
            {
                Assert.Equal("hello world", reader.ReadToEnd());
            }

            childFile.Dispose();
            Assert.False(handler.IsDisposed);
        }

        [Fact]
        public void SourceGeneratedJsonContextDeserializesModels()
        {
            var status = WebHdfsFileStatus.ParseJson(FileStatusJson);
            Assert.NotNull(status);
            Assert.Equal(11, status!.Length);
            Assert.Equal(1700000000000, status.ModificationTime);
            Assert.Equal(WebHdfsFileType.FILE, status.Type);

            using (var doc = JsonDocument.Parse(DirectoryListJson))
            {
                var arrayRaw = doc.RootElement
                    .GetProperty("FileStatuses")
                    .GetProperty("FileStatus")
                    .GetRawText();

                var statuses = JsonSerializer.Deserialize(
                    arrayRaw,
                    WebHdfsJsonSerializerContext.Default.WebHdfsFileStatusArray);

                Assert.NotNull(statuses);
                Assert.Equal(2, statuses!.Length);
                Assert.Equal("a.txt", statuses[0].PathSuffix);
                Assert.Equal(WebHdfsFileType.FILE, statuses[0].Type);
                Assert.Equal("sub", statuses[1].PathSuffix);
                Assert.Equal(WebHdfsFileType.DIRECTORY, statuses[1].Type);
            }

            var error = JsonSerializer.Deserialize(
                NotFoundErrorJson,
                WebHdfsJsonSerializerContext.Default.WebHdfsErrorResponse);

            Assert.NotNull(error);
            Assert.NotNull(error!.RemoteException);
            Assert.Equal("File does not exist: /missing.txt", error.RemoteException!.Message);
        }

        private sealed class StubWebHdfsHandler : HttpMessageHandler
        {
            public List<Uri> RequestUris { get; } = new List<Uri>();

            public bool IsDisposed { get; private set; }

            protected override Task<HttpResponseMessage> SendAsync(
                HttpRequestMessage request,
                CancellationToken cancellationToken)
            {
                if (request.RequestUri != null)
                {
                    this.RequestUris.Add(request.RequestUri);
                }

                var query = request.RequestUri?.Query ?? string.Empty;
                var path = request.RequestUri?.AbsolutePath ?? string.Empty;

                if (query.Contains("OP=LISTSTATUS", StringComparison.Ordinal))
                {
                    return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
                    {
                        Content = new StringContent(
                            DirectoryListJson,
                            Encoding.UTF8,
                            "application/json"),
                    });
                }

                if (query.Contains("OP=OPEN", StringComparison.Ordinal))
                {
                    return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
                    {
                        Content = new StringContent(
                            "hello world",
                            Encoding.UTF8,
                            "application/octet-stream"),
                    });
                }

                if (path.EndsWith("/data", StringComparison.Ordinal))
                {
                    return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
                    {
                        Content = new StringContent(
                            DirectoryStatusJson,
                            Encoding.UTF8,
                            "application/json"),
                    });
                }

                return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
                {
                    Content = new StringContent(
                        FileStatusJson,
                        Encoding.UTF8,
                        "application/json"),
                });
            }

            protected override void Dispose(bool disposing)
            {
                this.IsDisposed = true;
                base.Dispose(disposing);
            }
        }
    }
}
