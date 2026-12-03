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
        private readonly Uri nameNodeUri;

        public UnitTestFileInfo(SettingsFixture settingsFixture)
        {
            this.settings = settingsFixture.Settings;
            this.nameNodeUri = this.settings.IsConfigured
                ? new Uri(this.settings.NameNodeUri)
                : new Uri("http://localhost");
        }

        [Fact]
        public void TestDirectory()
        {
            if (!this.settings.IsConfigured)
            {
                return;
            }

            using var provider = new WebHdfsFileProvider(this.nameNodeUri);
            Assert.True(provider.GetDirectoryContents(this.settings.DirectoryPath).Exists);

            var directoryFileInfo = provider.GetFileInfo(this.settings.DirectoryPath);
            Assert.False(directoryFileInfo.Exists);
            Assert.Equal(-1, directoryFileInfo.Length);
            Assert.False(directoryFileInfo.IsDirectory);
        }

        [Fact]
        public void TestFile()
        {
            if (!this.settings.IsConfigured)
            {
                return;
            }

            using var provider = new WebHdfsFileProvider(this.nameNodeUri);
            var fileFileInfo = provider.GetFileInfo(this.settings.FilePath);
            Assert.True(fileFileInfo.Exists);
            Assert.True(fileFileInfo.Length > 0);
            Assert.True(fileFileInfo.LastModified > DateTimeOffset.Parse("2010/1/1"));
            Assert.False(fileFileInfo.IsDirectory);
        }

        [Fact]
        public void TestNull()
        {
            if (!this.settings.IsConfigured)
            {
                return;
            }

            using var provider = new WebHdfsFileProvider(this.nameNodeUri);
            var notExistingFileInfo = provider.GetFileInfo(this.settings.NotExistingPath);
            Assert.False(notExistingFileInfo.Exists);
            Assert.Equal(-1L, notExistingFileInfo.Length);
            Assert.False(notExistingFileInfo.IsDirectory);
            Assert.Throws<FileNotFoundException>(notExistingFileInfo.CreateReadStream);
        }
    }
}
