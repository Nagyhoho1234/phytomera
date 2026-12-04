using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Threading;
using Unity.Collections;
using Unity.Collections.LowLevel.Unsafe;
using UnityEngine.Rendering;
using Debug = UnityEngine.Debug;

namespace CropSim.Runtime
{
    public sealed class Slot
    {
        public NativeArray<byte> Data;
        public AsyncGPUReadbackRequest Request;
        public int Frame;
    }

    /// <summary>ffmpeg child process fed through stdin by a dedicated writer thread. The slot ring bounds the queue.</summary>
    public sealed class FfmpegSink : IDisposable
    {
        readonly NativeProcess _proc;
        readonly Thread _writer;
        readonly BlockingCollection<Slot> _queue = new BlockingCollection<Slot>(new ConcurrentQueue<Slot>());
        readonly Stopwatch _clock;
        public readonly ConcurrentQueue<Slot> Free = new ConcurrentQueue<Slot>();
        public volatile bool Failed;
        public string FailMessage;
        public volatile int Written;
        public double LastWriteSeconds;
        public readonly string Arguments;

        public FfmpegSink(string ffmpegExe, string arguments, Stopwatch clock)
        {
            Arguments = arguments;
            _clock = clock;
            _proc = NativeProcess.Start(ffmpegExe, arguments, true, line => Debug.Log("[ffmpeg] " + line));
            _writer = new Thread(WriteLoop) { IsBackground = true, Name = "ffmpeg-writer" };
            _writer.Start();
        }

        public void Enqueue(Slot s) => _queue.Add(s);

        unsafe void WriteLoop()
        {
            var stdin = _proc.StandardInput;
            foreach (var s in _queue.GetConsumingEnumerable())
            {
                try
                {
                    if (!Failed)
                    {
                        byte* p = (byte*)NativeArrayUnsafeUtility.GetUnsafeReadOnlyPtr(s.Data);
                        stdin.Write(new ReadOnlySpan<byte>(p, s.Data.Length));
                        Written++;
                        LastWriteSeconds = _clock.Elapsed.TotalSeconds;
                    }
                }
                catch (Exception e) { Failed = true; FailMessage = e.Message; }
                Free.Enqueue(s);
            }
            try { _proc.CloseStdin(); }
            catch (Exception e) { if (!Failed) { Failed = true; FailMessage = e.Message; } }
        }

        /// <summary>End of input; waits for the writer and for ffmpeg. Returns the ffmpeg exit code.</summary>
        public int Finish()
        {
            _queue.CompleteAdding();
            _writer.Join();
            if (!_proc.WaitForExit(180000)) { try { _proc.Kill(); } catch { } return -2; }
            return _proc.ExitCode;
        }

        public void Dispose() { try { if (!_proc.HasExited) _proc.Kill(); _proc.Dispose(); } catch { } }
    }
}
