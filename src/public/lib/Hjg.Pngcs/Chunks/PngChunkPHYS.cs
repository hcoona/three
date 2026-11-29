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
    /// pHYs chunk: http://www.w3.org/TR/PNG/#11pHYs
    /// </summary>
    public class PngChunkPHYS : PngChunkSingle
    {
        /// <summary>
        /// Chunk type identifier (<c>pHYs</c>).
        /// </summary>
        public const string ID = ChunkHelper.pHYs;

        /// <summary>
        /// Gets or sets the pixels per unit on the X axis.
        /// </summary>
        public long PixelsxUnitX { get; set; }

        /// <summary>
        /// Gets or sets the pixels per unit on the Y axis.
        /// </summary>
        public long PixelsxUnitY { get; set; }

        /// <summary>
        /// Gets or sets the unit specifier (0: unknown, 1: meter).
        /// </summary>
        public int Units { get; set; }

        /// <summary>
        /// Initializes a new instance of the <see cref="PngChunkPHYS"/> class.
        /// </summary>
        /// <param name="info">The image information.</param>
        public PngChunkPHYS(ImageInfo info)
            : base(ID, info)
        {
        }

        /// <inheritdoc/>
        public override ChunkOrderingConstraint GetOrderingConstraint()
        {
            return ChunkOrderingConstraint.BEFORE_IDAT;
        }

        /// <inheritdoc/>
        public override ChunkRaw CreateRawChunk()
        {
            ChunkRaw c = createEmptyChunk(9, true);
            PngHelperInternal.WriteInt4tobytes((int)PixelsxUnitX, c.Data, 0);
            PngHelperInternal.WriteInt4tobytes((int)PixelsxUnitY, c.Data, 4);
            c.Data[8] = (byte)Units;
            return c;
        }

        /// <inheritdoc/>
        public override void CloneDataFromRead(PngChunk other)
        {
            PngChunkPHYS otherx = (PngChunkPHYS)other;
            this.PixelsxUnitX = otherx.PixelsxUnitX;
            this.PixelsxUnitY = otherx.PixelsxUnitY;
            this.Units = otherx.Units;
        }

        /// <inheritdoc/>
        public override void ParseFromRaw(ChunkRaw c)
        {
            if (c.Len != 9)
                throw new PngjException("bad chunk length " + c);
            PixelsxUnitX = PngHelperInternal.ReadInt4fromBytes(c.Data, 0);
            if (PixelsxUnitX < 0)
                PixelsxUnitX += 0x100000000L;
            PixelsxUnitY = PngHelperInternal.ReadInt4fromBytes(c.Data, 4);
            if (PixelsxUnitY < 0)
                PixelsxUnitY += 0x100000000L;
            Units = PngHelperInternal.ReadInt1fromByte(c.Data, 8);
        }

        /// <summary>
        /// Gets the resolution in dots per inch (DPI), or -1 if units are not meters or X and Y
        /// differ.
        /// </summary>
        /// <returns>The DPI value, or -1 if unavailable or asymmetric.</returns>
        public double GetAsDpi()
        {
            if (Units != 1 || PixelsxUnitX != PixelsxUnitY)
                return -1;
            return ((double)PixelsxUnitX) * 0.0254d;
        }

        /// <summary>
        /// Gets the X and Y resolutions in dots per inch (DPI), or <c>{ -1, -1 }</c> if the
        /// physical unit is unknown.
        /// </summary>
        /// <returns>A two-element array containing the X and Y DPI values.</returns>
        public double[] GetAsDpi2()
        {
            if (Units != 1)
                return new double[] { -1, -1 };
            return new double[] { ((double)PixelsxUnitX) * 0.0254, ((double)PixelsxUnitY) * 0.0254 };
        }

        /// <summary>
        /// Sets the resolution in dots per inch (DPI) equally for both X and Y axes.
        /// </summary>
        /// <param name="dpi">The resolution in dots per inch.</param>
        public void SetAsDpi(double dpi)
        {
            Units = 1;
            PixelsxUnitX = (long)(dpi / 0.0254d + 0.5d);
            PixelsxUnitY = PixelsxUnitX;
        }

        /// <summary>
        /// Sets the X and Y resolutions in dots per inch (DPI).
        /// </summary>
        /// <param name="dpix">The horizontal resolution in dots per inch.</param>
        /// <param name="dpiy">The vertical resolution in dots per inch.</param>
        public void SetAsDpi2(double dpix, double dpiy)
        {
            Units = 1;
            PixelsxUnitX = (long)(dpix / 0.0254 + 0.5);
            PixelsxUnitY = (long)(dpiy / 0.0254 + 0.5);
        }


    }
}
