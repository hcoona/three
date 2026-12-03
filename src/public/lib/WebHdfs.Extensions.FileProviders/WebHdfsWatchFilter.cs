// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System;
using System.Collections.Generic;
using WebHdfs.Extensions.FileProviders.Models;

namespace WebHdfs.Extensions.FileProviders
{
    internal sealed class WebHdfsWatchFilter
    {
        private readonly string logicalPath;
        private readonly string? pattern;

        private WebHdfsWatchFilter(string logicalPath, string? pattern)
        {
            this.logicalPath = logicalPath;
            this.pattern = pattern;
        }

        public static WebHdfsWatchFilter? Create(string root, string? filter)
        {
            if (string.IsNullOrEmpty(filter) || WebHdfsPath.HasTrailingSeparator(filter!))
            {
                return null;
            }

            string path = filter!;
            if (!WebHdfsPath.Contains(path, '*'))
            {
                string? relativePath = WebHdfsPath.Normalize(path);
                return string.IsNullOrEmpty(relativePath)
                    ? null
                    : new WebHdfsWatchFilter(WebHdfsPath.Join(root, relativePath!), pattern: null);
            }

            // Only the leaf may be a wildcard, with no parent segments anywhere in the pattern.
            var segments = path.Replace('\\', '/').Split('/');
            string leaf = segments[segments.Length - 1];
            if (!WebHdfsPath.Contains(leaf, '*') || leaf == "**" ||
                leaf.StartsWith("**.", StringComparison.Ordinal))
            {
                return null;
            }

            for (int index = 0; index < segments.Length - 1; index++)
            {
                string segment = segments[index];
                if (segment == ".." || WebHdfsPath.Contains(segment, '*'))
                {
                    return null;
                }
            }

            string? parent = WebHdfsPath.Normalize(
                string.Join("/", segments, 0, segments.Length - 1));
            if (parent is null || WebHdfsPath.Contains(leaf, '\0'))
            {
                return null;
            }

            string pattern = leaf == "*.*" ? "*" : leaf;
            return new WebHdfsWatchFilter(WebHdfsPath.Join(root, parent), pattern);
        }

        public HashSet<SignatureEntry> Observe(WebHdfsProtocol protocol)
        {
            var signature = new HashSet<SignatureEntry>();
            if (this.pattern is null)
            {
                var status = protocol.GetStatus(this.logicalPath);
                if (status is not null && status.Type != WebHdfsFileType.SYMLINK)
                {
                    signature.Add(new SignatureEntry(string.Empty, status));
                }
            }
            else
            {
                var entries = protocol.ListDirectory(this.logicalPath);
                if (entries is not null)
                {
                    foreach (var entry in entries)
                    {
                        if (entry.Type == WebHdfsFileType.FILE &&
                            Matches(this.pattern, entry.PathSuffix!))
                        {
                            signature.Add(new SignatureEntry(entry.PathSuffix!, entry));
                        }
                    }
                }
            }

            return signature;
        }

        private static bool Matches(string pattern, string name)
        {
            int patternIndex = 0;
            int nameIndex = 0;
            int lastStar = -1;
            int starEnd = 0;

            while (nameIndex < name.Length)
            {
                if (patternIndex < pattern.Length && pattern[patternIndex] == '*')
                {
                    lastStar = patternIndex++;
                    starEnd = nameIndex;
                }
                else if (patternIndex < pattern.Length && pattern[patternIndex] == name[nameIndex])
                {
                    patternIndex++;
                    nameIndex++;
                }
                else if (lastStar >= 0)
                {
                    // Retry with the last star consuming one more character.
                    patternIndex = lastStar + 1;
                    nameIndex = ++starEnd;
                }
                else
                {
                    return false;
                }
            }

            while (patternIndex < pattern.Length && pattern[patternIndex] == '*')
            {
                patternIndex++;
            }

            return patternIndex == pattern.Length;
        }

        internal readonly struct SignatureEntry : IEquatable<SignatureEntry>
        {
            private readonly string name;
            private readonly WebHdfsFileType kind;
            private readonly long? fileId;
            private readonly long length;
            private readonly long modificationTime;

            public SignatureEntry(string name, WebHdfsFileStatus status)
            {
                this.name = name;
                this.kind = status.Type;
                this.fileId = status.FileId;
                this.length = status.Length;
                this.modificationTime = status.ModificationTime;
            }

            public bool Equals(SignatureEntry other) =>
                string.Equals(this.name, other.name, StringComparison.Ordinal) &&
                this.kind == other.kind &&
                this.fileId == other.fileId &&
                this.length == other.length &&
                this.modificationTime == other.modificationTime;

            public override bool Equals(object? obj) =>
                obj is SignatureEntry other && this.Equals(other);

            public override int GetHashCode()
            {
                unchecked
                {
                    int hash = this.name is string value
                        ? StringComparer.Ordinal.GetHashCode(value)
                        : 0;
                    hash = (hash * 31) + (int)this.kind;
                    hash = (hash * 31) + this.fileId.GetHashCode();
                    hash = (hash * 31) + this.length.GetHashCode();
                    return (hash * 31) + this.modificationTime.GetHashCode();
                }
            }
        }
    }
}
