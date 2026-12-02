using System;
using System.Collections;
using System.IO;
using UnityEngine;
using UnityEngine.UIElements;

namespace RecSpike
{
    /// <summary>UI Toolkit panel rendered into a RenderTexture (PanelSettings.targetTexture), no screen involved.</summary>
    public static class ChartCheck
    {
        public static readonly Color32 Background = new Color32(20, 24, 36, 255);

        public static IEnumerator Run(MonoBehaviour host, string outPath, Action<string> result)
        {
            const int W = 800, H = 400;
            var rt = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Default) { name = "ChartRT" };
            rt.Create();

            var ps = Resources.Load<PanelSettings>("RecChartPanel");
            if (ps == null) ps = ScriptableObject.CreateInstance<PanelSettings>();
            ps = UnityEngine.Object.Instantiate(ps);
            ps.targetTexture = rt;
            ps.clearColor = true;
            ps.colorClearValue = (Color)Background;
            ps.scaleMode = PanelScaleMode.ConstantPixelSize;
            ps.scale = 1f;

            var go = new GameObject("ChartDoc");
            var doc = go.AddComponent<UIDocument>();
            doc.panelSettings = ps;
            yield return null;

            var root = doc.rootVisualElement;
            if (root == null) { result("FAIL rootVisualElement null"); yield break; }
            var ve = new VisualElement();
            ve.style.position = Position.Absolute;
            ve.style.left = 0; ve.style.top = 0; ve.style.right = 0; ve.style.bottom = 0;
            ve.generateVisualContent += ctx =>
            {
                var p = ctx.painter2D;
                float w = ve.contentRect.width, h = ve.contentRect.height;
                if (w <= 0 || h <= 0) { w = W; h = H; }
                float m = 30f;
                p.lineWidth = 1f;
                p.strokeColor = new Color(0.35f, 0.4f, 0.5f, 1f);
                for (int i = 0; i <= 8; i++)
                {
                    float x = m + (w - 2 * m) * i / 8f;
                    p.BeginPath(); p.MoveTo(new Vector2(x, m)); p.LineTo(new Vector2(x, h - m)); p.Stroke();
                }
                for (int i = 0; i <= 4; i++)
                {
                    float y = m + (h - 2 * m) * i / 4f;
                    p.BeginPath(); p.MoveTo(new Vector2(m, y)); p.LineTo(new Vector2(w - m, y)); p.Stroke();
                }
                p.lineWidth = 3f;
                p.strokeColor = new Color(0.2f, 0.9f, 1f, 1f);
                p.lineJoin = LineJoin.Round;
                p.BeginPath();
                const int N = 200;
                for (int i = 0; i <= N; i++)
                {
                    float t = i / (float)N;
                    var pt = new Vector2(m + (w - 2 * m) * t, h * 0.5f - Mathf.Sin(t * Mathf.PI * 4f) * (h * 0.5f - m - 10f));
                    if (i == 0) p.MoveTo(pt); else p.LineTo(pt);
                }
                p.Stroke();
            };
            root.Add(ve);
            ve.MarkDirtyRepaint();
            for (int i = 0; i < 3; i++) { yield return null; ve.MarkDirtyRepaint(); }
            yield return null;

            var prev = RenderTexture.active;
            RenderTexture.active = rt;
            var tex = new Texture2D(W, H, TextureFormat.RGBA32, false);
            tex.ReadPixels(new Rect(0, 0, W, H), 0, 0);
            tex.Apply();
            RenderTexture.active = prev;

            var px = tex.GetPixels32();
            int nonBg = 0;
            // The clear colour passes through the sRGB render target, so take the real background from the corner pixel.
            var bg = px[0];
            Debug.Log("[RecSpike] chart background pixel (corner) = " + bg.r + "," + bg.g + "," + bg.b);
            foreach (var c in px)
                if (Mathf.Abs(c.r - bg.r) + Mathf.Abs(c.g - bg.g) + Mathf.Abs(c.b - bg.b) > 12) nonBg++;
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outPath)));
            File.WriteAllBytes(outPath, tex.EncodeToPNG());
            result((nonBg > 500 ? "OK" : "FAIL") + " nonBackgroundPixels=" + nonBg + " of " + (W * H) + " file=" + outPath);
            UnityEngine.Object.Destroy(go);
        }
    }
}
