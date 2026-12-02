using System;
using Unity.Collections;
using UnityEngine;
using UnityEngine.Rendering;

namespace CropSim.Runtime
{
    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)] public struct PcPoint { public UnityEngine.Vector3 pos; public uint packed; }
    public enum ColorMode { Intensity, Height, ReturnNumber, Label, Day }

    /// <summary>GraphicsBuffer-backed point cloud with procedural splats, compute decimation and indirect draw (design 7.5).</summary>
    public sealed class PointCloudRenderer : IDisposable
    {
        public float DayMax = 1;
        public int Count { get; private set; }
        public int VisibleBudget { get; private set; }
        public float SizePx = 2.5f;
        public float SizeWorld = 0.006f;
        public bool WorldSize;
        public ColorMode Mode = ColorMode.Height;
        public Vector2 HeightRange = new Vector2(0f, 1.1f);

        GraphicsBuffer _points, _extra, _visible, _args;
        readonly ComputeShader _cs;
        readonly Material _mat;
        readonly Texture2D _palette;
        readonly int kClear, kDecimate;
        bool _decimated;
        float _keep = 1f;
        uint _seed = 12345;

        public PointCloudRenderer(Shader splat, ComputeShader cs)
        {
            _cs = cs;
            _mat = new Material(splat) { name = "PcSplat(runtime)" };
            kClear = cs.FindKernel("ClearArgs");
            kDecimate = cs.FindKernel("Decimate");
            _palette = MakePalette();
            _args = new GraphicsBuffer(GraphicsBuffer.Target.IndirectArguments, 4, sizeof(uint));
        }

        static Texture2D MakePalette()
        {
            // 256 entries: viridis-like ramp for continuous modes; entries cls*16+8 are overridden with label colours.
            var t = new Texture2D(256, 1, TextureFormat.RGBA32, false, false) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[256];
            Color[] key = { new Color(0.267f, 0.005f, 0.329f), new Color(0.231f, 0.322f, 0.545f), new Color(0.128f, 0.567f, 0.551f), new Color(0.369f, 0.789f, 0.383f), new Color(0.993f, 0.906f, 0.144f) };
            for (int i = 0; i < 256; i++)
            {
                float f = i / 255f * (key.Length - 1);
                int a = Mathf.Min((int)f, key.Length - 2);
                px[i] = Color.Lerp(key[a], key[a + 1], f - a);
            }
            // Stable scientific classes from cs_lidar.h, not individual organ identifiers.
            Color[] lab = {
                new Color(.55f,.4f,.25f), new Color(.35f,.48f,.2f), new Color(.2f,.75f,.25f), new Color(.8f,.7f,.5f),
                new Color(1f,.9f,.2f), new Color(.95f,.2f,.15f), new Color(.65f,.4f,.2f), new Color(1f,.75f,.1f),
                new Color(.35f,.65f,.2f), new Color(.65f,.55f,.4f), new Color(.65f,.65f,.65f), new Color(.65f,.9f,.3f),
                new Color(.9f,.8f,.4f), new Color(.6f,.8f,.3f), new Color(1f,.95f,.5f), new Color(.4f,.25f,.15f)
            };
            for (int c = 0; c < lab.Length; c++) px[c * 16 + 8] = lab[c];
            t.SetPixels32(px);
            t.Apply(false, true);
            return t;
        }

        public void Upload(NativeArray<PcPoint> pts, NativeArray<uint> extra)
        {
            ReleaseData();
            Count = pts.Length;
            _points = new GraphicsBuffer(GraphicsBuffer.Target.Structured, Count, 16);
            _points.SetData(pts);
            _extra = new GraphicsBuffer(GraphicsBuffer.Target.Structured, Count, 4);
            _extra.SetData(extra);
            SetBudget(Count);
        }

        /// <summary>budget >= Count disables decimation (draw everything, no index indirection).</summary>
        public void SetBudget(int budget)
        {
            VisibleBudget = Mathf.Min(budget, Count);
            _decimated = budget < Count;
            _keep = Mathf.Clamp01((float)budget / Count);
            _visible?.Release(); _visible = null;
            if (_decimated)
            {
                int cap = (int)Math.Min((long)Count, (long)(budget * 1.1) + 4096);
                _visible = new GraphicsBuffer(GraphicsBuffer.Target.Structured, cap, 4);
                _cs.SetInt("_Capacity", cap);
            }
            else
            {
                _args.SetData(new uint[] { (uint)(6 * Count), 1, 0, 0 });
            }
        }

        public void Draw(Camera cam)
        {
            if (_points == null) return;
            if (_decimated)
            {
                _cs.SetBuffer(kClear, "_Args", _args);
                _cs.Dispatch(kClear, 1, 1, 1);
                _cs.SetBuffer(kDecimate, "_Args", _args);
                _cs.SetBuffer(kDecimate, "_Visible", _visible);
                _cs.SetInt("_Count", Count);
                _cs.SetFloat("_Keep", _keep);
                _cs.SetInt("_Seed", (int)_seed);
                int groups = (Count + 255) / 256;
                int gx = Mathf.Min(groups, 65535), gy = (groups + 65534) / 65535;
                _cs.Dispatch(kDecimate, gx, gy, 1);
                _mat.EnableKeyword("_USE_INDEX_LIST");
                _mat.SetBuffer("_Visible", _visible);
            }
            else _mat.DisableKeyword("_USE_INDEX_LIST");

            _mat.SetBuffer("_Points", _points);
            _mat.SetBuffer("_Extra", _extra);
            _mat.SetTexture("_Palette", _palette);
            _mat.SetFloat("_SizePx", SizePx);
            _mat.SetFloat("_SizeWorld", SizeWorld);
            _mat.SetVector("_HeightRange", HeightRange);
            _mat.SetFloat("_DayMax", DayMax);
            SetKeyword("_SIZE_WORLD", WorldSize);
            SetKeyword("_COLOR_INTENSITY", Mode == ColorMode.Intensity);
            SetKeyword("_COLOR_HEIGHT", Mode == ColorMode.Height);
            SetKeyword("_COLOR_RETURN", Mode == ColorMode.ReturnNumber);
            SetKeyword("_COLOR_LABEL", Mode == ColorMode.Label);
            SetKeyword("_COLOR_DAY", Mode == ColorMode.Day);

            var rp = new RenderParams(_mat)
            {
                camera = cam,
                worldBounds = new Bounds(Vector3.zero, new Vector3(1000, 1000, 1000)),
                layer = 0,
                receiveShadows = false,
                shadowCastingMode = ShadowCastingMode.Off,
            };
            Graphics.RenderPrimitivesIndirect(rp, MeshTopology.Triangles, _args, 1);
        }

        void SetKeyword(string k, bool on) { if (on) _mat.EnableKeyword(k); else _mat.DisableKeyword(k); }

        void ReleaseData()
        {
            _points?.Release(); _points = null;
            _extra?.Release(); _extra = null;
            _visible?.Release(); _visible = null;
        }

        public void Dispose()
        {
            ReleaseData();
            _args?.Release(); _args = null;
            if (_mat) UnityEngine.Object.Destroy(_mat);
            if (_palette) UnityEngine.Object.Destroy(_palette);
        }
    }
}
