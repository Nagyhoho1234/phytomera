using System;
using CropSim.Core;
using CropSim.Native;
using Newtonsoft.Json.Linq;

namespace CropSim.Runtime
{
    /// <summary>The controller owns one committed session in each slot.</summary>
    internal sealed class ComparisonRun : IDisposable
    {
        public readonly Timeline Timeline = new Timeline();
        public SimulationSession Session { get; private set; }
        public RunReport Report { get; private set; }
        public JObject Final { get; private set; }
        public JObject Provenance { get; private set; }
        public string Key { get; private set; }
        public ulong? ObservationSeed { get; set; }

        public void Publish(SimulationSession session, RunReport report, JObject final)
        {
            Timeline.Load(report.Days);
            Timeline.SeekIndex(Timeline.Days.Count - 1);
            var previous = Session;
            Session = session;
            Report = report;
            Final = final;
            Provenance = JObject.Parse(report.Provenance);
            Key = Guid.NewGuid().ToString("N");
            previous?.Dispose();
        }

        public void Dispose()
        {
            Session?.Dispose();
            Session = null;
        }
    }
}
