using System;
using System.Runtime.InteropServices;
using Unity.Collections;
using Unity.Collections.LowLevel.Unsafe;

namespace CropSim.Native
{
    /// <summary>Owns a cs_context. Dispose destroys it (the native side joins its threads).</summary>
    public sealed unsafe class NativeContext : IDisposable
    {
        readonly NativeCore _core;
        IntPtr _ctx;
        int _openLeases;
        readonly System.Collections.Generic.List<IDisposable> _children = new System.Collections.Generic.List<IDisposable>();
        public IntPtr Handle => _ctx;
        public int OpenLeases => _openLeases;
        internal void AddChild(IDisposable child) => _children.Add(child);
        internal void RemoveChild(IDisposable child) => _children.Remove(child);

        internal NativeContext(NativeCore core, IntPtr ctx) { _core = core; _ctx = ctx; }

        public void SetLogCallback(LogBridge.Mode mode) => LogBridge.Install(_core, _ctx, mode);
        public void ClearLogCallback() => _core.Api.cs_set_log_callback(_ctx, IntPtr.Zero, IntPtr.Zero);

        public int DebugLog(int level, string message, bool fromWorkerThread)
        {
            byte[] b = System.Text.Encoding.UTF8.GetBytes(message + "\0");
            fixed (byte* p = b) return _core.Api.cs_debug_log(_ctx, level, p, fromWorkerThread ? 1 : 0) == 0 ? 0 : -1;
        }

        public LeaseView<CsPointXyzc> MakePoints(ulong count, ulong seed, int frame = 0)
        {
            CsBufferView v;
            v.struct_size = (uint)sizeof(CsBufferView);
            int st = _core.Api.cs_debug_make_points(_ctx, count, seed, frame, &v);
            if (st != 0) throw new InvalidOperationException("cs_debug_make_points failed: " + st + " " + _core.LastErrorMessage());
            if (v.element_size != (uint)sizeof(CsPointXyzc)) throw new InvalidOperationException("unexpected element size " + v.element_size);
            _openLeases++;
            return new LeaseView<CsPointXyzc>(this, v.lease, v.data, checked((int)v.element_count));
        }

        internal void ReleaseLease(ulong lease)
        {
            if (_ctx == IntPtr.Zero) return;
            _core.Api.cs_lease_release(_ctx, lease);
            _openLeases--;
        }

        public void Dispose()
        {
            if (_ctx == IntPtr.Zero) return;
            var children = _children.ToArray();
            for (int i = children.Length - 1; i >= 0; i--) children[i].Dispose();
            _children.Clear();
            _core.Api.cs_context_destroy(_ctx);
            _ctx = IntPtr.Zero;
            _core.Forget(this);
        }
    }

    /// <summary>
    /// Zero-copy view of leased native memory as a NativeArray. In the Editor an AtomicSafetyHandle guards
    /// against use after release. Release exactly once (after the GPU upload).
    /// </summary>
    public unsafe struct LeaseView<T> where T : unmanaged
    {
        NativeContext _ctx;
        ulong _lease;
        public NativeArray<T> Array;
        public bool IsValid => _ctx != null;
#if ENABLE_UNITY_COLLECTIONS_CHECKS
        AtomicSafetyHandle _safety;
#endif

        internal LeaseView(NativeContext ctx, ulong lease, void* data, int count)
        {
            _ctx = ctx; _lease = lease;
            Array = NativeArrayUnsafeUtility.ConvertExistingDataToNativeArray<T>(data, count, Allocator.None);
#if ENABLE_UNITY_COLLECTIONS_CHECKS
            _safety = AtomicSafetyHandle.Create();
            NativeArrayUnsafeUtility.SetAtomicSafetyHandle(ref Array, _safety);
#endif
        }

        public void Release()
        {
            if (_ctx == null) return;
#if ENABLE_UNITY_COLLECTIONS_CHECKS
            AtomicSafetyHandle.CheckDeallocateAndThrow(_safety);
            AtomicSafetyHandle.Release(_safety);
#endif
            _ctx.ReleaseLease(_lease);
            _ctx = null;
            Array = default;
        }
    }
}
