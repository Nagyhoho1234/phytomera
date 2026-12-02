using System;
using System.Runtime.InteropServices;
using System.Text;

namespace CropSim.Native
{
    [StructLayout(LayoutKind.Sequential)]
    public struct ScanPoint { public double x, y, z; public float intensity; public uint organ_id; public ushort organ_class, day; }

    /// <summary>Copies scientific Z-up point records from a leased native buffer.</summary>
    public sealed unsafe class ScannerSession : IDisposable
    {
        readonly NativeCore _core;
        readonly NativeContext _context;
        IntPtr _scan;
        readonly delegate* unmanaged[Cdecl]<IntPtr, byte*, IntPtr*, int> _create;
        readonly delegate* unmanaged[Cdecl]<IntPtr, void> _destroy;
        readonly delegate* unmanaged[Cdecl]<IntPtr, IntPtr, int, int, IntPtr*, int> _run;
        readonly delegate* unmanaged[Cdecl]<IntPtr, CsBufferView*, int> _points;
        readonly delegate* unmanaged[Cdecl]<IntPtr, byte*, UIntPtr, UIntPtr*, int> _stats;
        readonly delegate* unmanaged[Cdecl]<IntPtr, byte*, byte*, int> _export;
        public ScannerSession(NativeCore core, NativeContext context, string config)
        {
            _core = core; _context = context;
            _create = core.Functions.cs_scan_create;
            _destroy = core.Functions.cs_scan_destroy;
            _run = core.Functions.cs_scan_run;
            _points = (delegate* unmanaged[Cdecl]<IntPtr, CsBufferView*, int>)core.ExportAddress("cs_scan_points");
            _stats = core.Functions.cs_scan_stats;
            _export = core.Functions.cs_export_cloud;
            byte[] data = Encoding.UTF8.GetBytes(config + "\0"); IntPtr handle;
            fixed (byte* p = data) Check(_create(context.Handle, p, &handle));
            _scan = handle; context.AddChild(this);
        }
        void Check(int status) { if (status != 0) throw new InvalidOperationException("Scanner status " + status + ": " + _core.LastErrorMessage()); }
        void Alive() { if (_scan == IntPtr.Zero || !_core.IsLoaded || _context.Handle == IntPtr.Zero) throw new ObjectDisposedException(nameof(ScannerSession)); }
        public NativeJob Run(SimulationSession simulation, int day, bool seeThroughFiction)
        {
            Alive(); IntPtr job; Check(_run(_scan, simulation.Handle, day, seeThroughFiction ? 1 : 0, &job)); return new NativeJob(_core, _context, job);
        }
        public ScanPoint[] Points()
        {
            Alive(); var view = new CsBufferView { struct_size = (uint)sizeof(CsBufferView) }; Check(_points(_scan, &view));
            try
            {
                if (view.element_size != sizeof(ScanPoint)) throw new InvalidOperationException("Native scan point layout mismatch.");
                var result = new ScanPoint[checked((int)view.element_count)]; var source = (ScanPoint*)view.data;
                for (int i = 0; i < result.Length; i++) result[i] = source[i]; return result;
            }
            finally { if (view.lease != 0) _core.Api.cs_lease_release(_context.Handle, view.lease); }
        }
        public string Statistics()
        {
            Alive(); UIntPtr needed = UIntPtr.Zero; int status = _stats(_scan, null, UIntPtr.Zero, &needed);
            if (status != 0 && status != 12) Check(status);
            int n = checked((int)needed.ToUInt64()); if (n <= 0 || n > 1024 * 1024) throw new InvalidOperationException("Invalid scanner statistics size.");
            var data = new byte[n]; fixed (byte* p = data) Check(_stats(_scan, p, (UIntPtr)n, &needed));
            return Encoding.UTF8.GetString(data, 0, n - 1);
        }
        public void Export(string path, string format)
        {
            Alive(); var file = Encoding.UTF8.GetBytes(path + "\0"); var kind = Encoding.UTF8.GetBytes(format + "\0");
            fixed (byte* p = file) fixed (byte* f = kind) Check(_export(_scan, p, f));
        }
        public void Dispose() { if (_scan == IntPtr.Zero) return; _destroy(_scan); _scan = IntPtr.Zero; _context.RemoveChild(this); }
    }
}
