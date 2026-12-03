using System;
using System.IO;
using System.Runtime.InteropServices;

namespace CropSim.Core
{
    static class ResearchDiskSpace
    {
        internal static long? AvailableStagingBytes(string outputDirectory)
        {
            if (string.IsNullOrWhiteSpace(outputDirectory)) return null;
            try
            {
                // A new staging directory may not exist yet. Query its nearest existing directory
                // so a mounted volume or redirected output path uses the correct filesystem.
                var location = new DirectoryInfo(ResearchExecution.RunDirectory(outputDirectory));
                while (location != null)
                {
                    try
                    {
                        if ((File.GetAttributes(location.FullName) & FileAttributes.Directory) == 0) return null;
                        return Query(location.FullName);
                    }
                    catch (FileNotFoundException) { }
                    catch (DirectoryNotFoundException) { }
                    location = location.Parent;
                }
            }
            catch (Exception error) when (error is IOException || error is UnauthorizedAccessException
                || error is ArgumentException || error is NotSupportedException || error is DllNotFoundException
                || error is EntryPointNotFoundException)
            {
                return null;
            }
            return null;
        }

        static long? Query(string directory)
        {
            if (Environment.OSVersion.Platform == PlatformID.Win32NT)
            {
                if (directory.StartsWith("\\\\", StringComparison.Ordinal)
                    && !directory.EndsWith("\\", StringComparison.Ordinal)) directory += "\\";
                if (!GetDiskFreeSpaceExW(directory, out ulong available, IntPtr.Zero, IntPtr.Zero)) return null;
                return (long)Math.Min(available, (ulong)long.MaxValue);
            }
#if ENABLE_IL2CPP
            return null;
#else
            return new DriveInfo(directory).AvailableFreeSpace;
#endif
        }

        // Windows IL2CPP does not implement DriveInfo's internal drive-format call.
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        static extern bool GetDiskFreeSpaceExW(string directory, out ulong availableBytes,
            IntPtr totalBytes, IntPtr totalFreeBytes);
    }
}
