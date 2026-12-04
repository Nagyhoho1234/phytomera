using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using Unity.Collections;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Debug = UnityEngine.Debug;

namespace CropSim.Runtime
{
    /// <summary>Off-screen render requests, bounded async readbacks and ffmpeg stdin. Never screen capture.</summary>
    public sealed class GrowthRecorder : MonoBehaviour
    {
        bool _recording;
        public IEnumerator Capture(string output, int frames, int fps, Action<bool> completed, bool lesson = false)
        {
            if (_recording) { completed?.Invoke(false); yield break; }
            var controller = GetComponent<SimulationController>();
            if (controller == null || controller.IsBusy || controller.Report == null || (lesson ? controller.LessonFrameCount < 2 : controller.Timeline.Days.Count == 0) || frames < 2 || fps <= 0) { completed?.Invoke(false); yield break; }
            var gpu = GpuGate.Inspect(null);
            if (gpu.Software) { Debug.LogError("[Capture] Hardware GPU required: " + gpu.Reason); completed?.Invoke(false); yield break; }
            _recording = true; controller.Recording = true;
            if (lesson) controller.BeginLessonCapture(); else { controller.SetCaptureView(true); controller.Timeline.Playing = false; }
            int width = 1280, height = 720;
            // Order: CROPSIM_FFMPEG, the ffmpeg folder shipped beside the player, then the developer copy.
            string ffmpeg = Environment.GetEnvironmentVariable("CROPSIM_FFMPEG");
            string bundled = Path.Combine(Application.dataPath, "..", "ffmpeg", "ffmpeg.exe");
            if (string.IsNullOrEmpty(ffmpeg)) ffmpeg = File.Exists(bundled) ? bundled : @"E:\tools\ffmpeg-lgpl\ffmpeg-n8.1.4-win64-lgpl-shared-8.1\bin\ffmpeg.exe";
            if (!File.Exists(ffmpeg)) { Debug.LogError("[Capture] Set CROPSIM_FFMPEG to the compatible LGPL ffmpeg executable."); _recording = false; controller.Recording = false; if (lesson) controller.EndLessonCapture(controller.ComparisonIndex); else controller.SetCaptureView(false); completed?.Invoke(false); yield break; }
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(output)));
            string forced = Environment.GetEnvironmentVariable("CROPSIM_ENCODER"); string encoder = !string.IsNullOrEmpty(forced) ? forced : (GpuGate.ProbeNvenc(ffmpeg, "h264_nvenc") ? "h264_nvenc" : "h264_mf");
            string arguments = "-hide_banner -loglevel warning -y -f rawvideo -pixel_format rgba -video_size " + width + "x" + height + " -framerate " + fps + " -i pipe:0 -vf vflip -an -c:v " + encoder + " -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -frames:v " + frames + " \"" + output + "\"";
            var clock = Stopwatch.StartNew(); FfmpegSink sink = null;
            var target = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { name = "Off-screen growth capture" }; target.Create();
            var all = new List<Slot>(); var available = new Queue<Slot>(); var pending = new Queue<Slot>();
            for (int i = 0; i < 6; i++) { var s = new Slot { Data = new NativeArray<byte>(width * height * 4, Allocator.Persistent, NativeArrayOptions.UninitializedMemory) }; all.Add(s); available.Enqueue(s); }
            bool success = false; int written = 0; int initial = lesson ? controller.ComparisonIndex : controller.Timeline.Index;
            try
            {
                try { sink = new FfmpegSink(ffmpeg, arguments, clock); }
                catch (Exception e) { Debug.LogError("[Capture] ffmpeg startup failed: " + e); }
                if (sink != null)
                {
                    int submitted = 0; bool failed = false;
                    while ((submitted < frames || pending.Count != 0) && !failed)
                    {
                        while (sink.Free.TryDequeue(out var free)) { available.Enqueue(free); written++; }
                        while (pending.Count != 0 && pending.Peek().Request.done)
                        {
                            var ready = pending.Dequeue();
                            if (ready.Request.hasError) { failed = true; Debug.LogError("[Capture] GPU readback failed at frame " + ready.Frame); break; }
                            sink.Enqueue(ready);
                        }
                        if (sink.Failed) { failed = true; Debug.LogError("[Capture] Encoder pipe failed: " + sink.FailMessage); }
                        if (!failed && submitted < frames && available.Count != 0)
                        {
                            int count = lesson ? controller.LessonFrameCount : controller.Timeline.Days.Count;
                            int index = (int)Math.Round((double)submitted * (count - 1) / (frames - 1));
                            if (lesson) controller.ShowLessonFrame(index); else controller.ShowIndex(index); var slot = available.Dequeue(); slot.Frame = submitted;
                            var request = new UniversalRenderPipeline.SingleCameraRequest { destination = target };
                            if (!RenderPipeline.SupportsRenderRequest(controller.PlantCamera, request)) { failed = true; Debug.LogError("[Capture] URP camera render requests unavailable."); }
                            else
                            {
                                RenderPipeline.SubmitRenderRequest(controller.PlantCamera, request);
                                var data = slot.Data; slot.Request = AsyncGPUReadback.RequestIntoNativeArray(ref data, target, 0); pending.Enqueue(slot); submitted++;
                            }
                        }
                        yield return null;
                    }
                    if (!failed) { int code = sink.Finish(); success = code == 0 && !sink.Failed && sink.Written == frames; written = sink.Written; }
                }
            }
            finally
            {
                foreach (var slot in pending) if (!slot.Request.done) slot.Request.WaitForCompletion();
                sink?.Dispose(); foreach (var slot in all) if (slot.Data.IsCreated) slot.Data.Dispose();
                target.Release(); Destroy(target); _recording = false; controller.Recording = false;
                if (lesson) controller.EndLessonCapture(initial); else { controller.ShowIndex(initial); controller.SetCaptureView(false); }
            }
            string digest = "";
            if (success) using (var hash = SHA256.Create()) using (var file = File.OpenRead(output)) digest = BitConverter.ToString(hash.ComputeHash(file)).Replace("-", "").ToLowerInvariant();
            File.WriteAllText(output + ".manifest.json", new JObject { ["ok"] = success, ["frames"] = written, ["requested_frames"] = frames, ["fps"] = fps, ["width"] = width, ["height"] = height, ["encoder"] = encoder, ["adapter"] = gpu.Name, ["sha256"] = digest, ["crop"] = controller.Report.Crop, ["simulation_last_day"] = controller.Report.Days.Last().Day, ["lifecycle"] = controller.Report.Lifecycle, ["source"] = "offscreen_camera_rendertexture_async_readback", ["lesson"] = lesson ? controller.ActiveLesson?.Id : null }.ToString());
            Debug.Log("[Capture] result=" + success + " frames=" + written + " crop_end_day=" + controller.Report.Days.Last().Day);
            completed?.Invoke(success);
        }
    }
}
