using CropSim.Native;
using UnityEditor;
using UnityEngine;

namespace CropSim.Editor
{
    /// <summary>Editor-side owner of the shared native core, with the Reload menu and domain reload hooks (R18).</summary>
    [InitializeOnLoad]
    public static class NativeEditorHost
    {
        public static NativeCore Core { get; private set; }

        static NativeEditorHost()
        {
            AssemblyReloadEvents.beforeAssemblyReload += Unload;
            EditorApplication.quitting += Unload;
        }

        public static NativeCore EnsureLoaded()
        {
            if (Core == null || !Core.IsLoaded)
                Core = NativeCore.Load(NativePaths.ResolveDll(), NativePaths.ShadowDir);
            return Core;
        }

        public static void Unload()
        {
            if (Core != null) { Core.Dispose(); Core = null; }
        }

        [MenuItem("CropSim/Reload Native Core")]
        public static void Reload()
        {
            Unload();
            var c = EnsureLoaded();
            Debug.Log("[CropSim] native core reloaded: " + c.BuildInfoJson + " from " + c.SourcePath);
        }
    }
}