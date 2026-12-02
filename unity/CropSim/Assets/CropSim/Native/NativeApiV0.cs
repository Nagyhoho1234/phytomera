using System;

namespace CropSim.Native
{
    /// <summary>Plain-C mirror of cs_buffer_view (design 5.3).</summary>
    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
    public unsafe struct CsBufferView
    {
        public uint struct_size;
        public uint element_size;
        public ulong element_count;
        public void* data;
        public ulong lease;
    }

    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
    public struct CsContextDesc
    {
        public uint struct_size;
        public uint worker_threads;
        public IntPtr log_dir;
        public int log_level;
        public ulong memory_budget_bytes;
    }

    /// <summary>cs_point_xyzc, 16 bytes: position + packed rgba.</summary>
    [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
    public struct CsPointXyzc
    {
        public float x, y, z;
        public uint rgba;
    }

    /// <summary>
    /// Hand-written function-pointer table for the wave-1 ABI subset (design 5.3). Signatures never put an
    /// unmanaged function pointer first (IL2CPP caveat, ADR-16): cs_set_log_callback(ctx, fn, user).
    /// </summary>
    public unsafe struct NativeApiV0
    {
        public delegate* unmanaged[Cdecl]<uint> cs_abi_version;
        public delegate* unmanaged[Cdecl]<byte*> cs_build_info;
        public delegate* unmanaged[Cdecl]<byte*, UIntPtr, UIntPtr*, int> cs_last_error_message;
        public delegate* unmanaged[Cdecl]<CsContextDesc*, IntPtr*, int> cs_context_create;
        public delegate* unmanaged[Cdecl]<IntPtr, void> cs_context_destroy;
        public delegate* unmanaged[Cdecl]<IntPtr, IntPtr, IntPtr, int> cs_set_log_callback;
        public delegate* unmanaged[Cdecl]<IntPtr, ulong, ulong, int, CsBufferView*, int> cs_debug_make_points;
        public delegate* unmanaged[Cdecl]<IntPtr, int, byte*, int, int> cs_debug_log;
        public delegate* unmanaged[Cdecl]<IntPtr, ulong, void> cs_lease_release;

        public const int BindingMajor = 0;
        public const int BindingMinor = 1;
    }
}