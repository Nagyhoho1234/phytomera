using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.RenderGraphModule;
using UnityEngine.Rendering.Universal;

namespace PcSpike
{
    /// <summary>Eye-dome lighting (as in CloudCompare and Potree) as a Render Graph pass reading the depth texture.</summary>
    public class EdlFeature : ScriptableRendererFeature
    {
        public static bool Enabled = true;
        public static float Radius = 1.5f;
        public static float Strength = 120f;

        Material _mat;
        EdlPass _pass;

        public override void Create()
        {
            var sh = Resources.Load<Shader>("PcEdl");
            _mat = sh != null ? CoreUtils.CreateEngineMaterial(sh) : null;
            _pass = new EdlPass(_mat) { renderPassEvent = RenderPassEvent.AfterRenderingTransparents };
        }

        public override void AddRenderPasses(ScriptableRenderer renderer, ref RenderingData renderingData)
        {
            if (!Enabled || _mat == null) return;
            if (renderingData.cameraData.cameraType != CameraType.Game) return;
            _pass.ConfigureInput(ScriptableRenderPassInput.Depth | ScriptableRenderPassInput.Color);
            renderer.EnqueuePass(_pass);
        }

        protected override void Dispose(bool disposing) { CoreUtils.Destroy(_mat); }

        class EdlPass : ScriptableRenderPass
        {
            readonly Material _mat;
            public EdlPass(Material m) { _mat = m; profilingSampler = new ProfilingSampler("EDL"); }

            class PassData { public TextureHandle src; public Material mat; }

            public override void RecordRenderGraph(RenderGraph renderGraph, ContextContainer frameData)
            {
                var res = frameData.Get<UniversalResourceData>();
                if (res.isActiveTargetBackBuffer) return;
                TextureHandle src = res.activeColorTexture;
                TextureHandle depth = res.cameraDepthTexture;
                if (!src.IsValid() || !depth.IsValid()) return;

                var desc = renderGraph.GetTextureDesc(src);
                desc.name = "EDL_Temp";
                desc.clearBuffer = false;
                desc.msaaSamples = MSAASamples.None;
                TextureHandle tmp = renderGraph.CreateTexture(desc);

                using (var b = renderGraph.AddRasterRenderPass<PassData>("EDL shade", out var d))
                {
                    d.src = src; d.mat = _mat;
                    b.UseTexture(src);
                    b.UseTexture(depth);
                    b.SetRenderAttachment(tmp, 0);
                    b.SetRenderFunc((PassData data, RasterGraphContext ctx) =>
                    {
                        data.mat.SetFloat("_EdlRadius", Radius);
                        data.mat.SetFloat("_EdlStrength", Strength);
                        Blitter.BlitTexture(ctx.cmd, data.src, new Vector4(1, 1, 0, 0), data.mat, 0);
                    });
                }
                using (var b = renderGraph.AddRasterRenderPass<PassData>("EDL copy back", out var d))
                {
                    d.src = tmp;
                    b.UseTexture(tmp);
                    b.SetRenderAttachment(src, 0);
                    b.SetRenderFunc((PassData data, RasterGraphContext ctx) =>
                    {
                        Blitter.BlitTexture(ctx.cmd, data.src, new Vector4(1, 1, 0, 0), 0, false);
                    });
                }
            }
        }
    }
}
