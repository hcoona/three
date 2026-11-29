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

namespace Hjg.Pngcs.Chunks
{
    using Hjg.Pngcs;

    /// <summary>
    /// cHRM chunk, see http://www.w3.org/TR/PNG/#11cHRM
    /// </summary>
    public class PngChunkCHRM : PngChunkSingle
    {
        /// <summary>Chunk ID ("cHRM").</summary>
        public const string ID = ChunkHelper.cHRM;

        private double whitex, whitey;
        private double redx, redy;
        private double greenx, greeny;
        private double bluex, bluey;

        /// <summary>
        /// Initializes a new instance of the <see cref="PngChunkCHRM"/> class.
        /// </summary>
        /// <param name="info">The image information.</param>
        public PngChunkCHRM(ImageInfo info)
            : base(ID, info)
        {
        }

        /// <inheritdoc/>
        public override ChunkOrderingConstraint GetOrderingConstraint()
        {
            return ChunkOrderingConstraint.AFTER_PLTE_BEFORE_IDAT;
        }

        /// <inheritdoc/>
        public override ChunkRaw CreateRawChunk()
        {
            ChunkRaw c = null;
            c = createEmptyChunk(32, true);
            PngHelperInternal.WriteInt4tobytes(PngHelperInternal.DoubleToInt100000(whitex), c.Data, 0);
            PngHelperInternal.WriteInt4tobytes(PngHelperInternal.DoubleToInt100000(whitey), c.Data, 4);
            PngHelperInternal.WriteInt4tobytes(PngHelperInternal.DoubleToInt100000(redx), c.Data, 8);
            PngHelperInternal.WriteInt4tobytes(PngHelperInternal.DoubleToInt100000(redy), c.Data, 12);
            PngHelperInternal.WriteInt4tobytes(PngHelperInternal.DoubleToInt100000(greenx), c.Data, 16);
            PngHelperInternal.WriteInt4tobytes(PngHelperInternal.DoubleToInt100000(greeny), c.Data, 20);
            PngHelperInternal.WriteInt4tobytes(PngHelperInternal.DoubleToInt100000(bluex), c.Data, 24);
            PngHelperInternal.WriteInt4tobytes(PngHelperInternal.DoubleToInt100000(bluey), c.Data, 28);
            return c;
        }

        /// <inheritdoc/>
        public override void ParseFromRaw(ChunkRaw c)
        {
            if (c.Len != 32)
                throw new PngjException("bad chunk " + c);
            whitex = PngHelperInternal.IntToDouble100000(PngHelperInternal.ReadInt4fromBytes(c.Data, 0));
            whitey = PngHelperInternal.IntToDouble100000(PngHelperInternal.ReadInt4fromBytes(c.Data, 4));
            redx = PngHelperInternal.IntToDouble100000(PngHelperInternal.ReadInt4fromBytes(c.Data, 8));
            redy = PngHelperInternal.IntToDouble100000(PngHelperInternal.ReadInt4fromBytes(c.Data, 12));
            greenx = PngHelperInternal.IntToDouble100000(PngHelperInternal.ReadInt4fromBytes(c.Data, 16));
            greeny = PngHelperInternal.IntToDouble100000(PngHelperInternal.ReadInt4fromBytes(c.Data, 20));
            bluex = PngHelperInternal.IntToDouble100000(PngHelperInternal.ReadInt4fromBytes(c.Data, 24));
            bluey = PngHelperInternal.IntToDouble100000(PngHelperInternal.ReadInt4fromBytes(c.Data, 28));
        }

        /// <inheritdoc/>
        public override void CloneDataFromRead(PngChunk other)
        {
            PngChunkCHRM otherx = (PngChunkCHRM)other;
            whitex = otherx.whitex;
            whitey = otherx.whitex;
            redx = otherx.redx;
            redy = otherx.redy;
            greenx = otherx.greenx;
            greeny = otherx.greeny;
            bluex = otherx.bluex;
            bluey = otherx.bluey;
        }

        /// <summary>
        /// Sets the white point and primary chromaticity coordinates.
        /// </summary>
        /// <param name="whitex">The white point x coordinate.</param>
        /// <param name="whitey">The white point y coordinate.</param>
        /// <param name="redx">The red primary x coordinate.</param>
        /// <param name="redy">The red primary y coordinate.</param>
        /// <param name="greenx">The green primary x coordinate.</param>
        /// <param name="greeny">The green primary y coordinate.</param>
        /// <param name="bluex">The blue primary x coordinate.</param>
        /// <param name="bluey">The blue primary y coordinate.</param>
        public void SetChromaticities(double whitex, double whitey, double redx, double redy, double greenx, double greeny,
                double bluex, double bluey)
        {
            this.whitex = whitex;
            this.redx = redx;
            this.greenx = greenx;
            this.bluex = bluex;
            this.whitey = whitey;
            this.redy = redy;
            this.greeny = greeny;
            this.bluey = bluey;
        }

        /// <summary>
        /// Gets the white point and primary chromaticity coordinates.
        /// </summary>
        /// <returns>An array of 8 values: [whitex, whitey, redx, redy, greenx, greeny, bluex,
        /// bluey].</returns>
        public double[] GetChromaticities()
        {
            return new double[] { whitex, whitey, redx, redy, greenx, greeny, bluex, bluey };
        }
    }
}
