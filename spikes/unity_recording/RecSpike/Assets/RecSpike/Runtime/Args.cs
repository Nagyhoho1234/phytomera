using System;
using System.Collections.Generic;
using System.Globalization;

namespace RecSpike
{
    /// <summary>Command line parsing: "-key value" pairs and bare flags.</summary>
    public sealed class Args
    {
        readonly Dictionary<string, string> _kv = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        readonly HashSet<string> _flags = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        public Args(string[] argv)
        {
            for (int i = 1; i < argv.Length; i++)
            {
                string a = argv[i];
                if (!a.StartsWith("-")) continue;
                string key = a.Substring(1);
                if (i + 1 < argv.Length && !argv[i + 1].StartsWith("-")) { _kv[key] = argv[i + 1]; i++; }
                else _flags.Add(key);
            }
        }
        public bool Has(string k) => _kv.ContainsKey(k) || _flags.Contains(k);
        public string Str(string k, string d) => _kv.TryGetValue(k, out var v) ? v : d;
        public int Int(string k, int d) => _kv.TryGetValue(k, out var v) && int.TryParse(v, NumberStyles.Integer, CultureInfo.InvariantCulture, out var r) ? r : d;
    }
}
