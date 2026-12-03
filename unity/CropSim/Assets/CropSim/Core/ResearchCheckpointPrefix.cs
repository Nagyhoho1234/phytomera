using System;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using Newtonsoft.Json;

namespace CropSim.Core
{
    // Hash complete records, including skipped optics. Containers contribute fixed-size
    // digests. Object keys sort ordinally and array elements stay in their native order.
    sealed class ResearchRecordFingerprint : IDisposable
    {
        const int DigestBytes = 32;
        const int InlineCharacters = 16;
        const int ValueBytes = 2 + sizeof(int) + DigestBytes;
        readonly Frame[] _frames = new Frame[ResearchJson.MaximumDepth + 1];
        readonly byte[] _value = new byte[ValueBytes];
        readonly byte[] _largeText = new byte[ResearchJson.MaximumString * sizeof(char)];
        readonly HashAlgorithm _textHash = SHA256.Create();
        int _depth;
        byte[] _recordDigest;

        internal void Add(JsonToken type, object value)
        {
            switch (type)
            {
                case JsonToken.StartArray:
                case JsonToken.StartObject:
                    if (_frames[_depth] == null) _frames[_depth] = new Frame();
                    _frames[_depth++].Start(type);
                    break;
                case JsonToken.EndArray:
                case JsonToken.EndObject:
                    byte[] digest = _frames[--_depth].Complete();
                    if (_depth == 0) _recordDigest = digest;
                    else
                    {
                        _value[0] = (byte)type;
                        Buffer.BlockCopy(digest, 0, _value, 1, DigestBytes);
                        _frames[_depth - 1].AddValue(_value, 1 + DigestBytes);
                    }
                    break;
                case JsonToken.PropertyName:
                    _frames[_depth - 1].AddKey((string)value);
                    break;
                default:
                    _frames[_depth - 1].AddValue(_value, Encode(type, value));
                    break;
            }
        }

        int Encode(JsonToken type, object value)
        {
            _value[0] = (byte)type;
            switch (value)
            {
                case double number:
                    _value[1] = 0;
                    return AddBits(_value, 2, BitConverter.DoubleToInt64Bits(number), sizeof(long));
                case long number:
                    _value[1] = 0;
                    return AddBits(_value, 2, number, sizeof(long));
                case bool flag:
                    _value[1] = flag ? (byte)1 : (byte)0;
                    return 2;
                case null:
                    return 1;
                default:
                    string text = value as string ?? Convert.ToString(value, CultureInfo.InvariantCulture);
                    bool inline = text.Length <= InlineCharacters;
                    _value[1] = inline ? (byte)1 : (byte)2;
                    int start = AddBits(_value, 2, text.Length, sizeof(int));
                    if (inline) return start + Encoding.Unicode.GetBytes(text, 0, text.Length, _value, start);
                    int bytes = Encoding.Unicode.GetBytes(text, 0, text.Length, _largeText, 0);
                    Buffer.BlockCopy(_textHash.ComputeHash(_largeText, 0, bytes), 0, _value, start, DigestBytes);
                    return start + DigestBytes;
            }
        }

        static int AddBits(byte[] buffer, int start, long value, int bytes)
        {
            for (int index = 0; index < bytes; ++index)
                buffer[start + index] = (byte)(value >> (index * 8));
            return start + bytes;
        }

        internal string Complete() => ResearchJson.Hex(_recordDigest);

        public void Dispose()
        {
            foreach (var frame in _frames) frame?.Dispose();
            _textHash.Dispose();
        }

        sealed class Frame : IDisposable
        {
            readonly IncrementalHash _hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            readonly byte[] _buffer = new byte[64 * 1024];
            string[] _keys;
            int[] _order;
            byte[] _values;
            int[] _sizes;
            bool _object;
            bool _ordered;
            int _count;
            int _used;

            internal void Start(JsonToken type)
            {
                _object = type == JsonToken.StartObject;
                _ordered = true;
                _count = 0;
                _used = 1;
                _buffer[0] = (byte)type;
                if (_object && _keys == null)
                {
                    _keys = new string[ResearchJson.MaximumObjectProperties];
                    _order = new int[_keys.Length];
                    _values = new byte[_keys.Length * ValueBytes];
                    _sizes = new int[_keys.Length];
                }
            }

            internal void AddKey(string key)
            {
                if (_count > 0 && StringComparer.Ordinal.Compare(_keys[_count - 1], key) >= 0) _ordered = false;
                _keys[_count] = key;
                _order[_count] = _count;
                ++_count;
            }

            internal void AddValue(byte[] bytes, int length)
            {
                if (_object)
                {
                    int index = _count - 1;
                    Buffer.BlockCopy(bytes, 0, _values, index * ValueBytes, length);
                    _sizes[index] = length;
                }
                else Append(bytes, 0, length);
            }

            void Append(byte[] bytes, int start, int length)
            {
                if (_used + length > _buffer.Length) Flush();
                Buffer.BlockCopy(bytes, start, _buffer, _used, length);
                _used += length;
            }

            void Flush()
            {
                _hash.AppendData(_buffer, 0, _used);
                _used = 0;
            }

            internal byte[] Complete()
            {
                if (_object)
                {
                    if (!_ordered) Array.Sort(_keys, _order, 0, _count, StringComparer.Ordinal);
                    for (int i = 0; i < _count; ++i)
                    {
                        string key = _keys[i];
                        if (_used + sizeof(int) + key.Length * sizeof(char) > _buffer.Length) Flush();
                        _used = AddBits(_buffer, _used, key.Length, sizeof(int));
                        _used += Encoding.Unicode.GetBytes(key, 0, key.Length, _buffer, _used);
                        int index = _order[i];
                        Append(_values, index * ValueBytes, _sizes[index]);
                    }
                    Array.Clear(_keys, 0, _count);
                }
                Flush();
                return _hash.GetHashAndReset();
            }

            public void Dispose() => _hash.Dispose();
        }
    }

    sealed class ResearchCheckpointPrefix
    {
        readonly string[] _snapshots;
        readonly string[] _diagnostics;
        bool _verifying;

        internal ResearchCheckpointPrefix(int committedDay)
        {
            _snapshots = new string[committedDay + 1];
            _diagnostics = new string[committedDay];
        }

        internal bool Includes(bool snapshot, int index) => index < (snapshot ? _snapshots : _diagnostics).Length;
        internal void VerifyNextRun() => _verifying = true;

        internal void Observe(bool snapshot, int index, string digest)
        {
            var records = snapshot ? _snapshots : _diagnostics;
            if (!_verifying) records[index] = digest;
            else if (records[index] != digest)
                throw new InvalidDataException("The continuation changed the checkpoint's "
                    + (snapshot ? "snapshot at DAT " + index : "daily record at DAT " + (index + 1)) + ".");
        }
    }
}
