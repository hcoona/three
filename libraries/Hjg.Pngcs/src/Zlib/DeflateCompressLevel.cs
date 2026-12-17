// Pngcs is a CSharp implementation of PNG binary reader and writer.
// Copyright (C) 2025 Shuai Zhang <zhangshuai.ustc@gmail.com>
//
// Based on original work:
//   Copyright 2012    Hernán J. González    hgonzalez@gmail.com
//   Licensed under the Apache License, Version 2.0
//
//   You should have received a copy of the Apache License 2.0
//   along with the program.
//   If not, see <http://www.apache.org/licenses/LICENSE-2.0>
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY, without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with this program.  If not, see <https://www.gnu.org/licenses/>.

using System.Diagnostics.CodeAnalysis;

namespace Hjg.Pngcs.Zlib
{
    /// <summary>
    /// Standard DEFLATE compression levels (0-9).
    /// </summary>
    public class DeflateCompressLevel
    {
        /// <summary>
        /// No compression (level 0).
        /// </summary>
        [SuppressMessage(
            "Naming",
            "CA1707:Identifiers should not contain underscores",
            Justification = "Keep Public API compatibility")]
        public const int NO_COMPRESSION = 0;

        /// <summary>
        /// Fastest compression (level 3).
        /// </summary>
        public const int FASTEST = 3;

        /// <summary>
        /// Default compression (level 6).
        /// </summary>
        public const int DEFAULT = 6;

        /// <summary>
        /// Optimal compression (level 9).
        /// </summary>
        public const int OPTIMAL = 9;
    }
}
