using System;
using System.Collections.Generic;
using System.Linq;

namespace CropSim.Core
{
    /// <summary>
    /// Hungarian text for the strings the panels build in English. Whole strings are looked up first; otherwise every known
    /// English fragment is replaced, longest first, so composed status lines keep their numbers, ids and units.
    /// Units, symbols, identifiers and file names are never translated.
    /// </summary>
    public static partial class UiText
    {
        static readonly Dictionary<string, string> Table = new Dictionary<string, string>(StringComparer.Ordinal);
        static KeyValuePair<string, string>[] _fragments;

        static UiText()
        {
            Extra(); Shell(); Comparison(); Editor(); Events(); Organs(); Controller(); Research(); ResearchEditor(); Messages();
            _fragments = Table.Where(pair => pair.Key.Length >= 3 && !WholeOnly.Contains(pair.Key)).OrderByDescending(pair => pair.Key.Length).ToArray();
        }

        static readonly HashSet<string> WholeOnly = new HashSet<string>(StringComparer.Ordinal);
        static void Add(string english, string hungarian) => Table[english] = hungarian;
        /// <summary>Whole-string entry only: too short or too common to replace inside longer text.</summary>
        static void AddExact(string english, string hungarian) { Table[english] = hungarian; WholeOnly.Add(english); }

        public static string Translate(string text, string language)
        {
            if (language != "hu" || string.IsNullOrEmpty(text)) return text;
            if (Table.TryGetValue(text, out string whole)) return whole;
            string result = text;
            foreach (var pair in _fragments)
                if (result.IndexOf(pair.Key, StringComparison.Ordinal) >= 0) result = result.Replace(pair.Key, pair.Value);
            return result;
        }

        public static int Count => Table.Count;
    }
}
