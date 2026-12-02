using System;
using System.IO;
using System.Runtime.InteropServices;
using CropSim.Native;
using NUnit.Framework;

namespace CropSim.Tests
{
    public class ProductionNativeTests
    {
        static string Dll => Path.Combine(NativePaths.RepoRoot, "out/install/msvc/Release/bin/cropsim_native.dll");
        static string Spec(string crop) => "{\"template\":\"" + Path.Combine(NativePaths.RepoRoot, "data/crops", crop, crop + ".yaml").Replace("\\", "\\\\") + "\",\"variant\":\"B\",\"seed\":42}";

        [Test]
        public void ManagedAndGeneratedLayoutsMatchNativeContract()
        {
            Assert.AreEqual(40, Marshal.SizeOf<ScanPoint>());
            Assert.AreEqual(32, Marshal.SizeOf<PlantVertex>());
            Assert.AreEqual(40, Marshal.SizeOf<MeshRequest>());
            Assert.AreEqual(72, Marshal.SizeOf<MeshView>());
            Assert.AreEqual(40, Marshal.SizeOf<CropSim.Native.Generated.cs_table_view>());
            Assert.AreEqual(32, Marshal.SizeOf<CropSim.Native.Generated.cs_column>());
        }

        [TestCase("tomato", 211)]
        [TestCase("maize", 150)]
        [TestCase("potato", 160)]
        public void CropJobsStopAtDifferentManagedEndpointsAndPreserveSnapshots(string crop, int expected)
        {
            using (var core = NativeCore.Load(Dll))
            using (var context = core.CreateContext())
            using (var simulation = new SimulationSession(core, context, Spec(crop)))
            {
                string original = simulation.StateHash(0);
                using (var job = simulation.RunUntilEndAsync()) job.Complete();
                Assert.AreEqual(expected, simulation.CurrentDay);
                Assert.AreEqual(original, simulation.StateHash(0));
                Assert.AreNotEqual(original, simulation.StateHash(expected));
                StringAssert.Contains("management_termination", simulation.Snapshot(expected));
                Assert.Greater(simulation.GetMesh(expected).Vertices.Length, 0);
                Assert.AreEqual(0, context.OpenLeases);
            }
        }

        [Test]
        public void StandaloneBundleRoundTripUsesCopiedState()
        {
            string path = Path.Combine(NativePaths.ProjectRoot, "Temp", "production-bundle-" + Guid.NewGuid().ToString("N") + ".json");
            try
            {
                using (var core = NativeCore.Load(Dll))
                using (var context = core.CreateContext())
                using (var simulation = new SimulationSession(core, context, Spec("maize")))
                {
                    simulation.RunTo(30); string hash = simulation.StateHash(30); simulation.SaveBundle(path);
                    using (var restored = SimulationSession.LoadBundle(core, context, path))
                    {
                        Assert.AreEqual(30, restored.CurrentDay); Assert.AreEqual(hash, restored.StateHash(30));
                        restored.RunTo(40); simulation.RunTo(40); Assert.AreEqual(simulation.StateHash(40), restored.StateHash(40));
                    }
                }
            }
            finally { if (File.Exists(path)) File.Delete(path); }
        }

        [Test]
        public void ScannerWorkerFailureReachesManagedCallerWithMessage()
        {
            using (var core = NativeCore.Load(Dll))
            using (var context = core.CreateContext())
            using (var simulation = new SimulationSession(core, context, Spec("maize")))
            using (var scanner = new ScannerSession(core, context, "{\"target\":[0,1]}"))
            {
                simulation.RunTo(20);
                using (var job = scanner.Run(simulation, 20, false))
                {
                    var error = Assert.Throws<InvalidOperationException>(() => job.Complete());
                    StringAssert.Contains("target", error.Message);
                }
            }
        }
    }
}
