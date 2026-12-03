// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Threading.Tasks;
using Xunit;

namespace WebHdfs.Extensions.FileProviders.UnitTest
{
    public class UnitTestWebHdfsOpen
    {
        private const string NameNodeOpenTarget = "https://namenode.test/webhdfs/v1/file?op=OPEN";

        private static readonly Uri NameNodeUri = new Uri("https://namenode.test");
        private static readonly string[] OpenOperationTargets =
        {
            "/webhdfs/v1/file?op=GETFILESTATUS",
            "/webhdfs/v1/file?op=OPEN",
        };

        [Fact]
        public async Task FramedOpenStreamsToContentLengthAndOwnsTheResponse()
        {
            using var body = new MemoryStream(new byte[] { 1, 2, 3, 4, 5 });
            using var response = new TrackedResponse(HttpStatusCode.OK)
            {
                Content = new StreamContent(body),
            };
            response.Content.Headers.ContentLength = 3;
            using var transport = ForOpen(() => response);
            using var provider = new WebHdfsFileProvider(
                NameNodeUri, transport, disposeHandler: false);
            var info = provider.GetFileInfo("file");

            using var stream = info.CreateReadStream();
            Assert.Equal(1L, info.Length);
            Assert.Equal(0L, body.Position);
            Assert.Equal(0, response.DisposeCount);
            Assert.Equal(0, stream.Read(Span<byte>.Empty));

            using var received = new MemoryStream();
            await stream.CopyToAsync(received);
            Assert.Equal(new byte[] { 1, 2, 3 }, received.ToArray());
            Assert.Equal(3L, body.Position);
            Assert.Equal(-1, stream.ReadByte());

            provider.Dispose();
            Assert.Equal(0, response.DisposeCount);
            stream.Dispose();
            stream.Dispose();
            Assert.Equal(1, response.DisposeCount);
            Assert.False(body.CanRead);
            Assert.Equal(
                OpenOperationTargets,
                transport.RequestUris.Select(uri => uri.PathAndQuery));
        }

        [Fact]
        public async Task FramedOpenRaisesIoErrorAfterReturningAvailablePrefix()
        {
            using var body = new MemoryStream(new byte[] { 7, 8 });
            using var response = new TrackedResponse(HttpStatusCode.OK)
            {
                Content = new StreamContent(body),
            };
            response.Content.Headers.ContentLength = 4;
            using var transport = ForOpen(() => response);
            using var provider = new WebHdfsFileProvider(
                NameNodeUri, transport, disposeHandler: false);
            using var stream = provider.GetFileInfo("file").CreateReadStream();
            var buffer = new byte[4];

            Assert.Equal(2, stream.Read(buffer, 0, buffer.Length));
            Assert.Equal(new byte[] { 7, 8 }, buffer[..2]);
            await Assert.ThrowsAnyAsync<IOException>(
                () => stream.ReadAsync(buffer.AsMemory()).AsTask());
        }

        [Fact]
        public async Task UnframedOpenCanReturnMoreBytesThanItsMetadataSnapshot()
        {
            using var body = new UnframedStream(new byte[] { 4, 5, 6 });
            using var response = new TrackedResponse(HttpStatusCode.OK)
            {
                Content = new StreamContent(body),
            };
            response.Headers.TransferEncodingChunked = true;
            using var transport = ForOpen(() => response);
            using var provider = new WebHdfsFileProvider(
                NameNodeUri, transport, disposeHandler: false);
            var info = provider.GetFileInfo("file");

            using var stream = info.CreateReadStream();
            Assert.Null(response.Content.Headers.ContentLength);
            Assert.Equal(0L, body.Position);
            using var received = new MemoryStream();
            await stream.CopyToAsync(received);
            Assert.Equal(new byte[] { 4, 5, 6 }, received.ToArray());
            Assert.Equal(1L, info.Length);
        }

        [Fact]
        public void OpenFailsIfTheSnapshotFileHasDisappeared()
        {
            using var transport = ForOpen(() => WebHdfsTestTransport.Error(
                HttpStatusCode.NotFound, "FileNotFoundException", "File does not exist"));
            using var provider = new WebHdfsFileProvider(
                NameNodeUri, transport, disposeHandler: false);
            var info = provider.GetFileInfo("file");

            Assert.True(info.Exists);
            Assert.Throws<FileNotFoundException>(info.CreateReadStream);
            Assert.Equal(2, transport.RequestUris.Length);
        }

        [Fact]
        public void OpenRejectsAnUnfollowedDowngradeRedirectAndDisposesItsResponse()
        {
            using var response = new TrackedResponse(HttpStatusCode.TemporaryRedirect);
            response.Headers.Location = new Uri("http://datanode.test/webhdfs/v1/file?op=OPEN");
            using var transport = ForOpen(() => response);
            using var provider = new WebHdfsFileProvider(
                NameNodeUri, transport, disposeHandler: false);
            var info = provider.GetFileInfo("file");

            var exception = Assert.Throws<HttpRequestException>(info.CreateReadStream);
            Assert.Equal(HttpStatusCode.TemporaryRedirect, exception.StatusCode);
            Assert.Equal(1, response.DisposeCount);
            Assert.All(transport.RequestUris, uri => Assert.Equal("namenode.test", uri.Host));
            Assert.Equal(2, transport.RequestUris.Length);
        }

        [Fact]
        public void OpenFollowsHttpsRedirectWithItsExactLocationAndDisposesTheFirstResponse()
        {
            const string Location =
                "https://datanode.test/proxy/webhdfs/v1/file%20snapshot" +
                "?op=OPEN&delegation=A%2FB%2BC%3D&opaque=%26%23";
            using var redirect = new TrackedResponse(HttpStatusCode.TemporaryRedirect);
            redirect.Headers.Location = new Uri(Location);
            using var body = new MemoryStream("data"u8.ToArray());
            using var data = new TrackedResponse(HttpStatusCode.OK)
            {
                Content = new StreamContent(body),
            };
            using var transport = new WebHdfsTestTransport(uri =>
            {
                if (uri.Host == "namenode.test")
                {
                    return redirect;
                }

                Assert.Equal(1, redirect.DisposeCount);
                return data;
            });
            using var client = new HttpClient(transport, disposeHandler: false);
            var protocol = new WebHdfsProtocol(NameNodeUri, client, followOpenRedirects: true);

            using var stream = protocol.OpenFile("/file");
            Assert.Equal(0L, body.Position);
            using var reader = new StreamReader(stream);
            Assert.Equal("data", reader.ReadToEnd());
            Assert.Collection(
                transport.RequestUris,
                uri => Assert.Equal(NameNodeOpenTarget, uri.AbsoluteUri),
                uri => Assert.Equal(Location, uri.AbsoluteUri));
        }

        [Fact]
        public void OpenRefusesHttpsDowngradeBeforeContactingTheDataNode()
        {
            using var redirect = new TrackedResponse(HttpStatusCode.TemporaryRedirect);
            redirect.Headers.Location = new Uri("http://datanode.test/webhdfs/v1/file?op=OPEN");
            using var transport = new WebHdfsTestTransport(_ => redirect);
            using var client = new HttpClient(transport, disposeHandler: false);
            var protocol = new WebHdfsProtocol(NameNodeUri, client, followOpenRedirects: true);

            var exception = Assert.Throws<HttpRequestException>(() => protocol.OpenFile("/file"));
            Assert.Equal(HttpStatusCode.TemporaryRedirect, exception.StatusCode);
            Assert.Equal(1, redirect.DisposeCount);
            Assert.Equal(
                NameNodeOpenTarget,
                Assert.Single(transport.RequestUris).AbsoluteUri);
        }

        [Theory]
        [InlineData(HttpStatusCode.NoContent)]
        [InlineData(HttpStatusCode.PartialContent)]
        public void OpenRejectsSuccessStatusesOtherThanOk(HttpStatusCode status)
        {
            using var response = new TrackedResponse(status);
            using var transport = ForOpen(() => response);
            using var provider = new WebHdfsFileProvider(
                NameNodeUri, transport, disposeHandler: false);
            var info = provider.GetFileInfo("file");

            Assert.Equal(
                status,
                Assert.Throws<HttpRequestException>(info.CreateReadStream).StatusCode);
            Assert.Equal(1, response.DisposeCount);
        }

        private static WebHdfsTestTransport ForOpen(Func<HttpResponseMessage> respond)
        {
            return new WebHdfsTestTransport(uri => uri.Query switch
            {
                "?op=GETFILESTATUS" => WebHdfsTestTransport.FileStatus(length: 1),
                "?op=OPEN" => respond(),
                _ => throw new InvalidOperationException("Unexpected WebHDFS operation."),
            });
        }

        private sealed class TrackedResponse : HttpResponseMessage
        {
            public TrackedResponse(HttpStatusCode statusCode)
                : base(statusCode)
            {
            }

            public int DisposeCount { get; private set; }

            protected override void Dispose(bool disposing)
            {
                if (disposing)
                {
                    this.DisposeCount++;
                }

                base.Dispose(disposing);
            }
        }

        private sealed class UnframedStream : MemoryStream
        {
            public UnframedStream(byte[] bytes)
                : base(bytes)
            {
            }

            public override bool CanSeek => false;
        }
    }
}
