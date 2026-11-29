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

using System.IO;

namespace Hjg.Pngcs.Zlib
{


    /// <summary>
    /// Factory methods for creating zlib input and output streams.
    /// </summary>
    public class ZlibStreamFactory
    {
        /// <summary>
        /// Creates a zlib input (decompression) stream wrapping the specified stream.
        /// </summary>
        /// <param name="st">The underlying compressed input stream.</param>
        /// <param name="leaveOpen"><c>true</c> to leave <paramref name="st"/> open when the
        /// returned stream is closed; otherwise, <c>false</c>.</param>
        /// <returns>A new <see cref="AZlibInputStream"/> instance.</returns>
        public static AZlibInputStream createZlibInputStream(Stream st, bool leaveOpen)
        {
            return new AZlibInputStream(st, leaveOpen);
        }

        /// <summary>
        /// Creates a zlib input (decompression) stream wrapping the specified stream and closing it
        /// when disposed.
        /// </summary>
        /// <param name="st">The underlying compressed input stream.</param>
        /// <returns>A new <see cref="AZlibInputStream"/> instance.</returns>
        public static AZlibInputStream createZlibInputStream(Stream st)
        {
            return createZlibInputStream(st, false);
        }

        /// <summary>
        /// Creates a zlib output (compression) stream with the specified compression level and
        /// strategy.
        /// </summary>
        /// <param name="st">The underlying output stream.</param>
        /// <param name="compressLevel">
        /// The DEFLATE compression level (0 = no compression, 1-5 = fastest, 6-9 = optimal).
        /// </param>
        /// <param name="strat">Unused compression strategy parameter.</param>
        /// <param name="leaveOpen"><c>true</c> to leave <paramref name="st"/> open when the
        /// returned stream is closed; otherwise, <c>false</c>.</param>
        /// <returns>A new <see cref="AZlibOutputStream"/> instance.</returns>
        public static AZlibOutputStream createZlibOutputStream(Stream st, int compressLevel, EDeflateCompressStrategy strat, bool leaveOpen)
        {
            return new AZlibOutputStream(st, compressLevel, strat, leaveOpen);
        }

        /// <summary>
        /// Creates a zlib output (compression) stream with default settings and closes the
        /// underlying stream when disposed.
        /// </summary>
        /// <param name="st">The underlying output stream.</param>
        /// <returns>A new <see cref="AZlibOutputStream"/> instance.</returns>
        public static AZlibOutputStream createZlibOutputStream(Stream st)
        {
            return createZlibOutputStream(st, false);
        }

        /// <summary>
        /// Creates a zlib output (compression) stream with default compression level and strategy.
        /// </summary>
        /// <param name="st">The underlying output stream.</param>
        /// <param name="leaveOpen"><c>true</c> to leave <paramref name="st"/> open when the
        /// returned stream is closed; otherwise, <c>false</c>.</param>
        /// <returns>A new <see cref="AZlibOutputStream"/> instance.</returns>
        public static AZlibOutputStream createZlibOutputStream(Stream st, bool leaveOpen)
        {
            return createZlibOutputStream(st, DeflateCompressLevel.DEFAULT, EDeflateCompressStrategy.Default, leaveOpen);
        }
    }
}
