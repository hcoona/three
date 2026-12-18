// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System;
using System.Collections.Generic;

namespace WebHdfs.Extensions.FileProviders
{
    internal static class WebHdfsPath
    {
        private static readonly char[] Separators = { '/', '\\' };

        public static string? Normalize(string? path)
        {
            if (path is null || Contains(path, '\0'))
            {
                return null;
            }

            var segments = new List<string>();
            foreach (string segment in path.Split(
                Separators, StringSplitOptions.RemoveEmptyEntries))
            {
                switch (segment)
                {
                    case ".":
                        break;
                    case "..":
                        if (segments.Count == 0)
                        {
                            return null;
                        }

                        segments.RemoveAt(segments.Count - 1);
                        break;
                    default:
                        segments.Add(segment);
                        break;
                }
            }

            return string.Join("/", segments);
        }

        public static bool IsSeparator(char character) => character is '/' or '\\';

        public static bool Contains(string path, char character)
        {
#if NETSTANDARD2_0 || NET462
            return path.IndexOf(character) >= 0;
#else
            return path.Contains(character);
#endif
        }

        public static bool HasTrailingSeparator(string path) =>
            path.Length > 0 && IsSeparator(path[path.Length - 1]);

        public static string GetLeafName(string? path) =>
            path is null ? string.Empty : path.Substring(path.LastIndexOfAny(Separators) + 1);

        public static string GetLogicalLeafName(string path) =>
            path.Substring(path.LastIndexOf('/') + 1);

        public static string Join(string root, string relativePath)
        {
            if (relativePath.Length == 0)
            {
                return root;
            }

            return root == "/" ? root + relativePath : root + "/" + relativePath;
        }

        public static bool IsChildName(string name) =>
            name.Length > 0 && name is not ("." or "..") &&
            !Contains(name, '/') && !Contains(name, '\0');
    }
}
