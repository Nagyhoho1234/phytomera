# Spike S1 results (WP-03): Unity project + native plug-in

Date 2026-12-02. Unity 6000.3.28f1, URP 17.3.0, MSVC 14.51 (VS 2026), stub DLL built with the `Visual Studio 18 2026` generator, static CRT.

| Item | Result |
|---|---|
| Project created in batch mode (`-createProject`), `ProjectSetup.Configure` via `-executeMethod`, exit 0 | PASS |
| Setup contents: URP asset + renderer, linear, D3D12 then D3D11, .NET Standard 2.1, unsafe, ForceText, Visible Meta Files, company/product | PASS |
| EditMode tests (8): load/call/unload, reload x20 (module unmapped afterwards), hot reload A -> B in one Editor process, overwrite of source DLL while loaded (shadow copy), lease tracking, version mismatch refuses to bind, log callbacks from worker threads (delegate and UnmanagedCallersOnly) | 8/8 PASS |
| Mono player: spike run, exit 0, NVIDIA RTX A2000 12GB, D3D12 | PASS |
| IL2CPP player built with MSVC 14.51 (first attempt, no fallback needed), spike run, exit 0 | PASS |
| Project opened and IL2CPP player built through the real path `E:\Paradicsom_fejlődés\software\unity\CropSim` (non-ASCII junction target) | works (setup exit 0, build Succeeded) |

## Measured (player, batchmode, D3D12, RTX A2000)

| | Mono | IL2CPP |
|---|---|---|
| LoadLibrary + bind + ABI check | 63 ms | 28 ms |
| `cs_debug_make_points` 1 M (16 MB, stub) | 37 ms | 26 ms |
| `GraphicsBuffer.SetData(NativeArray)` 1 M | 8.2 ms | 5.7 ms |
| `Mesh` upload (vertex 1 M + 4 MB index, Points topology) | 15.6 ms | 6.1 ms |
| 100 worker-thread log calls issued | 5.1 ms | 2.2 ms |
| Callbacks received / from non-main threads | 100 / 100 | 100 / 100 |
| Avg frame with 1 M points drawn twice (mesh + `RenderPrimitives`) | 0.09 ms (batch loop, no vsync; not a GPU measure) | 0.6 ms |

JSON: `out\logs\s1_mono.json`, `out\logs\s1_il2cpp.json`.

## Findings (for ADR-15 / ADR-16)

1. **IL2CPP works with MSVC 14.51** (Unity log shows MsPDBSrv 14.51). The 14.44 fallback was not needed. ADR-15 can move to Accepted: release players use IL2CPP.
2. **Function-pointer interop works in both back ends**: `delegate* unmanaged[Cdecl]` table filled with `GetProcAddress`, with `cs_set_log_callback(ctx, fn, user)` (ctx first) and all other wave-1 shapes.
3. **Log callbacks**: both `[MonoPInvokeCallback]` + `Marshal.GetFunctionPointerForDelegate` and `[UnmanagedCallersOnly]` (taking `&Method`) work on Mono (Editor and player) and IL2CPP, 100/100 from foreign threads. Caveat: Unity's netstandard 2.1 profile has `UnmanagedCallersOnlyAttribute` as an **internal** type (CS0122), so a local copy of the attribute with the same full name is declared in `UnmanagedCallersOnlyShim.cs`. Recommendation: keep the MonoPInvokeCallback delegate as the default (documented path), keep UCO as an option.
4. **Hot reload (ADR-16) confirmed**: shadow copy `Temp\CropSimNative\cropsim_native_<sha1>.dll`; `cs_context_destroy` + `FreeLibrary` leaves no mapped module (`GetModuleHandle` check), the source DLL can be overwritten while loaded, and the reloaded DLL reports the new build tag, all in one Editor process.
5. **Zero copy**: `ConvertExistingDataToNativeArray` + `AtomicSafetyHandle` (Editor) feeds `GraphicsBuffer.SetData`, `Mesh.SetVertexBufferData` directly; lease released right after the upload; open leases 0 afterwards.
6. Nit: the build prints "Function pointer types are not supported by the SerializationWeaver" for `NativeApiV0` fields (harmless, the struct is never serialized). The generator in WP-12 can add `[NonSerialized]` or keep the table out of Unity-serialized types.
7. Unity Editor log shows `[Licensing::Module] Error: Access token is unavailable; failed to update` on every run, but licensing still works (builds and tests run). The WP rule scan therefore only treats "No valid Unity Editor license" / "Unity has not been activated" as licence failure.
8. `Packages\manifest.json` must be written without a BOM (Windows PowerShell `Set-Content -Encoding UTF8` adds one and Package Manager rejects the file).
9. Not verified: the point shader uses `PSIZE`, which D3D ignores, so the mesh-topology points render at 1 px; screenshots were not taken (S1 is about interop, S2 covers rendering).
