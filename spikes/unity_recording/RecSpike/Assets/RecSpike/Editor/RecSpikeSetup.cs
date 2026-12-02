using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;

namespace RecSpike.Editor
{
    public static class RecSpikeSetup
    {
        const string Res = "Assets/Resources/";
        const string SceneDir = "Assets/Scenes";
        const string ScenePath = "Assets/Scenes/Capture.unity";
        const string SettingsDir = "Assets/RecSpike/Settings/";

        public static void Configure()
        {
            Directory.CreateDirectory(Res);
            Directory.CreateDirectory(SettingsDir);
            Directory.CreateDirectory(SceneDir);

            // --- URP asset and renderer ---
            var rd = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(SettingsDir + "RecRenderer.asset");
            if (rd == null)
            {
                rd = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(rd, SettingsDir + "RecRenderer.asset");
            }
            var urp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(SettingsDir + "RecURP.asset");
            if (urp == null)
            {
                urp = UniversalRenderPipelineAsset.Create(rd);
                AssetDatabase.CreateAsset(urp, SettingsDir + "RecURP.asset");
            }
            urp.supportsHDR = true;
            urp.msaaSampleCount = 1;
            urp.shadowDistance = 30f;
            EditorUtility.SetDirty(urp);
            GraphicsSettings.defaultRenderPipeline = urp;
            for (int i = 0; i < QualitySettings.names.Length; i++)
            {
                QualitySettings.SetQualityLevel(i, false);
                QualitySettings.renderPipeline = urp;
                QualitySettings.vSyncCount = 0;
            }

            // --- player settings ---
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64, false);
            PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64,
                new[] { GraphicsDeviceType.Direct3D12, GraphicsDeviceType.Direct3D11 });
            PlayerSettings.SetApiCompatibilityLevel(NamedBuildTarget.Standalone, ApiCompatibilityLevel.NET_Standard);
            PlayerSettings.allowUnsafeCode = true;
            PlayerSettings.companyName = "CropSim";
            PlayerSettings.productName = "RecSpike";
            PlayerSettings.runInBackground = true;
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
            PlayerSettings.defaultScreenWidth = 1280; PlayerSettings.defaultScreenHeight = 720;
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
            EditorSettings.serializationMode = SerializationMode.ForceText;
            EditorSettings.externalVersionControl = "Visible Meta Files";

            // --- materials ---
            var lit = Shader.Find("Universal Render Pipeline/Lit");
            var unlit = Shader.Find("Universal Render Pipeline/Unlit");
            MakeMat("RecWood", lit, m =>
            {
                m.SetColor("_BaseColor", new Color(0.30f, 0.20f, 0.12f));
                m.SetFloat("_Smoothness", 0.15f);
                m.SetFloat("_Cull", 0f);
            });
            MakeMat("RecGlow", lit, m =>
            {
                m.SetColor("_BaseColor", new Color(0.05f, 0.25f, 0.2f));
                m.EnableKeyword("_EMISSION");
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                m.SetColor("_EmissionColor", new Color(0.1f, 2.2f, 1.6f) * 3f);
                m.SetFloat("_Cull", 0f);
            });
            MakeMat("RecGround", lit, m =>
            {
                m.SetColor("_BaseColor", new Color(0.12f, 0.16f, 0.14f));
                m.SetFloat("_Smoothness", 0.3f);
            });
            MakeMat("RecBitOn", unlit, m => { m.SetColor("_BaseColor", Color.white); m.SetFloat("_Cull", 0f); });
            MakeMat("RecBitOff", unlit, m => { m.SetColor("_BaseColor", Color.black); m.SetFloat("_Cull", 0f); });

            // --- Volume profile with bloom + tonemapping ---
            string vpPath = Res + "RecVolume.asset";
            AssetDatabase.DeleteAsset(vpPath);
            var vp = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(vp, vpPath);
            var bloom = vp.Add<UnityEngine.Rendering.Universal.Bloom>(true);
            bloom.threshold.Override(1.0f);
            bloom.intensity.Override(1.4f);
            bloom.scatter.Override(0.7f);
            var tm = vp.Add<Tonemapping>(true);
            tm.mode.Override(TonemappingMode.Neutral);
            AssetDatabase.AddObjectToAsset(bloom, vp);
            AssetDatabase.AddObjectToAsset(tm, vp);
            EditorUtility.SetDirty(vp);

            // --- PanelSettings (UI Toolkit off-screen chart) ---
            string psPath = Res + "RecChartPanel.asset";
            if (AssetDatabase.LoadAssetAtPath<PanelSettings>(psPath) == null)
            {
                var ps = ScriptableObject.CreateInstance<PanelSettings>();
                string[] themes = AssetDatabase.FindAssets("t:ThemeStyleSheet");
                foreach (var g in themes)
                {
                    var p = AssetDatabase.GUIDToAssetPath(g);
                    var ts = AssetDatabase.LoadAssetAtPath<ThemeStyleSheet>(p);
                    UnityEngine.Debug.Log("[RecSpikeSetup] theme candidate " + p);
                    if (ts != null && ps.themeStyleSheet == null) ps.themeStyleSheet = ts;
                }
                AssetDatabase.CreateAsset(ps, psPath);
            }

            // --- scene ---
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            new GameObject("CaptureRunner").AddComponent<CaptureRunner>();
            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            UnityEngine.Debug.Log("[RecSpikeSetup] configured");
        }

        static void MakeMat(string name, Shader sh, System.Action<Material> init)
        {
            string path = Res + name + ".mat";
            AssetDatabase.DeleteAsset(path);
            var m = new Material(sh) { name = name };
            init(m);
            AssetDatabase.CreateAsset(m, path);
        }

        public static void BuildPlayer()
        {
            string outDir = Path.GetFullPath(@"E:\cropsim\spikes\unity_recording\out\player");
            string[] args = System.Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++) if (args[i] == "-out") outDir = args[i + 1];
            Directory.CreateDirectory(outDir);
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
            var opts = new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                target = BuildTarget.StandaloneWindows64,
                locationPathName = Path.Combine(outDir, "RecSpike.exe"),
                options = BuildOptions.None,
            };
            var rep = BuildPipeline.BuildPlayer(opts);
            UnityEngine.Debug.Log("[RecSpikeBuild] result=" + rep.summary.result + " errors=" + rep.summary.totalErrors + " size=" + rep.summary.totalSize);
            EditorApplication.Exit(rep.summary.result == BuildResult.Succeeded ? 0 : 1);
        }
    }
}
