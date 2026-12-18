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

namespace Hjg.Pngcs
{

    using System;
    using System.Diagnostics.CodeAnalysis;
    using Hjg.Pngcs.Chunks;

    /// <summary>
    /// Bunch of utility static methods to process/analyze an image line.
    ///
    /// Not essential at all, some methods are probably to be removed if future releases.
    ///
    /// TODO: document this better
    ///
    /// </summary>
    ///
    public class ImageLineHelper
    {

        /// <summary>
        /// Given an indexed line with a palette, unpacks as a RGB array
        /// </summary>
        /// <param name="line">ImageLine as returned from PngReader</param>
        /// <param name="pal">Palette chunk</param>
        /// <param name="trns">TRNS chunk (optional)</param>
        /// <param name="buf">Preallocated array, optional</param>
        /// <returns>R G B (one byte per sample)</returns>
        public static int[] Palette2rgb(ImageLine line, PngChunkPLTE pal, PngChunkTRNS trns, int[] buf)
        {
            bool isalpha = trns != null;
            int channels = isalpha ? 4 : 3;
            int nsamples = line.ImgInfo.Cols * channels;
            if (buf == null || buf.Length < nsamples)
                buf = new int[nsamples];
            if (!line.SamplesUnpacked)
                line = line.unpackToNewImageLine();
            bool isbyte = line.SampleType == ImageLine.ESampleType.BYTE;
            int nindexesWithAlpha = trns != null ? trns.GetPalletteAlpha().Length : 0;
            for (int c = 0; c < line.ImgInfo.Cols; c++)
            {
                int index = isbyte ? (line.ScanlineB[c] & 0xFF) : line.Scanline[c];
                pal.GetEntryRgb(index, buf, c * channels);
                if (isalpha)
                {
                    int alpha = index < nindexesWithAlpha ? trns.GetPalletteAlpha()[index] : 255;
                    buf[c * channels + 3] = alpha;
                }
            }
            return buf;
        }

        /// <summary>
        /// Given an indexed line with a palette, unpacks as an RGB array.
        /// </summary>
        /// <param name="line">ImageLine as returned from PngReader.</param>
        /// <param name="pal">Palette chunk.</param>
        /// <param name="buf">Preallocated array, optional.</param>
        /// <returns>RGB sample array (one byte per sample).</returns>
        public static int[] Palette2rgb(ImageLine line, PngChunkPLTE pal, int[] buf)
        {
            return Palette2rgb(line, pal, null, buf);
        }

        /// <summary>
        /// Packs RGB components into a 32-bit ARGB integer with opaque alpha (0xFF).
        /// </summary>
        /// <param name="r">Red component (0-255).</param>
        /// <param name="g">Green component (0-255).</param>
        /// <param name="b">Blue component (0-255).</param>
        /// <returns>32-bit ARGB pixel value.</returns>
        public static int ToARGB8(int r, int g, int b)
        {
            unchecked
            {
                return ((int)(0xFF000000)) | ((r) << 16) | ((g) << 8) | (b);
            }
        }

        /// <summary>
        /// Packs RGBA components into a 32-bit ARGB integer.
        /// </summary>
        /// <param name="r">Red component (0-255).</param>
        /// <param name="g">Green component (0-255).</param>
        /// <param name="b">Blue component (0-255).</param>
        /// <param name="a">Alpha component (0-255).</param>
        /// <returns>32-bit ARGB pixel value.</returns>
        public static int ToARGB8(int r, int g, int b, int a)
        {
            return ((a) << 24) | ((r) << 16) | ((g) << 8) | (b);
        }

        /// <summary>
        /// Reads RGB or RGBA components from an integer buffer and packs them into a 32-bit ARGB
        /// integer.
        /// </summary>
        /// <param name="buff">Source sample buffer.</param>
        /// <param name="offset">Starting index in <paramref name="buff"/>.</param>
        /// <param name="alpha">True if the buffer includes an alpha channel.</param>
        /// <returns>32-bit ARGB pixel value.</returns>
        public static int ToARGB8(int[] buff, int offset, bool alpha)
        {
            return alpha
                ? ToARGB8(buff[offset++], buff[offset++], buff[offset++], buff[offset])
                : ToARGB8(buff[offset++], buff[offset++], buff[offset]);
        }

        /// <summary>
        /// Reads RGB or RGBA components from a byte buffer and packs them into a 32-bit ARGB
        /// integer.
        /// </summary>
        /// <param name="buff">Source sample buffer.</param>
        /// <param name="offset">Starting index in <paramref name="buff"/>.</param>
        /// <param name="alpha">True if the buffer includes an alpha channel.</param>
        /// <returns>32-bit ARGB pixel value.</returns>
        public static int ToARGB8(byte[] buff, int offset, bool alpha)
        {
            return alpha
                ? ToARGB8(buff[offset++], buff[offset++], buff[offset++], buff[offset])
                : ToARGB8(buff[offset++], buff[offset++], buff[offset]);
        }

        /// <summary>
        /// Unpacks a 32-bit ARGB integer into an integer sample buffer.
        /// </summary>
        /// <param name="val">32-bit ARGB pixel value.</param>
        /// <param name="buff">Destination sample buffer.</param>
        /// <param name="offset">Starting index in <paramref name="buff"/>.</param>
        /// <param name="alpha">True to also write the alpha component.</param>
        public static void FromARGB8(int val, int[] buff, int offset, bool alpha)
        {
            buff[offset++] = ((val >> 16) & 0xFF);
            buff[offset++] = ((val >> 8) & 0xFF);
            buff[offset] = (val & 0xFF);
            if (alpha)
                buff[offset + 1] = ((val >> 24) & 0xFF);
        }

        /// <summary>
        /// Unpacks a 32-bit ARGB integer into a byte sample buffer.
        /// </summary>
        /// <param name="val">32-bit ARGB pixel value.</param>
        /// <param name="buff">Destination sample buffer.</param>
        /// <param name="offset">Starting index in <paramref name="buff"/>.</param>
        /// <param name="alpha">True to also write the alpha component.</param>
        public static void FromARGB8(int val, byte[] buff, int offset, bool alpha)
        {
            buff[offset++] = (byte)((val >> 16) & 0xFF);
            buff[offset++] = (byte)((val >> 8) & 0xFF);
            buff[offset] = (byte)(val & 0xFF);
            if (alpha)
                buff[offset + 1] = (byte)((val >> 24) & 0xFF);
        }

        /// <summary>
        /// Gets a pixel from an <see cref="ImageLine"/> as a 32-bit ARGB integer.
        /// </summary>
        /// <param name="line">Source image line.</param>
        /// <param name="column">Zero-based pixel column index.</param>
        /// <returns>32-bit ARGB pixel value.</returns>
        public static int GetPixelToARGB8(ImageLine line, int column)
        {
            if (line.IsInt())
                return ToARGB8(line.Scanline, column * line.channels, line.ImgInfo.Alpha);
            else
                return ToARGB8(line.ScanlineB, column * line.channels, line.ImgInfo.Alpha);
        }

        /// <summary>
        /// Sets a pixel in an <see cref="ImageLine"/> from a 32-bit ARGB integer.
        /// </summary>
        /// <param name="line">Target image line.</param>
        /// <param name="column">Zero-based pixel column index.</param>
        /// <param name="argb">32-bit ARGB pixel value.</param>
        public static void SetPixelFromARGB8(ImageLine line, int column, int argb)
        {
            if (line.IsInt())
                FromARGB8(argb, line.Scanline, column * line.channels, line.ImgInfo.Alpha);
            else
                FromARGB8(argb, line.ScanlineB, column * line.channels, line.ImgInfo.Alpha);
        }

        /// <summary>
        /// Sets a pixel's RGBA components in an <see cref="ImageLine"/>.
        /// </summary>
        /// <param name="line">Target image line.</param>
        /// <param name="col">Zero-based pixel column index.</param>
        /// <param name="r">Red component.</param>
        /// <param name="g">Green component.</param>
        /// <param name="b">Blue component.</param>
        /// <param name="a">Alpha component (written only if the image has an alpha
        /// channel).</param>
        public static void SetPixel(ImageLine line, int col, int r, int g, int b, int a)
        {
            int offset = col * line.channels;
            if (line.IsInt())
            {
                line.Scanline[offset++] = r;
                line.Scanline[offset++] = g;
                line.Scanline[offset] = b;
                if (line.ImgInfo.Alpha)
                    line.Scanline[offset + 1] = a;
            }
            else
            {
                line.ScanlineB[offset++] = (byte)r;
                line.ScanlineB[offset++] = (byte)g;
                line.ScanlineB[offset] = (byte)b;
                if (line.ImgInfo.Alpha)
                    line.ScanlineB[offset + 1] = (byte)a;
            }
        }

        /// <summary>
        /// Sets a pixel's RGB components in an <see cref="ImageLine"/>, using maximum alpha if an
        /// alpha channel is present.
        /// </summary>
        /// <param name="line">Target image line.</param>
        /// <param name="col">Zero-based pixel column index.</param>
        /// <param name="r">Red component.</param>
        /// <param name="g">Green component.</param>
        /// <param name="b">Blue component.</param>
        public static void SetPixel(ImageLine line, int col, int r, int g, int b)
        {
            SetPixel(line, col, r, g, b, line.maxSampleVal);
        }

        /// <summary>
        /// Reads a sample from an <see cref="ImageLine"/> normalized to [0, 1).
        /// </summary>
        /// <param name="line">Source image line.</param>
        /// <param name="pos">Sample index in the scanline.</param>
        /// <returns>Normalized sample value.</returns>
        public static double ReadDouble(ImageLine line, int pos)
        {
            if (line.IsInt())
                return line.Scanline[pos] / (line.maxSampleVal + 0.9);
            else
                return (line.ScanlineB[pos]) / (line.maxSampleVal + 0.9);
        }

        /// <summary>
        /// Writes a normalized sample value in [0, 1) to an <see cref="ImageLine"/>.
        /// </summary>
        /// <param name="line">Target image line.</param>
        /// <param name="d">Normalized sample value.</param>
        /// <param name="pos">Sample index in the scanline.</param>
        public static void WriteDouble(ImageLine line, double d, int pos)
        {
            if (line.IsInt())
                line.Scanline[pos] = (int)(d * (line.maxSampleVal + 0.99));
            else
                line.ScanlineB[pos] = (byte)(d * (line.maxSampleVal + 0.99));
        }

        /// <summary>
        /// Performs bilinear interpolation between four integer values.
        /// </summary>
        /// <param name="a">Top-left value.</param>
        /// <param name="b">Top-right value.</param>
        /// <param name="c">Bottom-left value.</param>
        /// <param name="d">Bottom-right value.</param>
        /// <param name="dx">Horizontal interpolation factor in [0, 1].</param>
        /// <param name="dy">Vertical interpolation factor in [0, 1].</param>
        /// <returns>The interpolated integer value.</returns>
        public static int Interpol(int a, int b, int c, int d, double dx, double dy)
        {
            // a b -> x (0-1)
            // c d
            double e = a * (1.0 - dx) + b * dx;
            double f = c * (1.0 - dx) + d * dx;
            return (int)(e * (1 - dy) + f * dy + 0.5);
        }

        /// <summary>
        /// Clamps an integer value to the range [0, 255].
        /// </summary>
        /// <param name="i">Value to clamp.</param>
        /// <returns>Clamped value in [0, 255].</returns>
        [SuppressMessage(
            "Naming",
            "CA1707:Identifiers should not contain underscores",
            Justification = "Keep Public API compatibility")]
        public static int ClampTo_0_255(int i)
        {
            return i > 255 ? 255 : (i < 0 ? 0 : i);
        }

        /// <summary>
        /// Clamps a double value to the range [0, 1).
        /// </summary>
        /// <param name="i">Value to clamp.</param>
        /// <returns>Clamped value in [0, 1).</returns>
        public static double ClampDouble(double i)
        {
            return i < 0 ? 0 : (i >= 1 ? 0.999999 : i);
        }

        /// <summary>
        /// Clamps an integer value to the range [0, 65535].
        /// </summary>
        /// <param name="i">Value to clamp.</param>
        /// <returns>Clamped value in [0, 65535].</returns>
        [SuppressMessage(
            "Naming",
            "CA1707:Identifiers should not contain underscores",
            Justification = "Keep Public API compatibility")]
        public static int ClampTo_0_65535(int i)
        {
            return i > 65535 ? 65535 : (i < 0 ? 0 : i);
        }

        /// <summary>
        /// Clamps an integer value to the range [-128, 127].
        /// </summary>
        /// <param name="x">Value to clamp.</param>
        /// <returns>Clamped value in [-128, 127].</returns>
        [SuppressMessage(
            "Naming",
            "CA1707:Identifiers should not contain underscores",
            Justification = "Keep Public API compatibility")]
        public static int ClampTo_128_127(int x)
        {
            return x > 127 ? 127 : (x < -128 ? -128 : x);
        }

        /// <summary>
        /// Unpacks packed integer samples into an unpacked integer array.
        /// </summary>
        /// <param name="imgInfo">Image metadata.</param>
        /// <param name="src">Source packed sample array.</param>
        /// <param name="dst">Optional destination array.</param>
        /// <param name="scale">True to scale sample values to 0-255.</param>
        /// <returns>Unpacked integer sample array.</returns>
        public static int[] Unpack(ImageInfo imgInfo, int[] src, int[] dst, bool scale)
        {
            int len1 = imgInfo.SamplesPerRow;
            int len0 = imgInfo.SamplesPerRowPacked;
            if (dst == null || dst.Length < len1)
                dst = new int[len1];
            if (imgInfo.Packed)
                ImageLine.unpackInplaceInt(imgInfo, src, dst, scale);
            else
                Array.Copy(src, 0, dst, 0, len0);
            return dst;
        }

        /// <summary>
        /// Unpacks packed byte samples into an unpacked byte array.
        /// </summary>
        /// <param name="imgInfo">Image metadata.</param>
        /// <param name="src">Source packed sample array.</param>
        /// <param name="dst">Optional destination array.</param>
        /// <param name="scale">True to scale sample values to 0-255.</param>
        /// <returns>Unpacked byte sample array.</returns>
        public static byte[] Unpack(ImageInfo imgInfo, byte[] src, byte[] dst, bool scale)
        {
            int len1 = imgInfo.SamplesPerRow;
            int len0 = imgInfo.SamplesPerRowPacked;
            if (dst == null || dst.Length < len1)
                dst = new byte[len1];
            if (imgInfo.Packed)
                ImageLine.unpackInplaceByte(imgInfo, src, dst, scale);
            else
                Array.Copy(src, 0, dst, 0, len0);
            return dst;
        }

        /// <summary>
        /// Packs unpacked integer samples into a packed integer array.
        /// </summary>
        /// <param name="imgInfo">Image metadata.</param>
        /// <param name="src">Source unpacked sample array.</param>
        /// <param name="dst">Optional destination array.</param>
        /// <param name="scale">True if input sample values are scaled to 0-255.</param>
        /// <returns>Packed integer sample array.</returns>
        public static int[] Pack(ImageInfo imgInfo, int[] src, int[] dst, bool scale)
        {
            int len0 = imgInfo.SamplesPerRowPacked;
            if (dst == null || dst.Length < len0)
                dst = new int[len0];
            if (imgInfo.Packed)
                ImageLine.packInplaceInt(imgInfo, src, dst, scale);
            else
                Array.Copy(src, 0, dst, 0, len0);
            return dst;
        }

        /// <summary>
        /// Packs unpacked byte samples into a packed byte array.
        /// </summary>
        /// <param name="imgInfo">Image metadata.</param>
        /// <param name="src">Source unpacked sample array.</param>
        /// <param name="dst">Optional destination array.</param>
        /// <param name="scale">True if input sample values are scaled to 0-255.</param>
        /// <returns>Packed byte sample array.</returns>
        public static byte[] Pack(ImageInfo imgInfo, byte[] src, byte[] dst, bool scale)
        {
            int len0 = imgInfo.SamplesPerRowPacked;
            if (dst == null || dst.Length < len0)
                dst = new byte[len0];
            if (imgInfo.Packed)
                ImageLine.packInplaceByte(imgInfo, src, dst, scale);
            else
                Array.Copy(src, 0, dst, 0, len0);
            return dst;
        }

    }
}
