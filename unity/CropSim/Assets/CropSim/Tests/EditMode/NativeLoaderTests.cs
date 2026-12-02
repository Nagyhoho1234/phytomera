using System;
using System.IO;
using System.Text.RegularExpressions;
using CropSim.Native;
using NUnit.Framework;
using UnityEngine;

namespace CropSim.Tests
{
    public class NativeLoaderTests
    {
        string _tmp;
        static string StubOut => Path.Combine(NativePaths.RepoRoot, "spikes", "native_stub", "out");
        static string DllA => Path.Combine(StubOut, "bin_A", "Release", "cropsim_native.dll");
        static string DllB => Path.Combine(StubOut, "bin_B", "Release", "cropsim_native.dll");

        [SetUp]
        public void SetUp()
        {
            NativeCore.BindingMinorOverride = -1;
            _tmp = Path.Combine(NativePaths.ProjectRoot, "Temp", "NativeLoaderTests_" + Guid.NewGuid().ToString("N").Substring(0, 8));
            Directory.CreateDirectory(_tmp);
            Assert.IsTrue(File.Exists(DllA), "stub A missing: build spikes\\native_stub first");
            Assert.IsTrue(File.Exists(DllB), "stub B missing");
        }

        [TearDown]
        public void TearDown()
        {
            NativeCore.BindingMinorOverride = -1;
            try { Directory.Delete(_tmp, true); } catch { }
        }

        static string Shadow => NativeCore.DefaultShadowDir(NativePaths.ProjectRoot);

        [Test]
        public void LoadCallUnload()
        {
            using (var core = NativeCore.Load(DllA, Shadow))
            {
                Assert.AreEqual(0x00000001u, core.AbiVersion);
                StringAssert.Contains("stub-A", core.BuildInfoJson);
                using (var ctx = core.CreateContext())
                {
                    var lease = ctx.MakePoints(1000, 7);
                    Assert.AreEqual(1000, lease.Array.Length);
                    float r = Mathf.Sqrt(lease.Array[10].x * lease.Array[10].x + lease.Array[10].y * lease.Array[10].y + lease.Array[10].z * lease.Array[10].z);
                    Assert.AreEqual(1f, r, 1e-4f);
                    lease.Release();
                    Assert.AreEqual(0, ctx.OpenLeases);
                }
            }
        }

        [Test]
        public void ReloadTwentyTimes()
        {
            for (int i = 0; i < 20; i++)
            {
                var core = NativeCore.Load(DllA, Shadow);
                var ctx = core.CreateContext();
                var l = ctx.MakePoints(100, (ulong)i);
                Assert.AreEqual(100, l.Array.Length);
                l.Release();
                core.Dispose();           // destroys the context too
                Assert.IsFalse(core.IsLoaded);
            }
            Assert.IsFalse(NativeCore.IsModuleLoaded(Path.GetFileName(Directory.GetFiles(Shadow, "cropsim_native_*.dll")[0])), "module still mapped after FreeLibrary");
        }

        [Test]
        public void HotReload_StubA_To_StubB_InOneProcess()
        {
            string src = Path.Combine(_tmp, "cropsim_native.dll");
            File.Copy(DllA, src, true);
            var core = NativeCore.Load(src, Shadow);
            StringAssert.Contains("stub-A", core.BuildInfoJson);
            core.Dispose();

            File.Copy(DllB, src, true);       // overwrite the source while the process lives on
            core = NativeCore.Load(src, Shadow);
            try
            {
                StringAssert.Contains("stub-B", core.BuildInfoJson);
                using (var ctx = core.CreateContext())
                {
                    var l = ctx.MakePoints(10, 1); l.Release();
                }
            }
            finally { core.Dispose(); }
        }

        [Test]
        public void OverwriteSourceWhileLoaded_ShadowCopyAllowsIt()
        {
            string src = Path.Combine(_tmp, "cropsim_native.dll");
            File.Copy(DllA, src, true);
            var core = NativeCore.Load(src, Shadow);
            try
            {
                File.Copy(DllB, src, true);   // would fail with a sharing violation if loaded in place
                StringAssert.Contains("stub-A", core.BuildInfoJson);
            }
            finally { core.Dispose(); }
        }

        [Test]
        public void LeaseRelease_Tracked()
        {
            using (var core = NativeCore.Load(DllA, Shadow))
            using (var ctx = core.CreateContext())
            {
                var l1 = ctx.MakePoints(10, 1);
                var l2 = ctx.MakePoints(20, 2);
                Assert.AreEqual(2, ctx.OpenLeases);
                l1.Release();
                Assert.AreEqual(1, ctx.OpenLeases);
                l2.Release();
                Assert.AreEqual(0, ctx.OpenLeases);
            }
        }

        [Test]
        public void VersionMismatch_RefusesToBind()
        {
            NativeCore.BindingMinorOverride = 2;   // binding pretends to need minor 2, stub has 1
            Assert.Throws<NativeAbiMismatchException>(() => NativeCore.Load(DllA, Shadow));
            NativeCore.BindingMinorOverride = -1;
            using (var core = NativeCore.Load(DllA, Shadow)) Assert.IsTrue(core.IsLoaded);
        }

        [Test]
        public void LogCallback_FromWorkerThreads_Delegate()
        {
            using (var core = NativeCore.Load(DllA, Shadow))
            using (var ctx = core.CreateContext())
            {
                LogBridge.MainThreadId = System.Threading.Thread.CurrentThread.ManagedThreadId;
                LogBridge.ResetCounters();
                ctx.SetLogCallback(LogBridge.Mode.MonoPInvokeDelegate);
                for (int i = 0; i < 100; i++) ctx.DebugLog(2, "w" + i, true);
                var sw = System.Diagnostics.Stopwatch.StartNew();
                while (LogBridge.Received < 100 && sw.ElapsedMilliseconds < 5000) System.Threading.Thread.Sleep(1);
                Assert.AreEqual(100, LogBridge.Received);
                Assert.AreEqual(100, LogBridge.ReceivedFromOtherThreads);
                ctx.ClearLogCallback();
            }
        }

        [Test]
        public void LogCallback_UnmanagedCallersOnly_Mono()
        {
            if (!LogBridge.IsModeSupportedAtCompileTime(LogBridge.Mode.UnmanagedCallersOnly)) Assert.Ignore("UnmanagedCallersOnly not compiled");
            using (var core = NativeCore.Load(DllA, Shadow))
            using (var ctx = core.CreateContext())
            {
                LogBridge.ResetCounters();
                ctx.SetLogCallback(LogBridge.Mode.UnmanagedCallersOnly);
                for (int i = 0; i < 100; i++) ctx.DebugLog(2, "u" + i, true);
                var sw = System.Diagnostics.Stopwatch.StartNew();
                while (LogBridge.Received < 100 && sw.ElapsedMilliseconds < 5000) System.Threading.Thread.Sleep(1);
                Assert.AreEqual(100, LogBridge.Received);
                ctx.ClearLogCallback();
            }
        }
    }
}