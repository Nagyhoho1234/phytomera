using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class DocxBuild
{
    // -executeMethod DocxBuild.Build -backend mono|il2cpp -stripping Disabled|Minimal|Low|Medium|High -outDir <dir>
    public static void Build()
    {
        string backend = Arg("-backend", "mono");
        string stripping = Arg("-stripping", "Low");
        string outDir = Arg("-outDir", null);
        if (outDir == null) { Debug.LogError("missing -outDir"); EditorApplication.Exit(2); return; }

        var target = NamedBuildTarget.Standalone;
        PlayerSettings.SetScriptingBackend(target, backend == "il2cpp" ? ScriptingImplementation.IL2CPP : ScriptingImplementation.Mono2x);
        PlayerSettings.SetApiCompatibilityLevel(target, ApiCompatibilityLevel.NET_Standard);
        PlayerSettings.SetManagedStrippingLevel(target, (ManagedStrippingLevel)Enum.Parse(typeof(ManagedStrippingLevel), stripping));
        PlayerSettings.productName = "DocxSpike";
        PlayerSettings.companyName = "CropSim";
        PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64, true);

        Directory.CreateDirectory("Assets/Scenes");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        EditorSceneManager.SaveScene(scene, "Assets/Scenes/Main.unity");

        string exe = Path.Combine(outDir, "DocxSpike.exe");
        if (Directory.Exists(outDir)) Directory.Delete(outDir, true);
        var opts = new BuildPlayerOptions
        {
            scenes = new[] { "Assets/Scenes/Main.unity" },
            locationPathName = exe,
            target = BuildTarget.StandaloneWindows64,
            options = BuildOptions.None
        };
        var report = BuildPipeline.BuildPlayer(opts);
        Debug.Log("DocxBuild: backend=" + backend + " stripping=" + stripping + " result=" + report.summary.result + " errors=" + report.summary.totalErrors + " time=" + report.summary.totalTime);
        EditorApplication.Exit(report.summary.result == UnityEditor.Build.Reporting.BuildResult.Succeeded ? 0 : 1);
    }

    static string Arg(string name, string def)
    {
        var a = Environment.GetCommandLineArgs();
        for (int i = 0; i < a.Length - 1; i++) if (a[i] == name) return a[i + 1];
        return def;
    }
}
