using System;

namespace CropSim.Native
{
    public sealed unsafe class NativeJob : IDisposable
    {
        readonly NativeCore _core;
        readonly NativeContext _context;
        IntPtr _job;
        readonly delegate* unmanaged[Cdecl]<IntPtr, float*, int> _progress;
        readonly delegate* unmanaged[Cdecl]<IntPtr, uint, int> _wait;
        readonly delegate* unmanaged[Cdecl]<IntPtr, int*, int> _status;
        readonly delegate* unmanaged[Cdecl]<IntPtr, void> _cancel, _destroy;
        internal NativeJob(NativeCore core, NativeContext context, IntPtr job)
        {
            _core = core; _context = context; _job = job;
            _progress = core.Functions.cs_job_progress;
            _wait = core.Functions.cs_job_wait;
            _status = core.Functions.cs_job_status;
            _cancel = core.Functions.cs_job_cancel;
            _destroy = core.Functions.cs_job_destroy;
            context.AddChild(this);
        }
        public float Progress { get { Alive(); float progress = 0; Check(_progress(_job, &progress)); return progress; } }
        public int Status { get { Alive(); int status = 7; Check(_status(_job, &status)); return status; } }
        public bool IsComplete => Status != 7;
        public void Complete()
        {
            Alive(); Check(_wait(_job, uint.MaxValue));
        }
        public void Cancel() { Alive(); _cancel(_job); }
        void Check(int status) { if (status != 0) throw new InvalidOperationException("Job status " + status + ": " + _core.LastErrorMessage()); }
        void Alive() { if (_job == IntPtr.Zero || !_core.IsLoaded || _context.Handle == IntPtr.Zero) throw new ObjectDisposedException(nameof(NativeJob)); }
        public void Dispose() { if (_job == IntPtr.Zero) return; _destroy(_job); _job = IntPtr.Zero; _context.RemoveChild(this); }
    }
}
