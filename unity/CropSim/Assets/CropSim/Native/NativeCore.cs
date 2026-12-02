using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

namespace CropSim.Native
{
    public sealed class NativeAbiMismatchException : Exception
    {
        public NativeAbiMismatchException(string m) : base(m) { }
    }

    internal static class Kernel32
    {
        public const uint LOAD_WITH_ALTERED_SEARCH_PATH = 0x8;
        [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern IntPtr LoadLibraryExW(string path, IntPtr hFile, uint flags);
        [DllImport("kernel32", CharSet = CharSet.Ansi, SetLastError = true)]
        public static extern IntPtr GetProcAddress(IntPtr module, string name);
        [DllImport("kernel32", SetLastError = true)]
        public static extern bool FreeLibrary(IntPtr module);
        [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
        public static extern IntPtr GetModuleHandleW(string name);
    }

    /// <summary>
    /// A loaded cropsim_native.dll: LoadLibraryExW + GetProcAddress, no [DllImport] of the core (ADR-16).
    /// In the Editor the DLL is shadow-copied so the original can be overwritten and the module freed.
    /// </summary>
    public sealed unsafe class NativeCore : IDisposable
    {
        /// <summary>Test hook: if &gt;= 0, replaces the binding minor version (fake bump forces a mismatch).</summary>
        public static int BindingMinorOverride = -1;

        public NativeApiV0 Api;
        Generated.NativeFunctions _functions;
        public Generated.NativeFunctions Functions => _functions ?? (_functions = new Generated.NativeFunctions(ExportAddress));
        public string LoadedPath { get; private set; }
        public string SourcePath { get; private set; }
        public uint AbiVersion { get; private set; }
        public string BuildInfoJson { get; private set; }
        public bool IsLoaded => _module != IntPtr.Zero;
        public double LoadMilliseconds { get; private set; }

        IntPtr _module;
        readonly List<NativeContext> _contexts = new List<NativeContext>();

        public static string DefaultShadowDir(string projectRoot) => Path.Combine(projectRoot, "Temp", "CropSimNative");

        public static NativeCore Load(string sourceDll, string shadowDir = null)
        {
            var sw = System.Diagnostics.Stopwatch.StartNew();
            if (!File.Exists(sourceDll)) throw new FileNotFoundException("native core not found", sourceDll);
            string path = sourceDll;
            if (!string.IsNullOrEmpty(shadowDir))
            {
                Directory.CreateDirectory(shadowDir);
                string hash;
                using (var sha = SHA1.Create())
                using (var fs = File.OpenRead(sourceDll))
                {
                    var h = sha.ComputeHash(fs);
                    var sb = new StringBuilder();
                    for (int i = 0; i < 6; i++) sb.Append(h[i].ToString("x2"));
                    hash = sb.ToString();
                }
                path = Path.Combine(shadowDir, "cropsim_native_" + hash + ".dll");
                if (!File.Exists(path)) File.Copy(sourceDll, path, false);
                string pdb = Path.ChangeExtension(sourceDll, ".pdb");
                string pdbCopy = Path.ChangeExtension(path, ".pdb");
                if (File.Exists(pdb) && !File.Exists(pdbCopy)) { try { File.Copy(pdb, pdbCopy, false); } catch (IOException) { } }
            }

            IntPtr mod = Kernel32.LoadLibraryExW(path, IntPtr.Zero, Kernel32.LOAD_WITH_ALTERED_SEARCH_PATH);
            if (mod == IntPtr.Zero)
                throw new DllNotFoundException("LoadLibraryExW failed for " + path + " (Win32 error " + Marshal.GetLastWin32Error() + ")");

            var core = new NativeCore { _module = mod, LoadedPath = path, SourcePath = sourceDll };
            try
            {
                core.Bind();
                core.CheckAbi();
            }
            catch
            {
                core.Dispose();
                throw;
            }
            sw.Stop();
            core.LoadMilliseconds = sw.Elapsed.TotalMilliseconds;
            return core;
        }

        T Proc<T>(string name) where T : unmanaged
        {
            IntPtr p = Kernel32.GetProcAddress(_module, name);
            if (p == IntPtr.Zero) throw new EntryPointNotFoundException("missing export " + name);
            return *(T*)&p;
        }

        void Bind()
        {
            Api.cs_abi_version = (delegate* unmanaged[Cdecl]<uint>)Proc<IntPtr>("cs_abi_version");
            Api.cs_build_info = (delegate* unmanaged[Cdecl]<byte*>)Proc<IntPtr>("cs_build_info");
            Api.cs_last_error_message = (delegate* unmanaged[Cdecl]<byte*, UIntPtr, UIntPtr*, int>)Proc<IntPtr>("cs_last_error_message");
            Api.cs_context_create = (delegate* unmanaged[Cdecl]<CsContextDesc*, IntPtr*, int>)Proc<IntPtr>("cs_context_create");
            Api.cs_context_destroy = (delegate* unmanaged[Cdecl]<IntPtr, void>)Proc<IntPtr>("cs_context_destroy");
            Api.cs_set_log_callback = (delegate* unmanaged[Cdecl]<IntPtr, IntPtr, IntPtr, int>)Proc<IntPtr>("cs_set_log_callback");
            Api.cs_debug_make_points = (delegate* unmanaged[Cdecl]<IntPtr, ulong, ulong, int, CsBufferView*, int>)Proc<IntPtr>("cs_debug_make_points");
            Api.cs_debug_log = (delegate* unmanaged[Cdecl]<IntPtr, int, byte*, int, int>)Proc<IntPtr>("cs_debug_log");
            Api.cs_lease_release = (delegate* unmanaged[Cdecl]<IntPtr, ulong, void>)Proc<IntPtr>("cs_lease_release");
        }

        public IntPtr ExportAddress(string name)
        {
            if (!IsLoaded) throw new ObjectDisposedException(nameof(NativeCore));
            IntPtr pointer = Kernel32.GetProcAddress(_module, name);
            if (pointer == IntPtr.Zero) throw new EntryPointNotFoundException("missing export " + name);
            return pointer;
        }

        /// <summary>Rule (design 5.1): equal major, core minor &gt;= binding minor. On failure nothing else is called.</summary>
        void CheckAbi()
        {
            AbiVersion = Api.cs_abi_version();
            int major = (int)(AbiVersion >> 16), minor = (int)(AbiVersion & 0xFFFF);
            int bindMinor = BindingMinorOverride >= 0 ? BindingMinorOverride : NativeApiV0.BindingMinor;
            if (major != NativeApiV0.BindingMajor || minor < bindMinor)
                throw new NativeAbiMismatchException(
                    $"native ABI {major}.{minor} incompatible with binding {NativeApiV0.BindingMajor}.{bindMinor}");
            BuildInfoJson = Marshal.PtrToStringUTF8((IntPtr)Api.cs_build_info());
        }

        public string LastErrorMessage()
        {
            byte* buf = stackalloc byte[512];
            UIntPtr needed;
            Api.cs_last_error_message(buf, (UIntPtr)512, &needed);
            return Marshal.PtrToStringUTF8((IntPtr)buf);
        }

        public NativeContext CreateContext(uint workerThreads = 0, int logLevel = 2)
        {
            var desc = new CsContextDesc { struct_size = (uint)sizeof(CsContextDesc), worker_threads = workerThreads, log_level = logLevel };
            IntPtr ctx;
            int st = Api.cs_context_create(&desc, &ctx);
            if (st != 0) throw new InvalidOperationException("cs_context_create failed: " + st + " " + LastErrorMessage());
            var c = new NativeContext(this, ctx);
            lock (_contexts) _contexts.Add(c);
            return c;
        }

        internal void Forget(NativeContext c) { lock (_contexts) _contexts.Remove(c); }

        /// <summary>Destroys every open context, then FreeLibrary. Safe to call twice.</summary>
        public void Dispose()
        {
            if (_module == IntPtr.Zero) return;
            NativeContext[] ctxs;
            lock (_contexts) ctxs = _contexts.ToArray();
            foreach (var c in ctxs) c.Dispose();
            Kernel32.FreeLibrary(_module);
            _module = IntPtr.Zero;
            Api = default;
        }

        public static bool IsModuleLoaded(string fileName) => Kernel32.GetModuleHandleW(fileName) != IntPtr.Zero;
    }
}
