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

using System;

namespace Hjg.Pngcs.Chunks
{
    /// <summary>
    /// A Chunk type that does not allow duplicate in an image
    /// </summary>
    public abstract class PngChunkSingle : PngChunk
    {
        /// <summary>
        /// Initializes a new instance of the <see cref="PngChunkSingle"/> class.
        /// </summary>
        /// <param name="id">The 4-character chunk type identifier.</param>
        /// <param name="imgInfo">The image information.</param>
        public PngChunkSingle(string id, ImageInfo imgInfo)
            : base(id, imgInfo)
        {
        }

        /// <summary>
        /// Returns <c>false</c> because this chunk type does not allow multiple instances in a PNG
        /// image.
        /// </summary>
        /// <returns>Always <c>false</c>.</returns>
        public sealed override bool AllowsMultiple()
        {
            return false;
        }

        /// <summary>
        /// Returns a hash code based on the chunk identifier.
        /// </summary>
        /// <returns>A hash code for the current chunk.</returns>
        public override int GetHashCode()
        {
            int prime = 31;
            int result = 1;
            result = prime * result + ((Id == null) ? 0 : Id.GetHashCode());
            return result;
        }

        /// <summary>
        /// Determines whether the specified object is a <see cref="PngChunkSingle"/> with the same
        /// chunk identifier.
        /// </summary>
        /// <param name="obj">The object to compare with the current chunk.</param>
        /// <returns><c>true</c> if <paramref name="obj"/> is a <see cref="PngChunkSingle"/> with an
        /// equal <see cref="PngChunk.Id"/>; otherwise, <c>false</c>.</returns>
        public override bool Equals(object obj)
        {
            return (obj is PngChunkSingle && Id != null && Id.Equals(((PngChunkSingle)obj).Id, StringComparison.Ordinal));
        }

    }
}
