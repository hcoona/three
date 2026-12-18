// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
#if WEBHDFS_LIVE
using System.Linq;
using Microsoft.Extensions.Configuration;
#else
using System.Net;
#endif

namespace WebHdfs.Extensions.FileProviders.UnitTest
{
    public class SettingsFixture
    {
        public SettingsFixture()
        {
#if WEBHDFS_LIVE
            var builder = new ConfigurationBuilder()
                .AddEnvironmentVariables()
                .AddIniFile("config.ini", true)
                .AddCommandLine(Environment.GetCommandLineArgs().Skip(1).ToArray());

            var root = builder.Build();

            var settings = new Settings();
            root.Bind(settings);

            if (!settings.IsConfigured)
            {
                throw new InvalidOperationException("Incomplete live WebHDFS settings.");
            }

            this.Settings = settings;
#else
            this.Settings = new Settings
            {
                NameNodeUri = "https://namenode.test/",
                DirectoryPath = "/docs",
                FilePath = "/docs/item",
                NotExistingPath = "/absent",
            };
#endif
        }

        internal Settings Settings { get; }

        internal WebHdfsFileProvider CreateProvider()
        {
            var endpoint = new Uri(this.Settings.NameNodeUri);
#if WEBHDFS_LIVE
            return new WebHdfsFileProvider(endpoint);
#else
            var transport = new WebHdfsTestTransport(uri => uri.PathAndQuery switch
            {
                "/webhdfs/v1/docs?op=LISTSTATUS" =>
                    WebHdfsTestTransport.ListStatus(WebHdfsTestTransport.StatusEntry("item")),
                "/webhdfs/v1/docs?op=GETFILESTATUS" =>
                    WebHdfsTestTransport.FileStatus("DIRECTORY", 0),
                "/webhdfs/v1/docs/item?op=GETFILESTATUS" => WebHdfsTestTransport.FileStatus(),
                "/webhdfs/v1/absent?op=GETFILESTATUS" => WebHdfsTestTransport.Error(
                    HttpStatusCode.NotFound, "FileNotFoundException", "File does not exist"),
                _ => throw new InvalidOperationException("Unexpected metadata request."),
            });
            return new WebHdfsFileProvider(endpoint, transport, disposeHandler: true);
#endif
        }
    }
}
