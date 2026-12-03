# W4-61/62 implementation admission and early review

The [execution and fine-import contract](../science/W4_RESEARCH_EXECUTION_CONTRACT.md) at `49930ab` admits both changes from `cb84d31`. W4-63 still owns integrated verification and package acceptance. This review inspected the two workers' initial working files while implementation was underway.

| Inspected change | Finding and follow-through |
|---|---|
| W4-61, `ResearchExecutionRuntime.cs` | Executable and DLL SHA-256, full and short revision, compiler and private directory match the [verified MSVC runtime](W4_CONTROLLED_VERIFIED_RUNTIME.md). The helper reads and copies from verified, write-excluding handles. The verifier should check the shipping layout and the actual handles used at launch. |
| W4-61, `ResearchExecutionScenario.cs` | Staging hashes the copied bytes, rejects duplicate properties and identifies controlled versus standalone input. Initial code retained family, depth, light mode, horizon and case ID. The worker received the requirement to compare complete submitted semantics against the embedded result, including a changed forcing value under the same case/profile. Plant serialization fills omitted initial parameters and associated provenance. A valid DAT-0 result has one snapshot and zero daily records. |
| W4-62, `ResearchRunImporter.cs` | The initial diff replaces the gzip decoded `MemoryStream` with a streaming decoder. The earlier raw reader already streamed JSON. The new path checks gzip length/checksum and both byte identities. The worker received the requirement to bound retained fields and reject duplicate decoded property names even inside skipped diagnostics. |

W4-63 should exercise a late cancel against a previously loaded run, a failing or zero-byte output, a changed embedded forcing value, a duplicate escaped key in a skipped array element, and a complete archived depth-4 file through the normal player. Compare exact source/payload hashes and representative native states, events, fluxes and exports. Record peak memory with the fixture identity. The [accepted visual/player handoff](W4_RESEARCH_VISUAL_ACCEPTANCE.md) supplies the compatibility baseline.

No experiment or Unity build ran in this review. The early diffs show no numerical model change requiring fresh scientific validation. Final acceptance depends on the integrated evidence. Any change to model equations, unit basis or refinement classification would require separate scientific review. External depth-5 execution, exact publication inputs and empirical BIO holds retain their named owners.
