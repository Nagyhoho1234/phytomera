using System.IO;
using CropSim.Spikes;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace CropSim.Editor
{
    public static class SpikeSceneBuilder
    {
        public const string ScenePath = "Assets/CropSim/Spikes/NativeSpike.unity";

        public static void Build()
        {
            Directory.CreateDirectory("Assets/CropSim/Spikes");
            AssetDatabase.Refresh();
            var meshShader = Shader.Find("CropSim/SpikePointsMesh");
            var bufShader = Shader.Find("CropSim/SpikePointsBuffer");
            if (meshShader == null || bufShader == null) throw new System.Exception("spike shaders not found");
            var meshMat = GetOrCreateMat("Assets/CropSim/Spikes/SpikePointsMesh.mat", meshShader);
            var bufMat = GetOrCreateMat("Assets/CropSim/Spikes/SpikePointsBuffer.mat", bufShader);

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var camGo = new GameObject("Main Camera") { tag = "MainCamera" };
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.02f, 0.02f, 0.05f);
            cam.transform.position = new Vector3(0, 0, -4);
            camGo.AddComponent<UnityEngine.Rendering.Universal.UniversalAdditionalCameraData>();
            var go = new GameObject("NativeSpikeRunner");
            var r = go.AddComponent<NativeSpikeRunner>();
            r.meshMaterial = meshMat;
            r.bufferMaterial = bufMat;
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.SaveAssets();
        }

        static Material GetOrCreateMat(string path, Shader s)
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m == null) { m = new Material(s); AssetDatabase.CreateAsset(m, path); }
            else m.shader = s;
            return m;
        }
    }
}