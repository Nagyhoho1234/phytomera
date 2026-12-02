# Process-scoped only: child tools inherit quiet Windows failure handling.
# Diagnostics and nonzero exit codes remain available to the invoking script.
if ($env:OS -eq 'Windows_NT') {
  if (-not ('CropSim.ProcessErrorMode' -as [type])) {
    Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
namespace CropSim {
  public static class ProcessErrorMode {
    [DllImport("kernel32.dll")]
    public static extern uint SetErrorMode(uint mode);
  }
}
'@
  }
  $null = [CropSim.ProcessErrorMode]::SetErrorMode(0x8003)
}
