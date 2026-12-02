using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace CropSim.Editor
{
    /// <summary>Reproducible project configuration. Run: -executeMethod CropSim.Editor.ProjectSetup.Configure</summary>
    public static class ProjectSetup
    {
        const string SettingsDir = "Assets/CropSim/Settings";

        public static void Configure()
        {
            try
            {
                ConfigureCore();
                Debug.Log("[ProjectSetup] done");
                if (Application.isBatchMode) EditorApplication.Exit(0);
            }
            catch (System.Exception e)
            {
                Debug.LogError("[ProjectSetup] failed: " + e);
                if (Application.isBatchMode) EditorApplication.Exit(1);
            }
        }

        static void ConfigureCore()
        {
            // Version-control friendly serialisation.
            EditorSettings.serializationMode = SerializationMode.ForceText;
            EditorSettings.externalVersionControl = "Visible Meta Files";

            // Identity.
            PlayerSettings.companyName = "CropSim";
            PlayerSettings.productName = "CropSim";

            // Colour space, scripting.
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.SetApiCompatibilityLevel(NamedBuildTarget.Standalone, ApiCompatibilityLevel.NET_Standard);
            PlayerSettings.allowUnsafeCode = true;

            // Graphics API: D3D12 first, D3D11 second.
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64, false);
            PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64,
                new[] { GraphicsDeviceType.Direct3D12, GraphicsDeviceType.Direct3D11 });
            PlayerSettings.runInBackground = true;

            // URP asset + renderer.
            Directory.CreateDirectory(SettingsDir);
            string rendererPath = SettingsDir + "/CropSim_URP_Renderer.asset";
            string assetPath = SettingsDir + "/CropSim_URP.asset";
            var renderer = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(rendererPath);
            if (renderer == null)
            {
                renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(renderer, rendererPath);
            }
            var urp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(assetPath);
            if (urp == null)
            {
                urp = UniversalRenderPipelineAsset.Create(renderer);
                AssetDatabase.CreateAsset(urp, assetPath);
            }
            urp.supportsHDR = true;
            urp.msaaSampleCount = 4;
            EditorUtility.SetDirty(urp);
            EditorUtility.SetDirty(renderer);

            GraphicsSettings.defaultRenderPipeline = urp;
            int current = QualitySettings.GetQualityLevel();
            for (int i = 0; i < QualitySettings.names.Length; i++)
            {
                QualitySettings.SetQualityLevel(i, false);
                QualitySettings.renderPipeline = urp;
            }
            QualitySettings.SetQualityLevel(current, false);

            AssetDatabase.SaveAssets();

            // Spike scene and materials.
            SpikeSceneBuilder.Build();
            AssetDatabase.SaveAssets();
        }
    }
}