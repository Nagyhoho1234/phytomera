using System;
using System.Diagnostics;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;
using Debug = UnityEngine.Debug;

namespace CropSim.Runtime
{
    public sealed class GpuInfo
    {
        public string Name, Version, Type, VendorName;
        public int VendorId, MemoryMb;
        public bool Software;
        public string Reason;
    }

    public static class GpuGate
    {
        /// <summary>Logs all graphics fields and decides whether the adapter is a software renderer.</summary>
        public static GpuInfo Inspect(string fakeName)
        {
            var g = new GpuInfo
            {
                Name = string.IsNullOrEmpty(fakeName) ? SystemInfo.graphicsDeviceName : fakeName,
                Version = SystemInfo.graphicsDeviceVersion,
                Type = SystemInfo.graphicsDeviceType.ToString(),
                VendorId = SystemInfo.graphicsDeviceVendorID,
                VendorName = SystemInfo.graphicsDeviceVendor,
                MemoryMb = SystemInfo.graphicsMemorySize,
            };
            Debug.Log("[RecSpike] graphicsDeviceName=" + g.Name);
            Debug.Log("[RecSpike] graphicsDeviceVendorID=0x" + g.VendorId.ToString("X"));
            Debug.Log("[RecSpike] graphicsDeviceVendor=" + g.VendorName);
            Debug.Log("[RecSpike] graphicsDeviceType=" + g.Type);
            Debug.Log("[RecSpike] graphicsMemorySize=" + g.MemoryMb + " MB");
            Debug.Log("[RecSpike] graphicsDeviceVersion=" + g.Version);
            Debug.Log("[RecSpike] supportsAsyncGPUReadback=" + SystemInfo.supportsAsyncGPUReadback
                + " supportsComputeShaders=" + SystemInfo.supportsComputeShaders);
            string smi = Run("nvidia-smi", "--query-gpu=name,driver_version --format=csv,noheader", 8000);
            Debug.Log("[RecSpike] nvidia-smi: " + (smi ?? "(not available)").Trim());
            string sess = Environment.GetEnvironmentVariable("SESSIONNAME");
            Debug.Log("[RecSpike] SESSIONNAME=" + (sess ?? "(unset)"));

            if (g.VendorId == 0x1414) { g.Software = true; g.Reason = "vendor 0x1414 (Microsoft)"; }
            else if (g.Name.IndexOf("Basic Render", StringComparison.OrdinalIgnoreCase) >= 0) { g.Software = true; g.Reason = "name contains Basic Render"; }
            else if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null) { g.Software = true; g.Reason = "device type Null"; }
            return g;
        }

        public static bool ProbeNvenc(string ffmpeg, string encoder)
        {
            string o = Run(ffmpeg, "-hide_banner -loglevel error -f lavfi -i nullsrc=s=256x256 -frames:v 1 -c:v " + encoder + " -f null -", 20000, out int code);
            Debug.Log("[RecSpike] NVENC probe " + encoder + " exit=" + code + " " + (o ?? "").Trim());
            return code == 0;
        }

        public static string Run(string exe, string args, int timeoutMs) => Run(exe, args, timeoutMs, out _);

        public static string Run(string exe, string args, int timeoutMs, out int code)
        {
            code = -1;
            try
            {
                var psi = new ProcessStartInfo(exe, args)
                {
                    UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardError = true,
                };
                using (var p = Process.Start(psi))
                {
                    var sb = new StringBuilder();
                    p.OutputDataReceived += (s, e) => { if (e.Data != null) sb.AppendLine(e.Data); };
                    p.ErrorDataReceived += (s, e) => { if (e.Data != null) sb.AppendLine(e.Data); };
                    p.BeginOutputReadLine(); p.BeginErrorReadLine();
                    if (!p.WaitForExit(timeoutMs)) { try { p.Kill(); } catch { } return sb.ToString(); }
                    p.WaitForExit();
                    code = p.ExitCode;
                    return sb.ToString();
                }
            }
            catch (Exception) { return null; }
        }
    }
}
