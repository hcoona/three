// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace WebHdfs.Extensions.FileProviders.UnitTest
{
    internal sealed class Settings
    {
        public string NameNodeUri { get; set; }

        public string FilePath { get; set; }

        public string DirectoryPath { get; set; }

        public string NotExistingPath { get; set; }

        public bool IsConfigured =>
            !string.IsNullOrWhiteSpace(NameNodeUri)
            && !string.IsNullOrWhiteSpace(FilePath)
            && !string.IsNullOrWhiteSpace(DirectoryPath)
            && !string.IsNullOrWhiteSpace(NotExistingPath);
    }
}
