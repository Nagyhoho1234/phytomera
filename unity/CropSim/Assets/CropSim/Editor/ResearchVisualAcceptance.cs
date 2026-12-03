using System;
using System.Collections;
using System.IO;
using System.Linq;
using CropSim.Runtime;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UIElements;
using Object = UnityEngine.Object;

namespace CropSim.Editor
{
    // Runs the shipped scene in Play Mode and reads only dedicated render targets.
    public static partial class ResearchVisualAcceptance
    {
        const string RunKey = "CropSim.ResearchVisualAcceptance";
        const string PanelAsset = "Assets/CropSim/Settings/RuntimePanel.asset";

        [Serializable]
        sealed class Control
        {
            public string name, text;
            public Rect bounds;
            public Color textColor, backgroundColor, borderColor;
            public float borderWidth;
            public bool enabled, focused;
        }

        [Serializable]
        sealed class Frame
        {
            public string adapter;
            public int width, height, vertices;
            public Rect panel, viewport;
            public Vector3 minimum, maximum, cameraPosition;
            public float cameraSize;
            public Control[] controls;
        }

        public static void Run()
        {
            if (!Application.isBatchMode)
                throw new InvalidOperationException("Run the visual acceptance in batch mode.");
            var gpu = GpuGate.Inspect(null);
            Require(!gpu.Software && SystemInfo.supportsAsyncGPUReadback, "A hardware graphics adapter with GPU readback is required.");
            string output = SimulationController.Arg("-visualOutput");
            Require(!string.IsNullOrEmpty(output), "Pass -visualOutput with an isolated output directory.");
            Directory.CreateDirectory(output);
            EditorSceneManager.OpenScene(ProductionSetup.MainScene);
            SessionState.SetString(RunKey, Path.GetFullPath(output));
            EditorApplication.EnterPlaymode();
        }

        [InitializeOnLoadMethod]
        static void Resume()
        {
            string output = SessionState.GetString(RunKey, "");
            if (string.IsNullOrEmpty(output)) return;
            EditorApplication.playModeStateChanged += state =>
            {
                if (state != PlayModeStateChange.EnteredPlayMode) return;
                SessionState.EraseString(RunKey);
                var routine = Capture(output);
                EditorApplication.CallbackFunction update = null;
                update = () =>
                {
                    try
                    {
                        if (routine.MoveNext()) return;
                        (routine as IDisposable)?.Dispose();
                        EditorApplication.update -= update;
                        EditorApplication.Exit(0);
                    }
                    catch (Exception error)
                    {
                        (routine as IDisposable)?.Dispose();
                        EditorApplication.update -= update;
                        Debug.LogException(error);
                        EditorApplication.Exit(1);
                    }
                };
                EditorApplication.update += update;
            };
        }

        static IEnumerator Capture(string output)
        {
            yield return null;
            var controller = Object.FindFirstObjectByType<SimulationController>();
            Require(controller != null, "Production SimulationController was not created.");
            var document = controller.GetComponent<UIDocument>();
            Require(document != null, "Production UIDocument was not created.");
            var settings = Object.Instantiate(AssetDatabase.LoadAssetAtPath<PanelSettings>(PanelAsset));
            settings.clearColor = true;
            var sizes = new[] { new Vector2Int(1280, 720), new Vector2Int(1920, 1080), new Vector2Int(960, 720) };
            for (int index = 0; index <= sizes.Length; ++index)
            {
                bool removal = index == sizes.Length;
                Vector2Int size = removal ? sizes[0] : sizes[index];
                using var surface = new Surface(size);
                settings.targetTexture = surface.Texture;
                document.panelSettings = settings;
                var root = document.rootVisualElement;
                var open = root.Q<Button>("open-research");
                Require(open != null, "The Research navigation button was not found.");
                var deadline = Time.realtimeSinceStartup + 30;
                if (root.Q("research-panel")?.resolvedStyle.display != DisplayStyle.Flex)
                    Submit(open);
                var viewer = root.Q("research-panel");
                Require(viewer != null, "Research navigation did not create its panel.");
                var viewport = viewer.Q("research-viewport");
                Require(viewport != null, "Research viewport was not found.");

                string prefix = size.x + "x" + size.y;
                if (index == 0)
                {
                    var demo = viewer.Q<Button>("research-load-example");
                    Require(demo != null && demo.enabledInHierarchy, "The built-in example action is unavailable.");
                    while (!Ready(root, viewport) && Time.realtimeSinceStartup < deadline) yield return null;
                    Save(output, prefix + "-welcome", surface.Texture, root, viewer, viewport, null);
                    demo.Focus();
                    float focusUntil = Time.realtimeSinceStartup + 0.25f;
                    while (Time.realtimeSinceStartup < focusUntil) yield return null;
                    Require(demo.focusController.focusedElement == demo, "The example button did not receive focus.");
                    Save(output, prefix + "-focused", surface.Texture, root, viewer, viewport, null);
                    Submit(demo);
                }

                var day = viewer.Q<SliderInt>("research-day");
                deadline = Time.realtimeSinceStartup + 60;
                while ((day == null || day.highValue != 80) && Time.realtimeSinceStartup < deadline)
                {
                    yield return null;
                    day = viewer.Q<SliderInt>("research-day");
                }
                Require(day != null && day.highValue == 80, "Built-in example did not load a committed DAT 80: " +
                    viewer.Q<Label>("research-status")?.text);
                if (index == 0)
                    foreach (int dat in new[] { 0, 27, 28, 80, 27 })
                    {
                        day.value = dat;
                        var image = viewer.Q<Image>("research-plant-image");
                        deadline = Time.realtimeSinceStartup + 20;
                        while ((image?.image is not RenderTexture || !Ready(root, viewport)) &&
                               Time.realtimeSinceStartup < deadline)
                        {
                            yield return null;
                            image = viewer.Q<Image>("research-plant-image");
                        }
                        float renderUntil = Time.realtimeSinceStartup + 0.25f;
                        while (Time.realtimeSinceStartup < renderUntil) yield return null;
                        Require(image?.image is RenderTexture, "No rendered plant at " + dat + ": " +
                            viewer.Q<Label>("research-plant-status")?.text);
                        string name = prefix + "-dat" + dat + (dat == 27 && File.Exists(Path.Combine(output, prefix + "-dat27.png")) ? "-reverse" : "");
                        Save(output, name, surface.Texture, root, viewer, viewport, image);
                        if (dat == 80)
                        {
                            var camera = PreviewCamera();
                            Quaternion rotation = camera.transform.rotation;
                            float originalSize = camera.orthographicSize;
                            OrbitAndZoom(image);
                            renderUntil = Time.realtimeSinceStartup + 0.25f;
                            while (Time.realtimeSinceStartup < renderUntil) yield return null;
                            Require(Quaternion.Angle(rotation, camera.transform.rotation) > 3, "Plant drag did not orbit.");
                            Require(camera.orthographicSize > originalSize * 1.15f, "Wheel did not zoom out.");
                            Save(output, name + "-orbit-zoom", surface.Texture, root, viewer, viewport, image);
                            Submit(viewer.Q<Button>("research-plant-reset"));
                            renderUntil = Time.realtimeSinceStartup + 0.25f;
                            while (Time.realtimeSinceStartup < renderUntil) yield return null;
                            Require(Quaternion.Angle(rotation, camera.transform.rotation) < 0.1f &&
                                    Mathf.Abs(camera.orthographicSize - originalSize) < 0.0001f, "Reset did not restore framing.");
                        }
                    }
                else if (removal)
                {
                    string path = SimulationController.Arg("-visualRemoval");
                    Require(File.Exists(path), "Pass the retained load case with -visualRemoval.");
                    var imports = viewer.Q<Foldout>("research-import-settings");
                    imports.value = true;
                    viewer.Q<TextField>("research-path-B").value = path;
                    var loadB = viewer.Query<Button>().ToList().Single(button => button.text == "Load run B");
                    Submit(loadB);
                    var menu = viewer.Q<DropdownField>("research-view");
                    deadline = Time.realtimeSinceStartup + 60;
                    while (!menu.choices.Contains("Run B") && Time.realtimeSinceStartup < deadline) yield return null;
                    Require(menu.choices.Contains("Run B"), "Run B did not load from the retained native record.");
                    menu.value = "Run B";
                    imports.value = false;
                    foreach (int dat in new[] { 27, 28, 80 })
                    {
                        day.value = dat;
                        float until = Time.realtimeSinceStartup + 0.25f;
                        while (Time.realtimeSinceStartup < until) yield return null;
                        Save(output, prefix + "-load-dat" + dat, surface.Texture, root, viewer, viewport,
                            viewer.Q<Image>("research-plant-image"));
                    }
                }
                else
                {
                    day.value = 80;
                    float renderUntil = Time.realtimeSinceStartup + 0.25f;
                    while (Time.realtimeSinceStartup < renderUntil) yield return null;
                    Save(output, prefix + "-dat80", surface.Texture, root, viewer, viewport, viewer.Q<Image>("research-plant-image"));
                }
                settings.targetTexture = null;
            }
            string executionFixtures = SimulationController.Arg("-visualExecutionFixtures");
            if (!string.IsNullOrEmpty(executionFixtures))
                foreach (var frame in ExerciseExecution(output, executionFixtures, document, settings))
                    yield return frame;
            string workflowFixtures = SimulationController.Arg("-researchWorkflowFixtures");
            if (!string.IsNullOrEmpty(workflowFixtures))
            {
                using var journey = ResearchWorkflowAcceptanceProbe.Exercise("journey", controller.OutputDirectory,
                    workflowFixtures, requireBundledStartup: false);
                while (journey.MoveNext()) yield return journey.Current;
            }
            Object.Destroy(settings);
        }

        static Camera PreviewCamera() => Resources.FindObjectsOfTypeAll<Camera>()
            .Single(c => c.gameObject.name == "Research preview camera");

        static bool Ready(VisualElement root, VisualElement viewport) =>
            root.worldBound.width > 0 && viewport.worldBound.width > 0 && viewport.worldBound.height > 0;

        static void Submit(Button button)
        {
            using var evt = NavigationSubmitEvent.GetPooled();
            evt.target = button;
            button.SendEvent(evt);
        }

        static void OrbitAndZoom(Image image)
        {
            Vector2 start = image.worldBound.center;
            Vector2 end = start + new Vector2(70, 18);
            using (var down = PointerDownEvent.GetPooled(new Event { type = EventType.MouseDown, mousePosition = start, button = 0 }))
            {
                down.target = image;
                image.SendEvent(down);
            }
            using (var move = PointerMoveEvent.GetPooled(new Event { type = EventType.MouseDrag, mousePosition = end, button = 0 }))
            {
                move.target = image;
                image.SendEvent(move);
            }
            using (var up = PointerUpEvent.GetPooled(new Event { type = EventType.MouseUp, mousePosition = end, button = 0 }))
            {
                up.target = image;
                image.SendEvent(up);
            }
            using var wheel = WheelEvent.GetPooled(new Event { type = EventType.ScrollWheel, mousePosition = start, delta = new Vector2(0, 20) });
            wheel.target = image;
            image.SendEvent(wheel);
        }

        static void Save(string output, string name, RenderTexture surface, VisualElement root, VisualElement viewer,
            VisualElement viewport, Image plant)
        {
            Require(Ready(root, viewport), "No resolved Research layout for " + name);
            Rect panelBounds = root.worldBound;
            Rect viewportBounds = viewport.worldBound;
            Require(panelBounds.Contains(viewportBounds.min) &&
                viewportBounds.xMax <= panelBounds.xMax + 1 && viewportBounds.yMax <= panelBounds.yMax + 1,
                "The plant viewport is outside the panel at " + name);
            var frame = new Frame
            {
                adapter = SystemInfo.graphicsDeviceName,
                width = surface.width,
                height = surface.height,
                panel = panelBounds,
                viewport = viewportBounds,
                controls = viewer.Query<Button>().ToList()
                    .Where(b => b.resolvedStyle.display == DisplayStyle.Flex && b.worldBound.width > 0 && b.worldBound.height > 0)
                    .Select(b => new Control
                    {
                        name = b.name, text = b.text, bounds = b.worldBound, enabled = b.enabledInHierarchy,
                        focused = b.focusController.focusedElement == b,
                        textColor = b.resolvedStyle.color, backgroundColor = b.resolvedStyle.backgroundColor,
                        borderColor = b.resolvedStyle.borderTopColor, borderWidth = b.resolvedStyle.borderTopWidth
                    }).ToArray()
            };
            if (plant != null)
            {
                Require(plant.image is RenderTexture, "Current plant view has no camera render target for " + name);
                var texture = (RenderTexture)plant.image;
                var camera = PreviewCamera();
                frame.cameraPosition = camera.transform.position;
                frame.cameraSize = camera.orthographic ? camera.orthographicSize : camera.fieldOfView;
                frame.minimum = new Vector3(float.PositiveInfinity, float.PositiveInfinity, float.PositiveInfinity);
                frame.maximum = new Vector3(float.NegativeInfinity, float.NegativeInfinity, float.NegativeInfinity);
                foreach (var filter in Resources.FindObjectsOfTypeAll<MeshFilter>()
                             .Where(m => m.gameObject.activeInHierarchy && m.sharedMesh != null &&
                                     (camera.cullingMask & (1 << m.gameObject.layer)) != 0))
                    foreach (Vector3 vertex in filter.sharedMesh.vertices)
                    {
                        Vector3 projected = camera.WorldToViewportPoint(filter.transform.TransformPoint(vertex));
                        Require(Finite(projected.x) && Finite(projected.y) && Finite(projected.z), "Nonfinite mesh vertex at " + name);
                        frame.minimum = Vector3.Min(frame.minimum, projected);
                        frame.maximum = Vector3.Max(frame.maximum, projected);
                        frame.vertices++;
                    }
                Require(frame.vertices > 0 && frame.minimum.z > 0 && frame.minimum.x >= 0 && frame.minimum.y >= 0 &&
                    frame.maximum.x <= 1 && frame.maximum.y <= 1, "The camera does not frame the whole plant for " + name +
                    $" (vertices {frame.vertices}, bounds {frame.minimum} to {frame.maximum})");
                SaveTarget(Path.Combine(output, name + "-plant.png"), texture);
            }
            SaveTarget(Path.Combine(output, name + ".png"), surface);
            File.WriteAllText(Path.Combine(output, name + ".json"), JsonUtility.ToJson(frame, true));
            Debug.Log("[ResearchVisualAcceptance] " + name);
        }

        static bool Finite(float value) => !float.IsInfinity(value) && !float.IsNaN(value);

        static void SaveTarget(string path, RenderTexture target)
        {
            var request = AsyncGPUReadback.Request(target, 0, TextureFormat.RGBA32);
            request.WaitForCompletion();
            Require(!request.hasError, "GPU readback failed for " + path);
            var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
            try
            {
                pixels.LoadRawTextureData(request.GetData<byte>());
                pixels.Apply(false);
                File.WriteAllBytes(path, ImageConversion.EncodeToPNG(pixels));
            }
            finally { Object.Destroy(pixels); }
        }

        static void Require(bool condition, string detail)
        {
            if (!condition) throw new InvalidOperationException(detail);
        }

        sealed class Surface : IDisposable
        {
            public Surface(Vector2Int size)
            {
                Texture = new RenderTexture(size.x, size.y, 24, RenderTextureFormat.ARGB32);
                Texture.Create();
            }

            public RenderTexture Texture { get; }

            public void Dispose()
            {
                Texture.Release();
                Object.Destroy(Texture);
            }
        }
    }
}
