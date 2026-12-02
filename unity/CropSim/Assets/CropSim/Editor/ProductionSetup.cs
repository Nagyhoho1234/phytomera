using System;
using System.IO;
using System.Linq;
using CropSim.Runtime;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UIElements;
using UnityEngine.Rendering.Universal;

namespace CropSim.Editor
{
    public static class ProductionSetup
    {
        public const string MainScene = "Assets/CropSim/Scenes/Main.unity";
        public const string CaptureScene = "Assets/CropSim/Scenes/Capture.unity";
        public static void Configure()
        {
            try { BuildScenes(true); if (Application.isBatchMode) EditorApplication.Exit(0); }
            catch (Exception e) { Debug.LogError(e); if (Application.isBatchMode) EditorApplication.Exit(1); }
        }
        public static void BuildScenes(bool force = false)
        {
            Directory.CreateDirectory("Assets/CropSim/Scenes"); Directory.CreateDirectory("Assets/CropSim/Settings"); AssetDatabase.Refresh();
            var panel = AssetDatabase.LoadAssetAtPath<PanelSettings>("Assets/CropSim/Settings/RuntimePanel.asset");
            if (panel == null) { panel = ScriptableObject.CreateInstance<PanelSettings>(); panel.scaleMode = PanelScaleMode.ScaleWithScreenSize; panel.referenceResolution = new Vector2Int(1600, 900); AssetDatabase.CreateAsset(panel, "Assets/CropSim/Settings/RuntimePanel.asset"); }
            var shader = Shader.Find("CropSim/PlantVertex"); if (shader == null) throw new Exception("Plant shader not compiled.");
            var material = AssetDatabase.LoadAssetAtPath<Material>("Assets/CropSim/Settings/PlantVertex.mat");
            if (material == null) { material = new Material(shader); AssetDatabase.CreateAsset(material, "Assets/CropSim/Settings/PlantVertex.mat"); }
            if (!force && File.Exists(MainScene) && File.Exists(CaptureScene))
            {
                var existing = EditorSceneManager.OpenScene(MainScene, OpenSceneMode.Single);
                if (existing.GetRootGameObjects().Any(root => root.GetComponent<SimulationController>() != null))
                {
                    EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(MainScene, true), new EditorBuildSettingsScene(CaptureScene, true) };
                    AssetDatabase.SaveAssets(); return;
                }
            }
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var cameraObject = new GameObject("Main Camera") { tag = "MainCamera" }; var camera = cameraObject.AddComponent<Camera>(); cameraObject.AddComponent<UniversalAdditionalCameraData>();
            camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = new Color(.015f, .025f, .045f); camera.transform.position = new Vector3(3, 2, -4); camera.transform.LookAt(new Vector3(0, .6f, 0));
            var app = new GameObject("CropSim application"); var controller = app.AddComponent<SimulationController>(); controller.Panel = panel; controller.PlantCamera = camera; controller.PlantMaterial = material; app.AddComponent<GrowthRecorder>();
            EditorSceneManager.SaveScene(scene, MainScene); EditorSceneManager.SaveScene(scene, CaptureScene);
            foreach (string path in new[] { MainScene, CaptureScene }) File.WriteAllLines(path, File.ReadAllLines(path).Select(line => line.TrimEnd()));
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(MainScene, true), new EditorBuildSettingsScene(CaptureScene, true) };
            AssetDatabase.SaveAssets();
        }
    }
}
