using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using PcSpike;

public static class PcBuild
{
    const string Settings = "Assets/Settings";

    public static void Setup()
    {
        Directory.CreateDirectory(Settings);
        Directory.CreateDirectory("Assets/Scenes");

        // URP renderer + asset with the EDL feature
        var rd = ScriptableObject.CreateInstance<UniversalRendererData>();
        AssetDatabase.CreateAsset(rd, Settings + "/PcRenderer.asset");
        var edl = ScriptableObject.CreateInstance<EdlFeature>();
        edl.name = "EdlFeature";
        AssetDatabase.AddObjectToAsset(edl, rd);
        AssetDatabase.TryGetGUIDAndLocalFileIdentifier(edl, out _, out long fileId);
        var so = new SerializedObject(rd);
        var feats = so.FindProperty("m_RendererFeatures");
        var map = so.FindProperty("m_RendererFeatureMap");
        feats.arraySize++; feats.GetArrayElementAtIndex(feats.arraySize - 1).objectReferenceValue = edl;
        map.arraySize++; map.GetArrayElementAtIndex(map.arraySize - 1).longValue = fileId;
        so.ApplyModifiedProperties();
        EditorUtility.SetDirty(rd);

        var rp = UniversalRenderPipelineAsset.Create(rd);
        rp.supportsHDR = false;
        rp.msaaSampleCount = 1;
        rp.supportsCameraDepthTexture = true;
        rp.supportsCameraOpaqueTexture = false;
        AssetDatabase.CreateAsset(rp, Settings + "/PcURP.asset");
        GraphicsSettings.defaultRenderPipeline = rp;
        for (int i = 0; i < QualitySettings.names.Length; i++)
        {
            QualitySettings.SetQualityLevel(i, false);
            QualitySettings.renderPipeline = rp;
            QualitySettings.vSyncCount = 0;
        }

        // empty scene; everything else is created by PcApp at runtime
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        EditorSceneManager.SaveScene(scene, "Assets/Scenes/Main.unity");
        EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene("Assets/Scenes/Main.unity", true) };

        PlayerSettings.companyName = "CropSim";
        PlayerSettings.productName = "PcSpike";
        PlayerSettings.colorSpace = ColorSpace.Linear;
        PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64, false);
        PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64, new[] { GraphicsDeviceType.Direct3D12 });
        PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
        PlayerSettings.defaultScreenWidth = 1920;
        PlayerSettings.defaultScreenHeight = 1080;
        PlayerSettings.resizableWindow = false;
        PlayerSettings.runInBackground = true;
        PlayerSettings.visibleInBackground = true;
        PlayerSettings.enableFrameTimingStats = true;
        PlayerSettings.SetScriptingBackend(UnityEditor.Build.NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
        AssetDatabase.SaveAssets();
        Debug.Log("[PcBuild] setup done");
    }

    public static void BuildPlayer()
    {
        if (!File.Exists("Assets/Settings/PcURP.asset")) Setup();
        var opts = new BuildPlayerOptions
        {
            scenes = new[] { "Assets/Scenes/Main.unity" },
            locationPathName = @"E:\cropsim\spikes\unity_pointcloud\out\player\PcSpike.exe",
            target = BuildTarget.StandaloneWindows64,
            options = BuildOptions.None,
        };
        var report = BuildPipeline.BuildPlayer(opts);
        Debug.Log("[PcBuild] result " + report.summary.result + " size " + report.summary.totalSize);
        EditorApplication.Exit(report.summary.result == UnityEditor.Build.Reporting.BuildResult.Succeeded ? 0 : 1);
    }
}
