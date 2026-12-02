using System;
using System.IO;
using UnityEngine;

namespace CropSim.Native
{
    /// <summary>Where the native core comes from (ADR-16, design 7.3).</summary>
    public static class NativePaths
    {
        public const string EnvVar = "CROPSIM_NATIVE_DIR";
        public const string EditorPrefKey = "CropSim.NativeDir";
        public const string DllName = "cropsim_native.dll";

        public static string ProjectRoot => Directory.GetParent(Application.dataPath).FullName;

        public static string RepoRoot => Path.GetFullPath(Path.Combine(ProjectRoot, "..", ".."));

        /// <summary>Spike stub output; replaced by the real install directory once WP-11 lands.</summary>
        public static string DefaultEditorDir => Path.Combine(RepoRoot, "spikes", "native_stub", "out", "bin", "Release");

        public static string ResolveDir()
        {
#if UNITY_EDITOR
            string env = Environment.GetEnvironmentVariable(EnvVar);
            if (!string.IsNullOrEmpty(env)) return env;
            string pref = UnityEditor.EditorPrefs.GetString(EditorPrefKey, "");
            if (!string.IsNullOrEmpty(pref)) return pref;
            return DefaultEditorDir;
#else
            return Path.Combine(Application.dataPath, "Plugins", "x86_64");
#endif
        }

        public static string ResolveDll() => Path.Combine(ResolveDir(), DllName);

        public static string ShadowDir
        {
            get
            {
#if UNITY_EDITOR
                return NativeCore.DefaultShadowDir(ProjectRoot);
#else
                return null;   // players load in place
#endif
            }
        }
    }
}