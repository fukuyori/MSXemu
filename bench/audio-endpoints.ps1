# Read-only Windows default endpoints; does not identify Sigma's opened stream.
# MIT copyright 2026 fukuyori. Copied from the existing audio-loss probe.
param([Parameter(Mandatory=$true)][string]$OutputFile)
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
// Read-only Core Audio COM declarations checked against Microsoft's mmdeviceapi.h.
[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface TraceEnumerator {
 void EnumAudioEndpoints(int flow, uint mask, out IntPtr devices);
 void GetDefaultAudioEndpoint(int flow, int role, out TraceDevice device);
}
[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface TraceDevice {
 void Activate(ref Guid iid, uint context, IntPtr parameters, out IntPtr instance);
 void OpenPropertyStore(uint access, out IntPtr properties);
 void GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
 void GetState(out uint state);
}
public static class TraceEndpoints {
 public static string Get(int role) {
  object instance=Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")));
  TraceDevice device=null;
  try { ((TraceEnumerator)instance).GetDefaultAudioEndpoint(0, role, out device); string id; device.GetId(out id); return id; }
  finally { if(device!=null) Marshal.ReleaseComObject(device); Marshal.ReleaseComObject(instance); }
 }
}
"@
$endpoints=Get-PnpDevice -Class AudioEndpoint -PresentOnly
$roleNames=@('console','multimedia','communications')
$results=foreach($role in 0..2){
 $endpointId=[TraceEndpoints]::Get($role)
 $match=$endpoints | Where-Object { $_.InstanceId.EndsWith($endpointId,[StringComparison]::OrdinalIgnoreCase) }
 [pscustomobject]@{role=$roleNames[$role];id=$endpointId;name=$match.FriendlyName;observed_at=(Get-Date -Format o)}
}
$results | ConvertTo-Json | Set-Content -LiteralPath $OutputFile -Encoding utf8
$results | Format-Table role,name
