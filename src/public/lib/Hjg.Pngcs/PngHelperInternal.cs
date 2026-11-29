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
    using System.IO;
    using System.Text;
    using Hjg.Pngcs.Zlib;

    /// <summary>
    /// Some utility static methods for internal use.
    /// </summary>
    public class PngHelperInternal
    {

        [ThreadStatic]
        private static CRC32 crc32Engine;

        /// <summary>
        /// thread-singleton crc engine
        /// </summary>
        ///
        public static CRC32 GetCRC()
        {
            if (crc32Engine == null) crc32Engine = new CRC32();
            return crc32Engine;
        }

        /// <summary>
        /// Standard PNG file signature (8-byte magic header).
        /// </summary>
        [SuppressMessage(
            "Naming",
            "CA1707:Identifiers should not contain underscores",
            Justification = "Keep Public API compatibility")]
        public static readonly byte[] PNG_ID_SIGNATURE = { 256 - 119, 80, 78, 71, 13, 10, 26, 10 }; // png magic

        /// <summary>
        /// ISO-8859-1 (Latin-1) encoding used for PNG text chunks.
        /// </summary>
        public static readonly Encoding charsetLatin1 = Encoding.GetEncoding("ISO-8859-1"); // charset
        /// <summary>
        /// UTF-8 encoding used for international PNG text chunks.
        /// </summary>
        public static readonly Encoding charsetUtf8 = Encoding.GetEncoding("UTF-8"); // charset used for some chunks

        /// <summary>
        /// Enables or disables debug logging to standard output.
        /// </summary>
        [SuppressMessage(
            "Usage",
            "CA2211:Non-constant fields should not be visible",
            Justification = "Keep Public API compatibility")]
        public static bool DEBUG = false;

        /// <summary>
        /// Converts a floating-point value to a fixed-point integer scaled by 100,000.
        /// </summary>
        /// <param name="d">The value to convert.</param>
        /// <returns>The scaled integer value.</returns>
        public static int DoubleToInt100000(double d)
        {
            return (int)(d * 100000.0 + 0.5);
        }

        /// <summary>
        /// Converts a fixed-point integer scaled by 100,000 back to a double.
        /// </summary>
        /// <param name="i">The scaled integer value.</param>
        /// <returns>The unscaled double value.</returns>
        public static double IntToDouble100000(int i)
        {
            return i / 100000.0;
        }

        /// <summary>
        /// Writes a 2-byte big-endian integer to a stream.
        /// </summary>
        /// <param name="os">Destination stream.</param>
        /// <param name="n">Integer value to write.</param>
        public static void WriteInt2(Stream os, int n)
        {
            byte[] temp = { (byte)((n >> 8) & 0xff), (byte)(n & 0xff) };
            WriteBytes(os, temp);
        }

        /// <summary>
        /// -1 si eof
        /// </summary>
        ///
        public static int ReadInt2(Stream mask0)
        {
            try
            {
                int b1 = mask0.ReadByte();
                int b2 = mask0.ReadByte();
                if (b1 == -1 || b2 == -1)
                    return -1;
                return (b1 << 8) + b2;
            }
            catch (IOException e)
            {
                throw new PngjInputException("error reading readInt2", e);
            }
        }

        /// <summary>
        /// -1 si eof
        /// </summary>
        ///
        public static int ReadInt4(Stream mask0)
        {
            try
            {
                int b1 = mask0.ReadByte();
                int b2 = mask0.ReadByte();
                int b3 = mask0.ReadByte();
                int b4 = mask0.ReadByte();
                if (b1 == -1 || b2 == -1 || b3 == -1 || b4 == -1)
                    return -1;
                return (b1 << 24) + (b2 << 16) + (b3 << 8) + b4;
            }
            catch (IOException e)
            {
                throw new PngjInputException("error reading readInt4", e);
            }
        }

        /// <summary>
        /// Reads an unsigned 1-byte integer from a byte array.
        /// </summary>
        /// <param name="b">Source byte array.</param>
        /// <param name="offset">Index in <paramref name="b"/>.</param>
        /// <returns>The byte value as an integer (0-255).</returns>
        public static int ReadInt1fromByte(byte[] b, int offset)
        {
            return (b[offset] & 0xff);
        }

        /// <summary>
        /// Reads two bytes from <paramref name="b"/> at <paramref name="offset"/>, shifting the
        /// first byte by 16 bits (<c>(b[offset] &lt;&lt; 16) | b[offset + 1]</c>).
        /// </summary>
        /// <param name="b">Source byte array.</param>
        /// <param name="offset">Starting index in <paramref name="b"/>.</param>
        /// <returns>The decoded integer value.</returns>
        public static int ReadInt2fromBytes(byte[] b, int offset)
        {
            return ((b[offset] & 0xff) << 16) | ((b[offset + 1] & 0xff));
        }

        /// <summary>
        /// Reads a 4-byte big-endian integer from a byte array.
        /// </summary>
        /// <param name="b">Source byte array.</param>
        /// <param name="offset">Starting index in <paramref name="b"/>.</param>
        /// <returns>The decoded 32-bit integer value.</returns>
        public static int ReadInt4fromBytes(byte[] b, int offset)
        {
            return ((b[offset] & 0xff) << 24) | ((b[offset + 1] & 0xff) << 16)
                    | ((b[offset + 2] & 0xff) << 8) | (b[offset + 3] & 0xff);
        }

        /// <summary>
        /// Writes a 2-byte big-endian integer into a byte array.
        /// </summary>
        /// <param name="n">Integer value to write.</param>
        /// <param name="b">Destination byte array.</param>
        /// <param name="offset">Starting index in <paramref name="b"/>.</param>
        public static void WriteInt2tobytes(int n, byte[] b, int offset)
        {
            b[offset] = (byte)((n >> 8) & 0xff);
            b[offset + 1] = (byte)(n & 0xff);
        }

        /// <summary>
        /// Writes a 4-byte big-endian integer into a byte array.
        /// </summary>
        /// <param name="n">Integer value to write.</param>
        /// <param name="b">Destination byte array.</param>
        /// <param name="offset">Starting index in <paramref name="b"/>.</param>
        public static void WriteInt4tobytes(int n, byte[] b, int offset)
        {
            b[offset] = (byte)((n >> 24) & 0xff);
            b[offset + 1] = (byte)((n >> 16) & 0xff);
            b[offset + 2] = (byte)((n >> 8) & 0xff);
            b[offset + 3] = (byte)(n & 0xff);
        }

        /// <summary>
        /// Writes a 4-byte big-endian integer to a stream.
        /// </summary>
        /// <param name="os">Destination stream.</param>
        /// <param name="n">Integer value to write.</param>
        public static void WriteInt4(Stream os, int n)
        {
            byte[] temp = new byte[4];
            WriteInt4tobytes(n, temp, 0);
            WriteBytes(os, temp);
            //Console.WriteLine("writing int " + n + " b=" + (sbyte)temp[0] + "," + (sbyte)temp[1] + "," + (sbyte)temp[2] + "," + (sbyte)temp[3]);
        }

        /// <summary>
        /// guaranteed to read exactly len bytes. throws error if it cant
        /// </summary>
        ///
        public static void ReadBytes(Stream mask0, byte[] b, int offset, int len)
        {
            if (len == 0)
                return;
            try
            {
                int read = 0;
                while (read < len)
                {
                    int n = mask0.Read(b, offset + read, len - read);
                    if (n < 1)
                        throw new PngjInputException("error reading, " + n + " !=" + len);
                    read += n;
                }
            }
            catch (IOException e)
            {
                throw new PngjInputException("error reading", e);
            }
        }

        /// <summary>
        /// Skips a specified number of bytes in a stream by reading and discarding them.
        /// </summary>
        /// <param name="ist">Source stream.</param>
        /// <param name="len">Number of bytes to skip.</param>
        public static void SkipBytes(Stream ist, int len)
        {
            byte[] buf = new byte[8192 * 4];
            int read, remain = len;
            try
            {
                while (remain > 0)
                {
                    read = ist.Read(buf, 0, remain > buf.Length ? buf.Length : remain);
                    if (read < 0)
                        throw new PngjInputException("error reading (skipping) : EOF");
                    remain -= read;
                }
            }
            catch (IOException e)
            {
                throw new PngjInputException("error reading (skipping)", e);
            }
        }

        /// <summary>
        /// Writes all bytes of a buffer to a stream.
        /// </summary>
        /// <param name="os">Destination stream.</param>
        /// <param name="b">Byte array to write.</param>
        public static void WriteBytes(Stream os, byte[] b)
        {
            try
            {
                os.Write(b, 0, b.Length);
            }
            catch (IOException e)
            {
                throw new PngjOutputException(e);
            }
        }

        /// <summary>
        /// Writes a slice of a byte buffer to a stream.
        /// </summary>
        /// <param name="os">Destination stream.</param>
        /// <param name="b">Source byte array.</param>
        /// <param name="offset">Starting offset in <paramref name="b"/>.</param>
        /// <param name="n">Number of bytes to write.</param>
        public static void WriteBytes(Stream os, byte[] b, int offset, int n)
        {
            try
            {
                os.Write(b, offset, n);
            }
            catch (IOException e)
            {
                throw new PngjOutputException(e);
            }
        }

        /// <summary>
        /// Reads a single byte from a stream.
        /// </summary>
        /// <param name="mask0">Source stream.</param>
        /// <returns>The byte value read, or -1 at end of stream.</returns>
        public static int ReadByte(Stream mask0)
        {
            try
            {
                return mask0.ReadByte();
            }
            catch (IOException e)
            {
                throw new PngjOutputException(e);
            }
        }

        /// <summary>
        /// Writes a single byte to a stream.
        /// </summary>
        /// <param name="os">Destination stream.</param>
        /// <param name="b">Byte value to write.</param>
        public static void WriteByte(Stream os, byte b)
        {
            try
            {
                os.WriteByte((byte)b);
            }
            catch (IOException e)
            {
                throw new PngjOutputException(e);
            }
        }



        /// <summary>
        /// Unfilters a Paeth-filtered byte using its left, above, and upper-left neighbors.
        /// </summary>
        /// <param name="r">Filtered byte value.</param>
        /// <param name="a">Left neighbor byte.</param>
        /// <param name="b">Above neighbor byte.</param>
        /// <param name="c">Upper-left neighbor byte.</param>
        /// <returns>The unfiltered byte value (0-255).</returns>
        public static int UnfilterRowPaeth(int r, int a, int b, int c)
        { // a = left, b = above, c = upper left
            return (r + FilterPaethPredictor(a, b, c)) & 0xFF;
        }

        /// <summary>
        /// Computes the PNG Paeth predictor from neighboring byte values.
        /// </summary>
        /// <param name="a">Left neighbor byte.</param>
        /// <param name="b">Above neighbor byte.</param>
        /// <param name="c">Upper-left neighbor byte.</param>
        /// <returns>The predicted byte value.</returns>
        public static int FilterPaethPredictor(int a, int b, int c)
        {
            // from http://www.libpng.org/pub/png/spec/1.2/PNG-Filters.html
            // a = left, b = above, c = upper left
            int p = a + b - c;// ; initial estimate
            int pa = p >= a ? p - a : a - p;
            int pb = p >= b ? p - b : b - p;
            int pc = p >= c ? p - c : c - p;
            // ; return nearest of a,b,c,
            // ; breaking ties in order a,b,c.
            if (pa <= pb && pa <= pc)
                return a;
            else if (pb <= pc)
                return b;
            else
                return c;
        }


        /// <summary>
        /// Writes a debug message to standard output when <see cref="DEBUG"/> is <c>true</c>.
        /// </summary>
        /// <param name="msg">Message to log.</param>
        public static void Logdebug(string msg)
        {
            if (DEBUG)
                Console.Out.WriteLine(msg);
        }


        /// <summary>
        /// Initializes CRC testing on the specified <see cref="PngReader"/>.
        /// </summary>
        /// <param name="pngr">The PNG reader instance.</param>
        public static void InitCrcForTests(PngReader pngr)
        {
            pngr.InitCrctest();
        }

        /// <summary>
        /// Gets the accumulated CRC test value from the specified <see cref="PngReader"/>.
        /// </summary>
        /// <param name="pngr">The PNG reader instance.</param>
        /// <returns>The CRC test value.</returns>
        public static long GetCrctestVal(PngReader pngr)
        {
            return pngr.GetCrctestVal();
        }


        internal static void Log(string p, Exception e)
        {
            Console.Error.WriteLine(p);
        }
    }
}
