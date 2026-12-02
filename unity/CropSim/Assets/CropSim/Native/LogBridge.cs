using System;
using System.Collections.Concurrent;
using System.Runtime.InteropServices;
using System.Threading;
using AOT;

namespace CropSim.Native
{
    public struct LogEntry
    {
        public int Level;
        public string Logger;
        public string Message;
        public int ThreadId;
    }

    /// <summary>
    /// Receives cs_log_fn callbacks (possibly from native worker threads) and queues them for the main thread.
    /// Two back ends: a delegate marshalled with [MonoPInvokeCallback], and [UnmanagedCallersOnly] (spike S1 decides).
    /// </summary>
    public static unsafe class LogBridge
    {
        public enum Mode { MonoPInvokeDelegate, UnmanagedCallersOnly }

        delegate void LogFn(IntPtr user, int level, IntPtr logger, IntPtr message);
        static LogFn s_delegate;                       // held so the thunk stays alive
        static readonly ConcurrentQueue<LogEntry> s_queue = new ConcurrentQueue<LogEntry>();
        static int s_received;
        public static int Received => Volatile.Read(ref s_received);
        public static int ReceivedFromOtherThreads;
        public static int MainThreadId = -1;

        public static void ResetCounters() { Volatile.Write(ref s_received, 0); ReceivedFromOtherThreads = 0; while (s_queue.TryDequeue(out _)) { } }

        static void Enqueue(int level, IntPtr logger, IntPtr message)
        {
            Interlocked.Increment(ref s_received);
            int tid = Thread.CurrentThread.ManagedThreadId;
            if (tid != MainThreadId) Interlocked.Increment(ref ReceivedFromOtherThreads);
            s_queue.Enqueue(new LogEntry
            {
                Level = level,
                Logger = Marshal.PtrToStringUTF8(logger),
                Message = Marshal.PtrToStringUTF8(message),
                ThreadId = tid
            });
        }

        [MonoPInvokeCallback(typeof(LogFn))]
        static void OnLogDelegate(IntPtr user, int level, IntPtr logger, IntPtr message) => Enqueue(level, logger, message);

#if CROPSIM_UNMANAGED_CALLERS_ONLY
        [System.Runtime.InteropServices.UnmanagedCallersOnly(CallConvs = new[] { typeof(System.Runtime.CompilerServices.CallConvCdecl) })]
        static void OnLogUnmanaged(IntPtr user, int level, IntPtr logger, IntPtr message) => Enqueue(level, logger, message);
#endif

        public static bool IsModeSupportedAtCompileTime(Mode m)
        {
#if CROPSIM_UNMANAGED_CALLERS_ONLY
            return true;
#else
            return m == Mode.MonoPInvokeDelegate;
#endif
        }

        public static void Install(NativeCore core, IntPtr ctx, Mode mode)
        {
            IntPtr fn;
            if (mode == Mode.MonoPInvokeDelegate)
            {
                s_delegate = OnLogDelegate;
                fn = Marshal.GetFunctionPointerForDelegate(s_delegate);
            }
            else
            {
#if CROPSIM_UNMANAGED_CALLERS_ONLY
                fn = (IntPtr)(delegate* unmanaged[Cdecl]<IntPtr, int, IntPtr, IntPtr, void>)&OnLogUnmanaged;
#else
                throw new NotSupportedException("UnmanagedCallersOnly not compiled in");
#endif
            }
            int st = core.Api.cs_set_log_callback(ctx, fn, IntPtr.Zero);
            if (st != 0) throw new InvalidOperationException("cs_set_log_callback failed: " + st);
        }

        /// <summary>Main thread: drain queued entries.</summary>
        public static int Drain(Action<LogEntry> sink)
        {
            int n = 0;
            while (s_queue.TryDequeue(out var e)) { sink?.Invoke(e); n++; }
            return n;
        }
    }
}