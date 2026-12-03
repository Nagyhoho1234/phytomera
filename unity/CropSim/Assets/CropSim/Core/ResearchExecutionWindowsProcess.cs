using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

namespace CropSim.Core
{
    // Unity IL2CPP does not implement System.Diagnostics.Process.Start. Use the same
    // launch and cancellation path in the Windows player and the managed verifier.
    internal static class ResearchExecutionWindowsProcess
    {
        const uint Inherit = 1;
        const uint UseStandardHandles = 0x100;
        const uint ExtendedStartupInfoPresent = 0x80000;
        const uint CreateNoWindow = 0x08000000;
        const uint GenericRead = 0x80000000;
        const uint ShareReadWrite = 3;
        const uint OpenExisting = 3;
        const uint FileAttributeNormal = 0x80;
        const uint WaitSignaled = 0;
        const uint WaitTimeout = 258;
        const uint Infinite = 0xffffffff;
        const int InsufficientBuffer = 122;
        const int BrokenPipe = 109;
        const int NoPipeData = 232;
        static readonly IntPtr InvalidHandle = new IntPtr(-1);
        static readonly UIntPtr HandleListAttribute = new UIntPtr(0x00020002);

        internal static (int exitCode, string stdout, string stderr) Run(
            ProcessStartInfo request, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var inherited = new SecurityAttributes { Length = Marshal.SizeOf<SecurityAttributes>(), InheritHandle = 1 };
            using var stdout = new DiagnosticPipe(ref inherited);
            using var stderr = new DiagnosticPipe(ref inherited);
            IntPtr process = IntPtr.Zero;
            bool terminationIssued = false;
            object gate = new object();
            void StopOwnedProcess()
            {
                lock (gate)
                {
                    if (process == IntPtr.Zero || terminationIssued || Wait(process, 0) == WaitSignaled) return;
                    if (TerminateProcess(process, 1))
                    {
                        // TerminateProcess can succeed before the handle signals. Both the token callback
                        // and the worker's finally block use this stop path, but only one issues termination.
                        terminationIssued = true;
                        return;
                    }
                    int error = Marshal.GetLastWin32Error();
                    // The child can exit normally between the wait and termination.
                    if (Wait(process, 0) != WaitSignaled)
                        throw Win32Failure("Could not stop the native research process", error);
                }
            }

            var cancellation = cancellationToken.Register(StopOwnedProcess);
            try
            {
                lock (gate)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    process = Start(request, ref inherited, stdout.Writer, stderr.Writer);
                    stdout.CloseWriter();
                    stderr.CloseWriter();
                }
                while (true)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    // A fixed-size read from each pipe per pass prevents either stream from
                    // starving the other. The parent is the sole reader of both pipes.
                    bool read = stdout.ReadAvailable() | stderr.ReadAvailable();
                    if (Wait(process, read ? 0u : 25u) == WaitSignaled) break;
                }
                while (stdout.ReadAvailable() | stderr.ReadAvailable())
                    cancellationToken.ThrowIfCancellationRequested();
                cancellationToken.ThrowIfCancellationRequested();
                if (!GetExitCodeProcess(process, out uint exitCode))
                    throw Win32Failure("Cannot read the native research exit code");
                return (unchecked((int)exitCode), stdout.GetTail(), stderr.GetTail());
            }
            finally
            {
                try
                {
                    cancellation.Dispose();
                    StopOwnedProcess();
                    if (process != IntPtr.Zero) Wait(process, Infinite);
                }
                finally { Close(process); }
            }
        }

        static IntPtr Start(ProcessStartInfo request, ref SecurityAttributes inherited, IntPtr stdout, IntPtr stderr)
        {
            if (!Path.IsPathRooted(request.FileName) || !Path.IsPathRooted(request.WorkingDirectory))
                throw new ArgumentException("Native research requires absolute executable and working directory paths.");
            IntPtr input = CreateFileW("NUL", GenericRead, ShareReadWrite, ref inherited, OpenExisting,
                FileAttributeNormal, IntPtr.Zero);
            if (input == InvalidHandle) throw Win32Failure("Cannot open a private native research input handle");

            IntPtr attributeList = IntPtr.Zero;
            IntPtr handles = IntPtr.Zero;
            IntPtr commandLine = IntPtr.Zero;
            bool attributesInitialized = false;
            try
            {
                UIntPtr attributeBytes = UIntPtr.Zero;
                if (InitializeProcThreadAttributeList(IntPtr.Zero, 1, 0, ref attributeBytes) ||
                    Marshal.GetLastWin32Error() != InsufficientBuffer || attributeBytes == UIntPtr.Zero)
                    throw Win32Failure("Cannot size the native research handle list");
                attributeList = Marshal.AllocHGlobal(checked((int)attributeBytes.ToUInt64()));
                if (!InitializeProcThreadAttributeList(attributeList, 1, 0, ref attributeBytes))
                    throw Win32Failure("Cannot initialize the native research handle list");
                attributesInitialized = true;
                int handlesBytes = 3 * IntPtr.Size;
                handles = Marshal.AllocHGlobal(handlesBytes);
                Marshal.WriteIntPtr(handles, 0, input);
                Marshal.WriteIntPtr(handles, IntPtr.Size, stdout);
                Marshal.WriteIntPtr(handles, 2 * IntPtr.Size, stderr);
                if (!UpdateProcThreadAttribute(attributeList, 0, HandleListAttribute, handles,
                    new UIntPtr((uint)handlesBytes), IntPtr.Zero, IntPtr.Zero))
                    throw Win32Failure("Cannot restrict the handles inherited by native research");

                var startup = new StartupInfoEx
                {
                    Startup = new StartupInfo
                    {
                        Size = (uint)Marshal.SizeOf<StartupInfoEx>(), Flags = UseStandardHandles,
                        StandardInput = input, StandardOutput = stdout, StandardError = stderr
                    },
                    Attributes = attributeList
                };
                // CreateProcessW requires a writable command line, including argv[0].
                commandLine = Marshal.StringToHGlobalUni("\"" + request.FileName + "\" " + request.Arguments);
                if (!CreateProcessW(request.FileName, commandLine, IntPtr.Zero, IntPtr.Zero, true,
                    CreateNoWindow | ExtendedStartupInfoPresent, IntPtr.Zero, request.WorkingDirectory, ref startup,
                    out ProcessInformation created))
                    throw Win32Failure("Cannot start the verified native research executable");
                Close(created.Thread);
                return created.Process;
            }
            finally
            {
                if (attributesInitialized) DeleteProcThreadAttributeList(attributeList);
                Marshal.FreeHGlobal(attributeList);
                Marshal.FreeHGlobal(handles);
                Marshal.FreeHGlobal(commandLine);
                Close(input);
            }
        }

        static uint Wait(IntPtr process, uint milliseconds)
        {
            uint result = WaitForSingleObject(process, milliseconds);
            if (result != WaitSignaled && result != WaitTimeout)
                throw Win32Failure("Cannot wait for the native research process");
            return result;
        }

        static IOException Win32Failure(string operation, int? code = null)
        {
            int error = code ?? Marshal.GetLastWin32Error();
            var detail = new Win32Exception(error);
            return new IOException(operation + ". " + detail.Message + " (Windows error " + error + ").", detail);
        }

        static void Close(IntPtr handle)
        {
            if (handle != IntPtr.Zero && handle != InvalidHandle) CloseHandle(handle);
        }

        sealed class DiagnosticPipe : IDisposable
        {
            const int BufferSize = 4096;
            readonly byte[] _bytes = new byte[BufferSize];
            readonly char[] _characters = new char[Encoding.UTF8.GetMaxCharCount(BufferSize)];
            readonly Decoder _decoder = Encoding.UTF8.GetDecoder();
            readonly ResearchExecutionProcess.DiagnosticTail _tail = new ResearchExecutionProcess.DiagnosticTail();
            readonly IntPtr _reader;
            IntPtr _writer;

            internal DiagnosticPipe(ref SecurityAttributes inherited)
            {
                if (!CreatePipe(out _reader, out _writer, ref inherited, 0))
                    throw Win32Failure("Cannot create a native research diagnostic pipe");
                if (!SetHandleInformation(_reader, Inherit, 0))
                {
                    IOException failure = Win32Failure("Cannot protect a native research diagnostic reader");
                    Dispose();
                    throw failure;
                }
            }

            internal IntPtr Writer => _writer;
            internal void CloseWriter()
            {
                Close(_writer);
                _writer = IntPtr.Zero;
            }

            internal bool ReadAvailable()
            {
                if (!PeekNamedPipe(_reader, IntPtr.Zero, 0, IntPtr.Zero, out uint available, IntPtr.Zero))
                {
                    int error = Marshal.GetLastWin32Error();
                    if (error == BrokenPipe || error == NoPipeData) return false;
                    throw Win32Failure("Cannot inspect a native research diagnostic pipe", error);
                }
                if (available == 0) return false;
                if (!ReadFile(_reader, _bytes, Math.Min((uint)_bytes.Length, available), out uint read, IntPtr.Zero))
                {
                    int error = Marshal.GetLastWin32Error();
                    if (error == BrokenPipe || error == NoPipeData) return false;
                    throw Win32Failure("Cannot read a native research diagnostic pipe", error);
                }
                int count = _decoder.GetChars(_bytes, 0, (int)read, _characters, 0, flush: false);
                _tail.Append(_characters, count);
                return read != 0;
            }

            internal string GetTail()
            {
                int count = _decoder.GetChars(_bytes, 0, 0, _characters, 0, flush: true);
                _tail.Append(_characters, count);
                return _tail.Text;
            }

            public void Dispose()
            {
                CloseWriter();
                Close(_reader);
            }
        }

        [StructLayout(LayoutKind.Sequential)]
        struct SecurityAttributes
        {
            internal int Length;
            internal IntPtr SecurityDescriptor;
            internal int InheritHandle;
        }

        [StructLayout(LayoutKind.Sequential)]
        struct StartupInfo
        {
            internal uint Size;
            internal IntPtr Reserved, Desktop, Title;
            internal uint X, Y, XSize, YSize, XCountChars, YCountChars, FillAttribute, Flags;
            internal ushort ShowWindow, ReservedByteCount;
            internal IntPtr ReservedBytes, StandardInput, StandardOutput, StandardError;
        }

        [StructLayout(LayoutKind.Sequential)]
        struct StartupInfoEx
        {
            internal StartupInfo Startup;
            internal IntPtr Attributes;
        }

        [StructLayout(LayoutKind.Sequential)]
        struct ProcessInformation
        {
            internal IntPtr Process, Thread;
            internal uint ProcessId, ThreadId;
        }

        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool CreatePipe(out IntPtr read, out IntPtr write, ref SecurityAttributes attributes, uint size);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool SetHandleInformation(IntPtr handle, uint mask, uint flags);
        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode, ExactSpelling = true)]
        static extern IntPtr CreateFileW(string path, uint access, uint shareMode, ref SecurityAttributes attributes,
            uint creation, uint flags, IntPtr template);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool InitializeProcThreadAttributeList(IntPtr list, int count, int flags, ref UIntPtr size);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool UpdateProcThreadAttribute(IntPtr list, uint flags, UIntPtr attribute, IntPtr value, UIntPtr size,
            IntPtr previousValue, IntPtr returnSize);
        [DllImport("kernel32.dll")]
        static extern void DeleteProcThreadAttributeList(IntPtr list);
        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode, ExactSpelling = true)]
        static extern bool CreateProcessW(string application, IntPtr arguments, IntPtr processAttributes,
            IntPtr threadAttributes, bool inheritHandles, uint flags, IntPtr environment, string workingDirectory,
            ref StartupInfoEx startup, out ProcessInformation process);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool PeekNamedPipe(IntPtr pipe, IntPtr buffer, uint bufferSize, IntPtr read,
            out uint available, IntPtr remaining);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool ReadFile(IntPtr file, [Out] byte[] buffer, uint requested, out uint read, IntPtr overlapped);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool GetExitCodeProcess(IntPtr process, out uint exitCode);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool TerminateProcess(IntPtr process, uint exitCode);
        [DllImport("kernel32.dll")]
        static extern bool CloseHandle(IntPtr handle);
    }
}
