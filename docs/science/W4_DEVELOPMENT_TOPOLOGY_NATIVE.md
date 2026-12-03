# W4-87 prescribed architecture native entry

`cropsim prescribed-architecture <scenario.json> [--out <result.json>]` evaluates the inclusive horizon in the [v1 scenario contract](W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md). Use the original scenario to replay a result. The command accepts only the v1 scenario schema. Results describe conditional organ counts and event histories.

The file reader caps input at 16 MiB. A lexical pass bounds container depth and unsigned integer tokens before JSON construction. The strict lexer verifies Unicode and the parser rejects duplicate decoded keys. The reducer validates the full graph, opening history, and run schedule before the CLI serializes output.

With `--out`, the CLI checks the destination's file type and compares its identity with the opened input's identity. It reuses the repository's same-directory atomic writer after complete serialization. The file mode emits no stdout. Without `--out`, the CLI writes the same complete UTF-8 result to stdout. Usage failures return 1, input validation failures return 2, and input/output failures return 3. Diagnostics go to stderr.

```powershell
& $privateCropsim prescribed-architecture $scenario --out $result
& $privateCropsim prescribed-architecture $scenario --out $replayed
Get-FileHash -Algorithm SHA256 $result, $replayed
```

Core and CLI source globs discover the new code, and the CLI registers its own subcommand. The shared integration request is the Python subprocess registration `cli.prescribed_architecture` in `tests/CMakeLists.txt`, with the private CLI target and repository fixture root passed to the parity harness. Use the [private toolchain and legacy regression commands](W4_DEVELOPMENT_TOPOLOGY_NATIVE_AUDIT.md#reproduction-and-compatibility-checks-for-w4-87) for integration verification.
