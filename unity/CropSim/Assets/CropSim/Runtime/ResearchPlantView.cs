using System;
using CropSim.Core;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UIElements;
using Object = UnityEngine.Object;

namespace CropSim.Runtime
{
    internal sealed class ResearchPlantView : IDisposable
    {
        // This unnamed layer is unused by the application. The mesh renderer is enabled only during
        // the synchronous off-screen request, so the baseline camera never sees the Research mesh.
        const int Layer = 31;
        const float DefaultYaw = 33;
        const float DefaultPitch = 18;

        readonly VisualElement _viewport;
        readonly Image _image;
        readonly Label _legend;
        readonly Label _status;
        readonly Button _reset;
        readonly IVisualElementScheduledItem _scheduled;
        readonly ResearchPlantViewMesh _builder = new ResearchPlantViewMesh();

        GameObject _stage;
        Camera _camera;
        MeshRenderer _renderer;
        Mesh _mesh;
        Material _material;
        RenderTexture _target;
        ResearchDay _day;
        ResearchRunMetadata _metadata;
        bool _dirty;
        bool _renderedRun;
        bool _hasFitBounds;
        Bounds _fitBounds;
        float _yaw = DefaultYaw;
        float _pitch = DefaultPitch;
        float _zoom = 1;
        int _pointer = -1;
        Vector3 _pointerPosition;

        internal ResearchPlantView(VisualElement viewport)
        {
            _viewport = viewport ?? throw new ArgumentNullException(nameof(viewport));
            _image = new Image { name = "research-plant-image", scaleMode = ScaleMode.StretchToFill };
            Fill(_image);
            _image.tooltip = "Drag to rotate. Scroll to zoom. Double-click to reset.";
            _legend = new Label("Planar leaves · Fruit size illustrates dry mass · Trusses and roots illustrated") { name = "research-plant-legend",
                pickingMode = PickingMode.Ignore };
            _legend.style.position = Position.Absolute;
            _legend.style.bottom = 12;
            _legend.style.left = 14;
            _legend.style.right = 14;
            _legend.style.color = (Color)new Color32(199, 224, 211, 255);
            _legend.style.whiteSpace = WhiteSpace.Normal;
            _status = new Label { name = "research-plant-status", pickingMode = PickingMode.Ignore };
            Fill(_status);
            _status.style.unityTextAlign = TextAnchor.MiddleCenter;
            _status.style.whiteSpace = WhiteSpace.Normal;
            _status.style.color = (Color)new Color32(199, 224, 211, 255);
            _reset = new Button(ResetView) { name = "research-plant-reset", text = "Reset view" };
            _reset.style.position = Position.Absolute;
            _reset.style.top = 12;
            _reset.style.right = 12;

            _viewport.Add(_image);
            _viewport.Add(_legend);
            _viewport.Add(_status);
            _viewport.Add(_reset);
            Show(false, null);
            _viewport.RegisterCallback<GeometryChangedEvent>(OnResize);
            _image.RegisterCallback<PointerDownEvent>(OnDown);
            _image.RegisterCallback<PointerMoveEvent>(OnMove);
            _image.RegisterCallback<PointerUpEvent>(OnUp);
            _image.RegisterCallback<PointerCaptureOutEvent>(OnCaptureOut);
            _image.RegisterCallback<WheelEvent>(OnWheel);

            _scheduled = _viewport.schedule.Execute(RenderIfNeeded).Every(16);
        }

        static void Fill(VisualElement item)
        {
            item.style.position = Position.Absolute;
            item.style.top = item.style.bottom = item.style.left = item.style.right = 0;
        }

        void Show(bool plant, string message)
        {
            _image.style.display = _legend.style.display = _reset.style.display = plant ? DisplayStyle.Flex : DisplayStyle.None;
            _status.text = message ?? string.Empty;
            _status.style.display = message == null ? DisplayStyle.None : DisplayStyle.Flex;
        }

        internal void SetDay(ResearchDay day, ResearchRunMetadata metadata)
        {
            if (ReferenceEquals(day, _day) && ReferenceEquals(metadata, _metadata)) return;
            bool newRun = !ReferenceEquals(metadata, _metadata);
            _day = day;
            _metadata = metadata;
            if (newRun)
            {
                _hasFitBounds = false;
                _renderedRun = false;
            }
            if (day == null)
            {
                Clear(null);
                return;
            }

            if (!ResearchGeometry.Supports(metadata))
            {
                Clear("This run has no supported geometry convention.");
                return;
            }

            var geometry = ResearchGeometry.Create(day, metadata);
            if (geometry == null)
            {
                Clear("This day has incomplete committed geometry dimensions.");
                return;
            }

            if (_stage == null && !CreateStage())
            {
                Show(false, "Research plant rendering is unavailable.");
                return;
            }

            _builder.Write(_mesh, geometry);
            if (_mesh.vertexCount == 0 || !float.IsFinite(_mesh.bounds.size.sqrMagnitude))
            {
                Clear("This day has no displayable plant geometry.");
                return;
            }

            Show(true, null);
            if (newRun || !_hasFitBounds)
                ResetView();
            else
                _fitBounds.Encapsulate(_mesh.bounds);
            _dirty = true;
        }

        bool CreateStage()
        {
            // The production scene references this shader through its PlantVertex material.
            var shader = Shader.Find("CropSim/PlantVertex");
            if (shader == null || !shader.isSupported) return false;

            _stage = new GameObject("Research plant preview") { hideFlags = HideFlags.HideAndDontSave, layer = Layer };
            _stage.SetActive(false);
            _material = new Material(shader) { hideFlags = HideFlags.HideAndDontSave };
            _mesh = new Mesh { name = "Committed Research plant meshes", hideFlags = HideFlags.HideAndDontSave };
            _mesh.MarkDynamic();
            _stage.AddComponent<MeshFilter>().sharedMesh = _mesh;
            _renderer = _stage.AddComponent<MeshRenderer>();
            _renderer.enabled = false;
            _renderer.sharedMaterial = _material;
            _renderer.shadowCastingMode = ShadowCastingMode.Off;
            _renderer.receiveShadows = false;
            var rig = new GameObject("Research preview camera") { hideFlags = HideFlags.HideAndDontSave };
            rig.transform.SetParent(_stage.transform, false);
            _camera = rig.AddComponent<Camera>();
            _camera.enabled = false;
            _camera.cullingMask = 1 << Layer;
            _camera.clearFlags = CameraClearFlags.SolidColor;
            _camera.backgroundColor = new Color32(23, 43, 48, 255);
            _camera.orthographic = true;
            _camera.allowHDR = false;
            _camera.allowMSAA = false;
            _camera.GetUniversalAdditionalCameraData().renderPostProcessing = false;
            _stage.SetActive(true);
            return true;
        }

        void RenderIfNeeded()
        {
            if (!_dirty || !_viewport.visible || _image.resolvedStyle.display == DisplayStyle.None) return;
            var rect = _viewport.contentRect;
            if (!(rect.width >= 2 && rect.height >= 2)) return;

            float density = _viewport.scaledPixelsPerPoint;
            float limit = Mathf.Min(1, 2048 / (Mathf.Max(rect.width, rect.height) * density));
            int width = Mathf.Max(2, Mathf.RoundToInt(rect.width * density * limit));
            int height = Mathf.Max(2, Mathf.RoundToInt(rect.height * density * limit));
            if (_target == null || width != _target.width || height != _target.height)
            {
                ReleaseTarget();
                _target = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB)
                {
                    name = "Research plant off-screen viewport",
                    hideFlags = HideFlags.HideAndDontSave
                };
                if (!_target.Create())
                {
                    RenderUnavailable();
                    return;
                }
            }

            FitCamera((float)width / height);
            var request = new UniversalRenderPipeline.SingleCameraRequest { destination = _target };
            if (!RenderPipeline.SupportsRenderRequest(_camera, request))
            {
                RenderUnavailable();
                return;
            }

            _dirty = false;
            _renderer.enabled = true;
            try
            {
                RenderPipeline.SubmitRenderRequest(_camera, request);
                _image.image = _target;
                if (!_renderedRun)
                {
                    _renderedRun = true;
                    Debug.Log($"[ResearchGeometry] Off-screen viewport rendered DAT {_day.Day} at {width}x{height} on {SystemInfo.graphicsDeviceName}.");
                }
            }
            finally
            {
                _renderer.enabled = false;
            }
        }

        void FitCamera(float aspect)
        {
            var bounds = _fitBounds;
            float radius = Mathf.Max(bounds.extents.magnitude, 0.001f);
            var rotation = Quaternion.Euler(_pitch, _yaw, 0);
            _camera.transform.SetPositionAndRotation(bounds.center - rotation * Vector3.forward * (radius * 3), rotation);
            _camera.nearClipPlane = radius * 0.25f;
            _camera.farClipPlane = radius * 6;
            _camera.aspect = aspect;
            // Project the whole bounding box onto camera axes and fit both dimensions after resize.
            var right = rotation * Vector3.right;
            var up = rotation * Vector3.up;
            float horizontal = ProjectionExtent(bounds.extents, right) / aspect;
            float vertical = ProjectionExtent(bounds.extents, up);
            _camera.orthographicSize = Mathf.Max(horizontal, vertical, 0.001f) * 1.14f / _zoom;
        }

        static float ProjectionExtent(Vector3 extents, Vector3 axis) =>
            extents.x * Mathf.Abs(axis.x) + extents.y * Mathf.Abs(axis.y) + extents.z * Mathf.Abs(axis.z);

        void RenderUnavailable() => Clear("Research plant rendering is unavailable.");

        void Clear(string message)
        {
            _dirty = false;
            ReleaseTarget();
            Show(false, message);
        }

        internal void ResetView()
        {
            _yaw = DefaultYaw;
            _pitch = DefaultPitch;
            _zoom = 1;
            if (_day != null && _mesh != null && _mesh.vertexCount > 0)
            {
                _fitBounds = _mesh.bounds;
                _hasFitBounds = true;
                _dirty = true;
            }
        }

        void OnResize(GeometryChangedEvent evt)
        {
            if (evt.newRect.size != evt.oldRect.size && _day != null && _mesh != null) _dirty = true;
        }

        void OnDown(PointerDownEvent evt)
        {
            if (evt.button != 0 || _pointer >= 0) return;
            _pointer = evt.pointerId;
            _pointerPosition = evt.position;
            _image.CapturePointer(evt.pointerId);
            if (evt.clickCount == 2) ResetView();
            evt.StopPropagation();
        }

        void OnMove(PointerMoveEvent evt)
        {
            if (evt.pointerId != _pointer) return;
            var delta = evt.position - _pointerPosition;
            _pointerPosition = evt.position;
            _yaw = Mathf.Repeat(_yaw - delta.x * 0.4f, 360);
            _pitch = Mathf.Clamp(_pitch + delta.y * 0.4f, -80, 80);
            _dirty = true;
            evt.StopPropagation();
        }

        void OnUp(PointerUpEvent evt)
        {
            if (evt.pointerId != _pointer || evt.button != 0) return;
            _image.ReleasePointer(evt.pointerId);
            _pointer = -1;
            evt.StopPropagation();
        }

        void OnCaptureOut(PointerCaptureOutEvent evt)
        {
            if (evt.pointerId == _pointer) _pointer = -1;
        }

        void OnWheel(WheelEvent evt)
        {
            _zoom = Mathf.Clamp(_zoom * Mathf.Exp(-evt.delta.y * 0.025f), 0.5f, 5);
            _dirty = true;
            evt.StopPropagation();
        }

        void ReleaseTarget()
        {
            _image.image = null;
            if (_target == null) return;
            _target.Release();
            Object.Destroy(_target);
            _target = null;
        }

        public void Dispose()
        {
            _scheduled.Pause();
            if (_pointer >= 0) _image.ReleasePointer(_pointer);
            _viewport.UnregisterCallback<GeometryChangedEvent>(OnResize);
            ReleaseTarget();
            _image.RemoveFromHierarchy();
            _legend.RemoveFromHierarchy();
            _status.RemoveFromHierarchy();
            _reset.RemoveFromHierarchy();
            if (_stage != null) Object.Destroy(_stage);
            if (_mesh != null) Object.Destroy(_mesh);
            if (_material != null) Object.Destroy(_material);
        }
    }
}
