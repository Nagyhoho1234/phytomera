using System;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using Microsoft.Win32.SafeHandles;

namespace CropSim.Runtime
{
    /// <summary>
    /// Child process via Win32 CreateProcessW with anonymous pipes. System.Diagnostics.Process.Start fails under the
    /// IL2CPP player (Win32Exception 0x80004005 for every executable, including cmd.exe), so recording uses this instead.
    /// stdin is a writable stream; stdout and stderr share one pipe whose lines go to OnLine (read on a thread).
    /// </summary>
    public sealed class NativeProcess : IDisposable
    {
        const uint STARTF_USESTDHANDLES = 0x100, CREATE_NO_WINDOW = 0x08000000;
        const uint HANDLE_FLAG_INHERIT = 1, INFINITE = 0xFFFFFFFF, WAIT_TIMEOUT = 0x102;

        [StructLayout(LayoutKind.Sequential)]
        struct SECURITY_ATTRIBUTES { public int nLength; public IntPtr lpSecurityDescriptor; public int bInheritHandle; }

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        struct STARTUPINFO
        {
            public int cb; public string lpReserved, lpDesktop, lpTitle;
            public int dwX, dwY, dwXSize, dwYSize, dwXCountChars, dwYCountChars, dwFillAttribute, dwFlags;
            public short wShowWindow, cbReserved2; public IntPtr lpReserved2, hStdInput, hStdOutput, hStdError;
        }

        [StructLayout(LayoutKind.Sequential)]
        struct PROCESS_INFORMATION { public IntPtr hProcess, hThread; public int dwProcessId, dwThreadId; }

        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool CreatePipe(out IntPtr r, out IntPtr w, ref SECURITY_ATTRIBUTES sa, int size);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool SetHandleInformation(IntPtr h, uint mask, uint flags);
        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        static extern bool CreateProcessW(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags,
            IntPtr env, string cwd, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool CloseHandle(IntPtr h);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern uint WaitForSingleObject(IntPtr h, uint ms);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool GetExitCodeProcess(IntPtr h, out uint code);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool TerminateProcess(IntPtr h, uint code);

        IntPtr _hProcess, _hStdin;
        Thread _reader;
        public Stream StandardInput { get; private set; }
        public Action<string> OnLine;

        /// <summary>Starts the process; arguments are a ready command-line string.</summary>
        public static NativeProcess Start(string exe, string arguments, bool redirectStdin, Action<string> onLine)
        {
            var np = new NativeProcess { OnLine = onLine };
            var sa = new SECURITY_ATTRIBUTES { nLength = Marshal.SizeOf(typeof(SECURITY_ATTRIBUTES)), bInheritHandle = 1 };
            IntPtr inR = IntPtr.Zero, inW = IntPtr.Zero, outR, outW;
            if (!CreatePipe(out outR, out outW, ref sa, 1 << 16)) throw new Win32Exception(Marshal.GetLastWin32Error());
            SetHandleInformation(outR, HANDLE_FLAG_INHERIT, 0);
            if (redirectStdin)
            {
                if (!CreatePipe(out inR, out inW, ref sa, 1 << 20)) throw new Win32Exception(Marshal.GetLastWin32Error());
                SetHandleInformation(inW, HANDLE_FLAG_INHERIT, 0);
            }
            var si = new STARTUPINFO { dwFlags = (int)STARTF_USESTDHANDLES, hStdOutput = outW, hStdError = outW, hStdInput = inR };
            si.cb = Marshal.SizeOf(typeof(STARTUPINFO));
            var cmd = new StringBuilder("\"" + exe + "\" " + arguments);
            // ffmpeg lives next to its shared DLLs; make that directory the working directory so they resolve.
            string cwd = null;
            try { cwd = Path.GetDirectoryName(exe); if (string.IsNullOrEmpty(cwd)) cwd = null; } catch { }
            if (!CreateProcessW(null, cmd, IntPtr.Zero, IntPtr.Zero, true, CREATE_NO_WINDOW, IntPtr.Zero, cwd, ref si, out var pi))
            {
                int err = Marshal.GetLastWin32Error();
                CloseHandle(outR); CloseHandle(outW); if (inR != IntPtr.Zero) { CloseHandle(inR); CloseHandle(inW); }
                throw new Win32Exception(err, "CreateProcess failed for " + exe + ": " + new Win32Exception(err).Message);
            }
            CloseHandle(pi.hThread);
            CloseHandle(outW);
            if (inR != IntPtr.Zero) CloseHandle(inR);
            np._hProcess = pi.hProcess;
            if (inW != IntPtr.Zero) { np._hStdin = inW; np.StandardInput = new FileStream(new SafeFileHandle(inW, false), FileAccess.Write, 1 << 16, false); }
            var rs = new FileStream(new SafeFileHandle(outR, true), FileAccess.Read, 4096, false);
            np._reader = new Thread(() =>
            {
                try
                {
                    using (var sr = new StreamReader(rs, Encoding.UTF8))
                    {
                        string line;
                        while ((line = sr.ReadLine()) != null) np.OnLine?.Invoke(line);
                    }
                }
                catch (Exception) { }
            }) { IsBackground = true, Name = "proc-reader" };
            np._reader.Start();
            return np;
        }

        /// <summary>Flushes and closes the child stdin with an explicit CloseHandle (FileStream.Close does not reliably release a pipe handle on Mono/IL2CPP).</summary>
        public void CloseStdin()
        {
            try { StandardInput?.Flush(); } catch { }
            if (_hStdin != IntPtr.Zero) { CloseHandle(_hStdin); _hStdin = IntPtr.Zero; }
        }

        public bool WaitForExit(int ms)
        {
            bool done = WaitForSingleObject(_hProcess, ms < 0 ? INFINITE : (uint)ms) != WAIT_TIMEOUT;
            if (done) _reader?.Join(2000);
            return done;
        }

        public bool HasExited => WaitForSingleObject(_hProcess, 0) != WAIT_TIMEOUT;

        public int ExitCode { get { GetExitCodeProcess(_hProcess, out uint c); return unchecked((int)c); } }

        public void Kill() { try { TerminateProcess(_hProcess, 1); } catch { } }

        public void Dispose()
        {
            CloseStdin();
            if (_hProcess != IntPtr.Zero) { CloseHandle(_hProcess); _hProcess = IntPtr.Zero; }
        }
    }
}
