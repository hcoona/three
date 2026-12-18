// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.IO;
using WebHdfs.Extensions.FileProviders;
using Xunit;

namespace WebHdfs.Extensions.FileProviders.UnitTest
{
    public class UnitTestFileInfo : IClassFixture<SettingsFixture>
    {
        private readonly Settings settings;
        private readonly SettingsFixture fixture;

        public UnitTestFileInfo(SettingsFixture settingsFixture)
        {
            this.settings = settingsFixture.Settings;
            this.fixture = settingsFixture;
        }

        [Fact]
        public void TestDirectory()
        {
            using var provider = this.fixture.CreateProvider();
            Assert.True(provider.GetDirectoryContents(this.settings.DirectoryPath).Exists);

            var directoryFileInfo = provider.GetFileInfo(this.settings.DirectoryPath);
            Assert.False(directoryFileInfo.Exists);
            Assert.Equal(-1, directoryFileInfo.Length);
            Assert.False(directoryFileInfo.IsDirectory);
        }

        [Fact]
        public void TestFile()
        {
            using var provider = this.fixture.CreateProvider();
            var fileFileInfo = provider.GetFileInfo(this.settings.FilePath);
            Assert.True(fileFileInfo.Exists);
            Assert.True(fileFileInfo.Length > 0);
            Assert.True(fileFileInfo.LastModified > DateTimeOffset.Parse("2010/1/1"));
            Assert.False(fileFileInfo.IsDirectory);
        }

        [Fact]
        public void TestNull()
        {
            using var provider = this.fixture.CreateProvider();
            var notExistingFileInfo = provider.GetFileInfo(this.settings.NotExistingPath);
            Assert.False(notExistingFileInfo.Exists);
            Assert.Equal(-1L, notExistingFileInfo.Length);
            Assert.False(notExistingFileInfo.IsDirectory);
            Assert.Throws<FileNotFoundException>(notExistingFileInfo.CreateReadStream);
        }
    }
}
