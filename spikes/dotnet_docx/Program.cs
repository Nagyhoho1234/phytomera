using System;
using System.Diagnostics;
using System.IO;

namespace CropSimSpike
{
    public static class Program
    {
        public static int Main(string[] args)
        {
            string path = args.Length > 0 ? args[0] : Path.Combine("out", "spikes", "s4_dotnet.docx");
            try
            {
                var lines = SpikeDocx.CultureLines();
                foreach (var l in lines) Console.WriteLine(l);
                var r = SpikeDocx.BuildAndValidate(path, lines);
                foreach (var m in r.ErrorMessages) Console.WriteLine("  ERROR: " + m);
                Console.WriteLine("file: " + Path.GetFullPath(path) + " (" + r.FileBytes + " bytes)");
                Console.WriteLine("build ms: " + r.BuildMs.ToString("F1", System.Globalization.CultureInfo.InvariantCulture) + ", validate ms: " + r.ValidateMs.ToString("F1", System.Globalization.CultureInfo.InvariantCulture));
                Console.WriteLine("validation errors: " + r.ValidationErrors);
                return r.ValidationErrors == 0 ? 0 : 1;
            }
            catch (Exception e)
            {
                Console.WriteLine("FAILED: " + e);
                return 1;
            }
        }
    }
}
