using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;

namespace CropSim.Core
{
    // Tracks exactly the bytes delivered by a forward-only read. The caller owns the source.
    sealed class ResearchPayloadStream : Stream
    {
        readonly Stream source;
        readonly long maximumBytes;
        readonly string kind;
        readonly bool checksum;
        readonly CancellationToken cancellationToken;
        readonly HashAlgorithm hash = SHA256.Create();
        uint crc = uint.MaxValue;
        bool reachedEnd;

        internal ResearchPayloadStream(Stream source, long maximumBytes, string kind, bool checksum,
            CancellationToken cancellationToken)
        {
            this.source = source;
            this.maximumBytes = maximumBytes;
            this.kind = kind;
            this.checksum = checksum;
            this.cancellationToken = cancellationToken;
        }

        internal long BytesRead { get; private set; }
        internal uint Crc32 => crc ^ uint.MaxValue;

        public override int Read(byte[] buffer, int offset, int count)
        {
            cancellationToken.ThrowIfCancellationRequested();
            int read = source.Read(buffer, offset, (int)Math.Min(count, maximumBytes - BytesRead + 1));
            cancellationToken.ThrowIfCancellationRequested();
            if (read == 0)
            {
                if (count != 0) reachedEnd = true;
                return 0;
            }

            BytesRead += read;
            if (BytesRead > maximumBytes) throw ByteLimit(kind, maximumBytes);
            hash.TransformBlock(buffer, offset, read, null, 0);
            if (checksum)
            {
                uint value = crc;
                for (int i = offset; i < offset + read; ++i)
                    value = CrcTable[(value ^ buffer[i]) & 0xff] ^ (value >> 8);
                crc = value;
            }
            return read;
        }

        internal string CompleteHash()
        {
            cancellationToken.ThrowIfCancellationRequested();
            if (!reachedEnd) throw new InvalidDataException("The research byte stream did not reach its end.");
            hash.TransformFinalBlock(Array.Empty<byte>(), 0, 0);
            return ResearchJson.Hex(hash.Hash);
        }

        internal static InvalidDataException ByteLimit(string kind, long bytes)
            => new InvalidDataException($"The {kind} W4 bundle exceeds the {bytes / (1024 * 1024)} MiB import limit.");

        static readonly uint[] CrcTable = Enumerable.Range(0, 256).Select(index =>
        {
            uint value = (uint)index;
            for (int bit = 0; bit < 8; ++bit)
                value = (value & 1) != 0 ? 0xedb88320u ^ (value >> 1) : value >> 1;
            return value;
        }).ToArray();

        protected override void Dispose(bool disposing)
        {
            if (disposing) hash.Dispose();
            base.Dispose(disposing);
        }

        public override bool CanRead => true;
        public override bool CanSeek => false;
        public override bool CanWrite => false;
        public override long Length => throw new NotSupportedException();
        public override long Position { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
        public override void Flush() => throw new NotSupportedException();
        public override long Seek(long offset, SeekOrigin origin) => throw new NotSupportedException();
        public override void SetLength(long value) => throw new NotSupportedException();
        public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    }
}
