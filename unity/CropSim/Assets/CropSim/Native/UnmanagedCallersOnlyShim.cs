#if CROPSIM_UNMANAGED_CALLERS_ONLY
// Unity's netstandard2.1 profile ships UnmanagedCallersOnlyAttribute as an internal type, so we declare our own
// copy (same full name) in this assembly. Whether the runtime honours it is tested by spike S1.
namespace System.Runtime.InteropServices
{
    [AttributeUsage(AttributeTargets.Method, Inherited = false)]
    internal sealed class UnmanagedCallersOnlyAttribute : Attribute
    {
        public Type[] CallConvs;
        public string EntryPoint;
    }
}
#endif