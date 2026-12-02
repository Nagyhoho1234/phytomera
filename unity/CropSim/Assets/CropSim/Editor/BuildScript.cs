using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;
using CropSim.Native;

namespace CropSim.Editor
{
    /// <summary>-executeMethod CropSim.Editor.BuildScript.BuildWindowsPlayer -backend Mono|IL2CPP -out dir</summary>
    public static class BuildScript
    {
        static string Arg(string name, string def = null)
        {
            var a = Environment.GetCommandLineArgs();
            for (int i = 0; i < a.Length - 1; i++) if (a[i] == name) return a[i + 1];
            return def;
        }

        public static void BuildWindowsPlayer()
        {
            int code = 1;
            try
            {
                string backend = Arg("-backend", "Mono");
                string outDir = Arg("-out");
                if (string.IsNullOrEmpty(outDir)) throw new ArgumentException("-out missing");
                Directory.CreateDirectory(outDir);
                bool il2cpp = string.Equals(backend, "IL2CPP", StringComparison.OrdinalIgnoreCase);
                PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, il2cpp ? ScriptingImplementation.IL2CPP : ScriptingImplementation.Mono2x);
                if (il2cpp)
                {
                    // Optional: pick a specific MSVC toolset (the Editor reads these through vswhere / env).
                    Debug.Log("[Build] IL2CPP toolset env VCToolsVersion=" + Environment.GetEnvironmentVariable("VCToolsVersion"));
                }
                var opts = new BuildPlayerOptions
                {
                    scenes = new[] { SpikeSceneBuilder.ScenePath },
                    locationPathName = Path.Combine(outDir, "CropSim.exe"),
                    target = BuildTarget.StandaloneWindows64,
                    options = BuildOptions.None
                };
                var report = BuildPipeline.BuildPlayer(opts);
                Debug.Log("[Build] result=" + report.summary.result + " errors=" + report.summary.totalErrors + " size=" + report.summary.totalSize);
                if (report.summary.result == BuildResult.Succeeded)
                {
                    CopyNative(outDir);
                    code = 0;
                }
            }
            catch (Exception e) { Debug.LogError("[Build] exception: " + e); }
            EditorApplication.Exit(code);
        }

        /// <summary>Post-process: cropsim_native.dll + .pdb into CropSim_Data\Plugins\x86_64.</summary>
        static void CopyNative(string outDir)
        {
            string dir = NativePaths.ResolveDir();
            string dst = Path.Combine(outDir, "CropSim_Data", "Plugins", "x86_64");
            Directory.CreateDirectory(dst);
            foreach (var f in new[] { "cropsim_native.dll", "cropsim_native.pdb" })
            {
                string s = Path.Combine(dir, f);
                if (File.Exists(s)) { File.Copy(s, Path.Combine(dst, f), true); Debug.Log("[Build] copied " + s); }
                else if (f.EndsWith(".dll")) throw new FileNotFoundException("native dll missing", s);
            }
        }
    }
}