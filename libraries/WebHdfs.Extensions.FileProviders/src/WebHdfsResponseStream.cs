// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System;
using System.IO;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

namespace WebHdfs.Extensions.FileProviders
{
    internal sealed class WebHdfsResponseStream : Stream
    {
        private readonly HttpResponseMessage response;
        private readonly Stream stream;
        private long? remaining;
        private int disposed;

        public WebHdfsResponseStream(
            HttpResponseMessage response, Stream stream, long? contentLength)
        {
            this.response = response;
            this.stream = stream;
            this.remaining = contentLength;
        }

        public override bool CanRead =>
            Volatile.Read(ref this.disposed) == 0 && this.stream.CanRead;

        public override bool CanSeek => false;

        public override bool CanWrite => false;

        public override long Length => throw new NotSupportedException();

        public override long Position
        {
            get => throw new NotSupportedException();
            set => throw new NotSupportedException();
        }

        public override void Flush()
        {
        }

        public override int Read(byte[] buffer, int offset, int count)
        {
            CheckBuffer(buffer, offset, count);
            int requested = this.GetReadSize(count);
            return requested == 0
                ? 0
                : this.RecordRead(this.stream.Read(buffer, offset, requested));
        }

        public override async Task<int> ReadAsync(
            byte[] buffer, int offset, int count, CancellationToken cancellationToken)
        {
            CheckBuffer(buffer, offset, count);
            cancellationToken.ThrowIfCancellationRequested();
            int requested = this.GetReadSize(count);
            if (requested == 0)
            {
                return 0;
            }

#if NETSTANDARD2_1_OR_GREATER || NETCOREAPP
            int read = await this.stream.ReadAsync(
                buffer.AsMemory(offset, requested), cancellationToken)
                .ConfigureAwait(false);
#else
            int read = await this.stream.ReadAsync(buffer, offset, requested, cancellationToken)
                .ConfigureAwait(false);
#endif
            return this.RecordRead(read);
        }

#if NETSTANDARD2_1_OR_GREATER || NETCOREAPP
        public override int Read(Span<byte> buffer)
        {
            int requested = this.GetReadSize(buffer.Length);
            return requested == 0
                ? 0
                : this.RecordRead(this.stream.Read(buffer.Slice(0, requested)));
        }

        public override async ValueTask<int> ReadAsync(
            Memory<byte> buffer, CancellationToken cancellationToken = default)
        {
            cancellationToken.ThrowIfCancellationRequested();
            int requested = this.GetReadSize(buffer.Length);
            if (requested == 0)
            {
                return 0;
            }

            int read = await this.stream.ReadAsync(buffer.Slice(0, requested), cancellationToken)
                .ConfigureAwait(false);
            return this.RecordRead(read);
        }
#endif

        public override long Seek(long offset, SeekOrigin origin) =>
            throw new NotSupportedException();

        public override void SetLength(long value) => throw new NotSupportedException();

        public override void Write(byte[] buffer, int offset, int count) =>
            throw new NotSupportedException();

        protected override void Dispose(bool disposing)
        {
            if (disposing && Interlocked.Exchange(ref this.disposed, 1) == 0)
            {
                this.response.Dispose();
            }

            base.Dispose(disposing);
        }

        private static void CheckBuffer(byte[] buffer, int offset, int count)
        {
#if NET8_0_OR_GREATER
            ValidateBufferArguments(buffer, offset, count);
#else
            if (buffer is null)
            {
                throw new ArgumentNullException(nameof(buffer));
            }

            if (offset < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(offset));
            }

            if (count < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(count));
            }

            if (count > buffer.Length - offset)
            {
                throw new ArgumentException(
                    "The offset and count exceed the length of the buffer.");
            }
#endif
        }

        private int GetReadSize(int count)
        {
#if NET8_0_OR_GREATER
            ObjectDisposedException.ThrowIf(Volatile.Read(ref this.disposed) != 0, this);
#else
            if (Volatile.Read(ref this.disposed) != 0)
            {
                throw new ObjectDisposedException(nameof(WebHdfsResponseStream));
            }
#endif

            return this.remaining is long available ? (int)Math.Min(count, available) : count;
        }

        private int RecordRead(int read)
        {
            if (this.remaining is long available)
            {
                if (read == 0)
                {
                    throw new IOException(
                        "The WebHDFS response ended before its Content-Length was read.");
                }

                this.remaining = available - read;
            }

            return read;
        }
    }
}
