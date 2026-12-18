// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Text.Json;
using Microsoft.Extensions.FileProviders;
using Xunit;

namespace WebHdfs.Extensions.FileProviders.UnitTest
{
    public class UnitTestWebHdfsProviderContract
    {
        private const string DisabledSymlinkReason =
            "contains a symlink and symlink resolution is disabled " +
            "(fs.client.resolve.remote.symlinks).";

        private static readonly Uri GatewayUri =
            new Uri("https://namenode.test/gateway/my%20cluster/");

        private static readonly TimeSpan PollingInterval = TimeSpan.FromSeconds(5);
        private static readonly string[] MetadataQueries =
        {
            "?op=GETFILESTATUS",
            "?op=LISTSTATUS",
        };

        private static readonly string[] EncodedAncestorTargets =
        {
            "/gateway/my%20cluster/webhdfs/v1/app%20space/" +
                "d%C3%A9coded%20%3F%23%25/item?op=GETFILESTATUS",
            "/gateway/my%20cluster/webhdfs/v1/app%20space/" +
                "d%C3%A9coded%20%3F%23%25/item?op=LISTSTATUS",
        };

        [Fact]
        public void GetFileInfoNormalizesAndEscapesSegmentsBelowMountedRootAndGateway()
        {
            using var transport = new WebHdfsTestTransport(_ => WebHdfsTestTransport.FileStatus());
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/staging/../app root/", PollingInterval, transport);

            var info = provider.GetFileInfo(@"\scratch\..\.\folder\notes-é %2E?#.txt");

            Assert.True(info.Exists);
            Assert.False(info.IsDirectory);
            Assert.Null(info.PhysicalPath);
            Assert.Equal("notes-é %2E?#.txt", info.Name);
            Assert.Equal(11L, info.Length);
            Assert.Equal(
                DateTimeOffset.FromUnixTimeMilliseconds(WebHdfsTestTransport.ModificationTime),
                info.LastModified);
            Assert.Equal("/app root", provider.Root);
            Assert.Equal(
                "https://namenode.test/gateway/my%20cluster/webhdfs/v1/app%20root/folder/" +
                    "notes-%C3%A9%20%252E%3F%23.txt?op=GETFILESTATUS",
                Assert.Single(transport.RequestUris).AbsoluteUri);
        }

        [Theory]
        [InlineData("../outside", "outside")]
        [InlineData("a/../../app/a", "a")]
        [InlineData(@"a\..\..\app\a", "a")]
        public void AboveRootAttemptsFailLocallyEvenAfterReentry(string path, string leaf)
        {
            using var transport = new WebHdfsTestTransport(_ => WebHdfsTestTransport.FileStatus());
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            AssertMissingFile(provider.GetFileInfo(path), leaf);
            AssertMissingDirectory(provider.GetDirectoryContents(path));
            Assert.Same(NullChangeToken.Singleton, provider.Watch(path));
            Assert.Empty(transport.RequestUris);
        }

        [Theory]
        [InlineData("", "/app")]
        [InlineData("/", "/app")]
        [InlineData("a/..", "/app")]
        [InlineData("a/", "/app/a")]
        public void RootAndTrailingSlashAreDirectoryOnlyPaths(string path, string target)
        {
            using var transport = new WebHdfsTestTransport(_ => WebHdfsTestTransport.ListStatus());
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            AssertMissingFile(provider.GetFileInfo(path), string.Empty);
            Assert.Empty(transport.RequestUris);

            var contents = provider.GetDirectoryContents(path);
            Assert.True(contents.Exists);
            Assert.Empty(contents);
            Assert.Equal(
                "/gateway/my%20cluster/webhdfs/v1" + target + "?op=LISTSTATUS",
                Assert.Single(transport.RequestUris).PathAndQuery);
        }

        [Theory]
        [InlineData("DIRECTORY")]
        [InlineData("SYMLINK")]
        public void GetFileInfoTreatsNonFilesAsMissing(string type)
        {
            using var transport = new WebHdfsTestTransport(
                _ => WebHdfsTestTransport.FileStatus(type, length: 0));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            AssertMissingFile(provider.GetFileInfo("a/../target"), "target");
            Assert.Equal(
                "/gateway/my%20cluster/webhdfs/v1/app/target?op=GETFILESTATUS",
                Assert.Single(transport.RequestUris).PathAndQuery);
        }

        [Fact]
        public void DirectoryContentsMaterializesFileAndDirectoryChildrenAndExcludesSymlinks()
        {
            using var transport = new WebHdfsTestTransport(
                _ => WebHdfsTestTransport.ListStatus(
                    WebHdfsTestTransport.StatusEntry("notes.txt", length: 23),
                    WebHdfsTestTransport.StatusEntry("sub", "DIRECTORY", 0),
                    WebHdfsTestTransport.StatusEntry("link", "SYMLINK", 0)));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            var contents = provider.GetDirectoryContents("/entries");
            Assert.True(contents.Exists);
            Assert.Single(transport.RequestUris);

            var entries = contents.ToDictionary(info => info.Name, StringComparer.Ordinal);
            Assert.Equal(2, entries.Count);
            var file = entries["notes.txt"];
            Assert.True(file.Exists);
            Assert.False(file.IsDirectory);
            Assert.Equal(23L, file.Length);
            var directory = entries["sub"];
            Assert.True(directory.Exists);
            Assert.True(directory.IsDirectory);
            Assert.Equal(-1L, directory.Length);
            Assert.Equal(
                DateTimeOffset.FromUnixTimeMilliseconds(WebHdfsTestTransport.ModificationTime),
                directory.LastModified);
            Assert.Throws<InvalidOperationException>(directory.CreateReadStream);

            Assert.Equal(
                entries.Keys.Order(StringComparer.Ordinal),
                contents.Select(info => info.Name).Order(StringComparer.Ordinal));
            Assert.Equal(
                "/gateway/my%20cluster/webhdfs/v1/app/entries?op=LISTSTATUS",
                Assert.Single(transport.RequestUris).PathAndQuery);
        }

        [Theory]
        [InlineData(false)]
        [InlineData(true)]
        public void EmptySuffixRejectsBothAFileAndATornListing(bool containsDirectoryChild)
        {
            var targetFile = WebHdfsTestTransport.StatusEntry(string.Empty);
            using var transport = new WebHdfsTestTransport(_ => containsDirectoryChild
                ? WebHdfsTestTransport.ListStatus(
                    WebHdfsTestTransport.StatusEntry("former-child"), targetFile)
                : WebHdfsTestTransport.ListStatus(targetFile));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            AssertMissingDirectory(provider.GetDirectoryContents("replaced"));
            Assert.Equal("?op=LISTSTATUS", Assert.Single(transport.RequestUris).Query);
        }

        [Theory]
        [InlineData("null")]
        [InlineData("negative-length")]
        [InlineData("invalid-name")]
        public void EmptySuffixDoesNotHideAMalformedSibling(string malformedCase)
        {
            string malformedEntry = malformedCase switch
            {
                "null" => "null",
                "negative-length" => WebHdfsTestTransport.StatusEntry("file", length: -1),
                "invalid-name" => WebHdfsTestTransport.StatusEntry("descendant/file"),
                _ => throw new ArgumentException(
                    "Unknown malformed listing case.", nameof(malformedCase)),
            };
            using var transport = new WebHdfsTestTransport(_ => WebHdfsTestTransport.ListStatus(
                WebHdfsTestTransport.StatusEntry(string.Empty), malformedEntry));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            Assert.ThrowsAny<JsonException>(() => provider.GetDirectoryContents("replaced"));
            Assert.Equal("?op=LISTSTATUS", Assert.Single(transport.RequestUris).Query);
        }

        [Theory]
        [InlineData(HttpStatusCode.NotFound, "FileNotFoundException", "File does not exist")]
        [InlineData(HttpStatusCode.Forbidden, "UnresolvedPathException", "Unresolved symlink")]
        [InlineData(
            HttpStatusCode.InternalServerError, "UnresolvedPathException", "Unresolved symlink")]
        [InlineData(
            HttpStatusCode.InternalServerError,
            "IOException",
            "Path /app/decoded name/item " + DisabledSymlinkReason)]
        public void NameNodeAndHttpFsMapOnlyKnownWireAbsences(
            HttpStatusCode status, string exception, string message)
        {
            using var transport = new WebHdfsTestTransport(
                _ => WebHdfsTestTransport.Error(status, exception, message));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            AssertMissingFile(provider.GetFileInfo("/decoded name/item"), "item");
            AssertMissingDirectory(provider.GetDirectoryContents("/decoded name/item"));
            Assert.Equal(MetadataQueries, transport.RequestUris.Select(uri => uri.Query));
        }

        [Theory]
        [InlineData(HttpStatusCode.Forbidden, false)]
        [InlineData(HttpStatusCode.Forbidden, true)]
        [InlineData(HttpStatusCode.InternalServerError, true)]
        public void FileAncestorClassificationUsesTheFirstDecodedPathLine(
            HttpStatusCode status, bool hasCarriageReturn)
        {
            string separator = hasCarriageReturn ? "\r\n" : "\n";
            using var transport = new WebHdfsTestTransport(_ => WebHdfsTestTransport.Error(
                status,
                "AccessControlException",
                "/app space/décoded ?#% (is not a directory)" + separator + "Remote stack trace"));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app space", PollingInterval, transport);

            AssertMissingFile(provider.GetFileInfo("décoded ?#%/item"), "item");
            AssertMissingDirectory(provider.GetDirectoryContents("décoded ?#%/item"));
            Assert.Equal(
                EncodedAncestorTargets,
                transport.RequestUris.Select(uri => uri.PathAndQuery));
        }

        [Theory]
        [InlineData(HttpStatusCode.Forbidden, "AccessControlException", "Permission denied")]
        [InlineData(
            HttpStatusCode.InternalServerError, "AccessControlException", "Permission denied")]
        [InlineData(
            HttpStatusCode.Forbidden,
            "AccessControlException",
            "/app/parent/item (is not a directory)")]
        [InlineData(
            HttpStatusCode.InternalServerError,
            "IOException",
            "Path /app/another " + DisabledSymlinkReason)]
        [InlineData(HttpStatusCode.Unauthorized, "SecurityException", "Authentication required")]
        [InlineData(HttpStatusCode.Forbidden, "StandbyException", "NameNode in standby")]
        [InlineData(HttpStatusCode.InternalServerError, "RuntimeException", "Backend failure")]
        [InlineData(
            HttpStatusCode.InternalServerError, "FileNotFoundException", "Wrong wire status")]
        public void UncertainWireResponsesPropagateAsFaults(
            HttpStatusCode status, string exception, string message)
        {
            using var transport = new WebHdfsTestTransport(
                _ => WebHdfsTestTransport.Error(status, exception, message));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            var fileFault = Assert.Throws<HttpRequestException>(
                () => provider.GetFileInfo("parent/item"));
            Assert.Equal(status, fileFault.StatusCode);
            var directoryFault = Assert.Throws<HttpRequestException>(
                () => provider.GetDirectoryContents("parent/item"));
            Assert.Equal(status, directoryFault.StatusCode);
            Assert.Equal(2, transport.RequestUris.Length);
        }

        [Fact]
        public void Gateway404WithoutWebHdfsExceptionRemainsAProtocolFault()
        {
            using var transport = new WebHdfsTestTransport(
                _ => WebHdfsTestTransport.Json(
                    "<html>gateway route unavailable</html>", HttpStatusCode.NotFound));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            var exception = Assert.Throws<HttpRequestException>(() => provider.GetFileInfo("item"));
            Assert.Equal(HttpStatusCode.NotFound, exception.StatusCode);
            Assert.Single(transport.RequestUris);
        }

        [Fact]
        public void MalformedSuccessIsAnExplicitFaultForStatAndList()
        {
            using var transport = new WebHdfsTestTransport(uri => uri.Query == "?op=GETFILESTATUS"
                ? WebHdfsTestTransport.Json("{\"FileStatus\":null}")
                : WebHdfsTestTransport.Json("{\"FileStatuses\":{\"FileStatus\":["));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            Assert.ThrowsAny<JsonException>(() => provider.GetFileInfo("item"));
            Assert.ThrowsAny<JsonException>(() => provider.GetDirectoryContents("item"));
            Assert.Equal(2, transport.RequestUris.Length);
        }

        [Theory]
        [InlineData("1")]
        [InlineData("\"1\"")]
        [InlineData("\"file\"")]
        public void SuccessfulMetadataRequiresCanonicalWireTypeNames(string typeJson)
        {
            string status = "{\"pathSuffix\":\"file\",\"length\":7," +
                "\"modificationTime\":1700000000000,\"type\":" + typeJson + "}";
            using var transport = new WebHdfsTestTransport(uri => uri.Query == "?op=GETFILESTATUS"
                ? WebHdfsTestTransport.Json("{\"FileStatus\":" + status + "}")
                : WebHdfsTestTransport.ListStatus(status));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            Assert.ThrowsAny<JsonException>(() => provider.GetFileInfo("item"));
            Assert.ThrowsAny<JsonException>(() => provider.GetDirectoryContents("item"));
            Assert.Equal(MetadataQueries, transport.RequestUris.Select(uri => uri.Query));
        }

        [Theory]
        [InlineData("../sibling")]
        [InlineData("descendant/file")]
        [InlineData(".")]
        [InlineData("..")]
        public void ListingCannotProjectAChildThatIsNotASinglePathSegment(string suffix)
        {
            using var transport = new WebHdfsTestTransport(_ => WebHdfsTestTransport.ListStatus(
                WebHdfsTestTransport.StatusEntry(suffix)));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            Assert.ThrowsAny<JsonException>(() => provider.GetDirectoryContents("entries"));
            Assert.Equal("?op=LISTSTATUS", Assert.Single(transport.RequestUris).Query);
        }

        [Fact]
        public void WireChildBackslashRemainsInNameAndEscapesAsASingleOpenSegment()
        {
            using var transport = new WebHdfsTestTransport(uri => uri.Query == "?op=LISTSTATUS"
                ? WebHdfsTestTransport.ListStatus(
                    WebHdfsTestTransport.StatusEntry(@"literal\slash.txt", length: 5))
                : new HttpResponseMessage(HttpStatusCode.OK)
                {
                    Content = new StringContent("value"),
                });
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);

            var file = Assert.Single(provider.GetDirectoryContents("entries"));
            Assert.Equal(@"literal\slash.txt", file.Name);
            Assert.Equal(5L, file.Length);
            using var stream = file.CreateReadStream();
            using var reader = new StreamReader(stream);
            Assert.Equal("value", reader.ReadToEnd());
            Assert.Collection(
                transport.RequestUris,
                uri => Assert.Equal(
                    "/gateway/my%20cluster/webhdfs/v1/app/entries?op=LISTSTATUS",
                    uri.PathAndQuery),
                uri => Assert.Equal(
                    "/gateway/my%20cluster/webhdfs/v1/app/entries/literal%5Cslash.txt?op=OPEN",
                    uri.PathAndQuery));
        }

        [Fact]
        public void DisposedProviderRejectsNewOperationsAndKeepsMetadataValuesReadable()
        {
            using var transport = new WebHdfsTestTransport(uri => uri.Query == "?op=GETFILESTATUS"
                ? WebHdfsTestTransport.FileStatus(length: 7)
                : WebHdfsTestTransport.ListStatus(
                    WebHdfsTestTransport.StatusEntry("folder", "DIRECTORY", 0)));
            using var provider = new WebHdfsFileProvider(
                GatewayUri, "/app", PollingInterval, transport);
            var missing = provider.GetFileInfo("item/");
            var file = provider.GetFileInfo("item");
            var contents = provider.GetDirectoryContents("/");
            provider.Dispose();

            Assert.Throws<ObjectDisposedException>(() => provider.GetFileInfo("../outside"));
            Assert.Throws<ObjectDisposedException>(
                () => provider.GetDirectoryContents("../outside"));
            Assert.Same(NullChangeToken.Singleton, provider.Watch("item"));
            Assert.Equal("item", file.Name);
            Assert.Equal(7L, file.Length);
            Assert.Throws<ObjectDisposedException>(file.CreateReadStream);
            AssertMissingFile(missing, string.Empty);
            Assert.True(contents.Exists);
            var directory = Assert.Single(contents);
            Assert.Equal("folder", directory.Name);
            Assert.True(directory.IsDirectory);
            Assert.Throws<InvalidOperationException>(directory.CreateReadStream);
            Assert.Equal(2, transport.RequestUris.Length);
        }

        private static void AssertMissingFile(IFileInfo file, string name)
        {
            Assert.IsType<NotFoundFileInfo>(file);
            Assert.False(file.Exists);
            Assert.False(file.IsDirectory);
            Assert.Equal(-1L, file.Length);
            Assert.Equal(name, file.Name);
            Assert.Throws<FileNotFoundException>(file.CreateReadStream);
        }

        private static void AssertMissingDirectory(IDirectoryContents directory)
        {
            Assert.Same(NotFoundDirectoryContents.Singleton, directory);
            Assert.False(directory.Exists);
            Assert.Empty(directory);
        }
    }
}
