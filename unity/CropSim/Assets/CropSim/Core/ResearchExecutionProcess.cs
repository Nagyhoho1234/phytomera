using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace CropSim.Core
{
    internal static class ResearchExecutionProcess
    {
        internal const int DiagnosticLimit = 4096;

        internal static (int exitCode, string stdout, string stderr) Run(
            ProcessStartInfo startInfo, CancellationToken cancellationToken)
        {
            if (Environment.OSVersion.Platform == PlatformID.Win32NT)
                return ResearchExecutionWindowsProcess.Run(startInfo, cancellationToken);
            using var process = new Process { StartInfo = startInfo };
            object gate = new object();
            bool started = false;
            void StopOwnedProcess()
            {
                lock (gate)
                {
                    if (!started || process.HasExited) return;
                    try { process.Kill(); }
                    catch (InvalidOperationException) when (process.HasExited) { }
                    catch (Win32Exception) when (process.HasExited) { }
                }
            }

            using var cancellation = cancellationToken.Register(StopOwnedProcess);
            try
            {
                lock (gate)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    if (!process.Start()) throw new IOException("The native research process did not start.");
                    started = true;
                }
                // Drain both streams concurrently, including when a diagnostic has a very long line.
                var stdout = DrainAsync(process.StandardOutput);
                var stderr = DrainAsync(process.StandardError);
                process.WaitForExit();
                Task.WhenAll(stdout, stderr).GetAwaiter().GetResult();
                cancellationToken.ThrowIfCancellationRequested();
                return (process.ExitCode, stdout.Result, stderr.Result);
            }
            catch (Win32Exception error)
            {
                throw new IOException("Cannot run the verified native research executable. " + error.Message, error);
            }
            finally
            {
                StopOwnedProcess();
                if (started) process.WaitForExit();
            }
        }

        static async Task<string> DrainAsync(StreamReader stream)
        {
            var tail = new DiagnosticTail();
            var buffer = new char[1024];
            int count;
            while ((count = await stream.ReadAsync(buffer, 0, buffer.Length).ConfigureAwait(false)) != 0)
            {
                tail.Append(buffer, count);
            }
            return tail.Text;
        }

        internal sealed class DiagnosticTail
        {
            readonly StringBuilder _text = new StringBuilder(DiagnosticLimit);

            internal void Append(char[] buffer, int count)
            {
                int retain = Math.Min(DiagnosticLimit, count);
                int excess = _text.Length + retain - DiagnosticLimit;
                if (excess > 0) _text.Remove(0, excess);
                _text.Append(buffer, count - retain, retain);
            }

            internal string Text => _text.ToString().Trim();
        }
    }
}
