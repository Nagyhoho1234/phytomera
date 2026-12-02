using System;
using System.Runtime.InteropServices;
using System.Text;

namespace CropSim.Native
{
    [StructLayout(LayoutKind.Sequential)]
    public struct PlantVertex { public float x, y, z, nx, ny, nz; public uint rgba, organ_id; }
    [StructLayout(LayoutKind.Sequential)]
    public struct MeshRequest
    {
        public uint struct_size; public int day; public float fraction; public int lod, frame;
        public ulong organ_group_mask; public uint flags;
    }
    [StructLayout(LayoutKind.Sequential)]
    public unsafe struct MeshView
    {
        public uint struct_size; public ulong vertex_count, index_count;
        public PlantVertex* vertices; public uint* indices; public fixed float bounds[6]; public ulong lease;
    }
    public sealed class MeshCopy
    {
        public PlantVertex[] Vertices;
        public int[] Indices;
    }

    /// <summary>Owns native simulation lifetime; copied JSON/geometry cannot outlive a native lease.</summary>
    public sealed unsafe class SimulationSession : IDisposable
    {
        readonly NativeCore _core;
        readonly NativeContext _context;
        IntPtr _simulation;
        internal IntPtr Handle { get { Alive(); return _simulation; } }
        readonly delegate* unmanaged[Cdecl]<IntPtr, byte*, IntPtr*, int> _create;
        readonly delegate* unmanaged[Cdecl]<IntPtr, void> _destroy;
        readonly delegate* unmanaged[Cdecl]<IntPtr, int, int> _run;
        readonly delegate* unmanaged[Cdecl]<IntPtr, int, IntPtr*, int> _runAsync;
        readonly delegate* unmanaged[Cdecl]<IntPtr, int*, int> _current, _last;
        readonly delegate* unmanaged[Cdecl]<IntPtr, int, byte*, UIntPtr, UIntPtr*, int> _snapshot;
        readonly delegate* unmanaged[Cdecl]<IntPtr, byte*, UIntPtr, UIntPtr*, int> _diagnostics;
        readonly delegate* unmanaged[Cdecl]<IntPtr, MeshRequest*, MeshView*, int> _mesh;
        readonly delegate* unmanaged[Cdecl]<IntPtr, int, byte*, int> _hash;

        public SimulationSession(NativeCore core, NativeContext context, string runSpecJson) : this(core, context, runSpecJson, IntPtr.Zero) { }
        SimulationSession(NativeCore core, NativeContext context, string runSpecJson, IntPtr imported)
        {
            _core = core ?? throw new ArgumentNullException(nameof(core));
            _context = context ?? throw new ArgumentNullException(nameof(context));
            _create = core.Functions.cs_sim_create;
            _destroy = core.Functions.cs_sim_destroy;
            _run = core.Functions.cs_sim_run_to;
            _runAsync = core.Functions.cs_sim_run_to_async;
            _current = core.Functions.cs_sim_current_day;
            _last = core.Functions.cs_sim_last_day;
            _snapshot = core.Functions.cs_sim_snapshot_json;
            _diagnostics = core.Functions.cs_sim_get_diagnostics;
            _mesh = (delegate* unmanaged[Cdecl]<IntPtr, MeshRequest*, MeshView*, int>)core.ExportAddress("cs_sim_get_mesh");
            _hash = core.Functions.cs_sim_state_hash;
            IntPtr handle = imported;
            if (handle == IntPtr.Zero)
            {
                byte[] data = Encoding.UTF8.GetBytes((runSpecJson ?? throw new ArgumentNullException(nameof(runSpecJson))) + "\0");
                fixed (byte* p = data) Check(_create(context.Handle, p, &handle));
            }
            _simulation = handle;
            context.AddChild(this);
        }
        void Check(int status) { if (status != 0) throw new InvalidOperationException("Native status " + status + ": " + _core.LastErrorMessage()); }
        void Alive() { if (_simulation == IntPtr.Zero || _context.Handle == IntPtr.Zero || !_core.IsLoaded) throw new ObjectDisposedException(nameof(SimulationSession)); }
        public int CurrentDay { get { Alive(); int day; Check(_current(_simulation, &day)); return day; } }
        public int SafetyLastDay { get { Alive(); int day; Check(_last(_simulation, &day)); return day; } }
        public void RunTo(int day) { Alive(); Check(_run(_simulation, day)); }
        public void RunUntilEnd() => RunTo(-1);
        public static SimulationSession LoadBundle(NativeCore core, NativeContext context, string path)
        {
            var data = Encoding.UTF8.GetBytes(path + "\0"); IntPtr handle = IntPtr.Zero; int status;
            fixed (byte* p = data) status = core.Functions.cs_bundle_load(context.Handle, p, &handle);
            if (status != 0) throw new InvalidOperationException("Bundle status " + status + ": " + core.LastErrorMessage());
            try { return new SimulationSession(core, context, null, handle); }
            catch { core.Functions.cs_sim_destroy(handle); throw; }
        }
        public void SaveBundle(string path)
        {
            Alive(); var data = Encoding.UTF8.GetBytes(path + "\0"); fixed (byte* p = data) Check(_core.Functions.cs_bundle_save(_simulation, p, null));
        }
        public void ExportMesh(string path, int day, string format = "obj")
        {
            Alive(); var data = Encoding.UTF8.GetBytes(path + "\0"); var kind = Encoding.UTF8.GetBytes(format + "\0");
            var request = new Generated.cs_mesh_request { struct_size = (uint)sizeof(Generated.cs_mesh_request), day = day, lod = 0, organ_group_mask = ulong.MaxValue };
            fixed (byte* p = data) fixed (byte* f = kind) Check(_core.Functions.cs_export_mesh(_simulation, &request, p, f));
        }
        public void ExportOrgans(string path, int day)
        {
            Alive(); var data = Encoding.UTF8.GetBytes(path + "\0"); var kind = Encoding.UTF8.GetBytes("json\0");
            fixed (byte* p = data) fixed (byte* f = kind) Check(_core.Functions.cs_export_organs(_simulation, day, p, f));
        }
        public NativeJob RunUntilEndAsync() => RunToAsync(-1);
        public NativeJob RunToAsync(int day)
        {
            Alive(); IntPtr job = IntPtr.Zero; Check(_runAsync(_simulation, day, &job)); return new NativeJob(_core, _context, job);
        }
        public string Snapshot(int day)
        {
            Alive(); UIntPtr needed = UIntPtr.Zero;
            int status = _snapshot(_simulation, day, null, UIntPtr.Zero, &needed);
            if (status != 0 && status != 12) Check(status);
            int length = checked((int)needed.ToUInt64());
            if (length <= 0 || length > 256 * 1024 * 1024) throw new InvalidOperationException("Invalid snapshot buffer size.");
            byte[] data = new byte[length];
            fixed (byte* p = data) Check(_snapshot(_simulation, day, p, (UIntPtr)data.Length, &needed));
            return Encoding.UTF8.GetString(data, 0, Math.Max(0, length - 1));
        }
        public string Diagnostics()
        {
            Alive(); UIntPtr needed = UIntPtr.Zero;
            int status = _diagnostics(_simulation, null, UIntPtr.Zero, &needed);
            if (status != 0 && status != 12) Check(status);
            int length = checked((int)needed.ToUInt64());
            if (length <= 0 || length > 64 * 1024 * 1024) throw new InvalidOperationException("Invalid diagnostics size.");
            byte[] data = new byte[length];
            fixed (byte* p = data) Check(_diagnostics(_simulation, p, (UIntPtr)data.Length, &needed));
            return Encoding.UTF8.GetString(data, 0, Math.Max(0, length - 1));
        }
        public string StateHash(int day)
        {
            Alive(); byte* bytes = stackalloc byte[16]; Check(_hash(_simulation, day, bytes));
            var text = new StringBuilder(32); for (int i = 0; i < 16; i++) text.Append(bytes[i].ToString("x2")); return text.ToString();
        }
        public MeshCopy GetMesh(int day, int lod = 1)
        {
            Alive(); var request = new MeshRequest { struct_size = (uint)sizeof(MeshRequest), day = day, lod = lod, frame = 1, organ_group_mask = ulong.MaxValue };
            var view = new MeshView { struct_size = (uint)sizeof(MeshView) };
            Check(_mesh(_simulation, &request, &view));
            try
            {
                int nv = checked((int)view.vertex_count), ni = checked((int)view.index_count);
                var result = new MeshCopy { Vertices = new PlantVertex[nv], Indices = new int[ni] };
                for (int i = 0; i < nv; i++) result.Vertices[i] = view.vertices[i];
                for (int i = 0; i < ni; i++) result.Indices[i] = checked((int)view.indices[i]);
                return result;
            }
            finally { if (view.lease != 0) _core.Api.cs_lease_release(_context.Handle, view.lease); }
        }
        public void Dispose()
        {
            if (_simulation == IntPtr.Zero) return;
            _destroy(_simulation); _simulation = IntPtr.Zero; _context.RemoveChild(this);
        }
    }
}
