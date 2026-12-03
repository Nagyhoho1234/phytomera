# TLS observation seeds

Scanner JSON can include an `observation_seed` for synthetic TLS point returns. Supply it as an unquoted decimal integer from `0` through `18446744073709551615`. Both endpoints are supported. Integer-valued floats such as `42.0`, strings, booleans, null and values outside the range fail validation. When the option is omitted, the scan uses the biological seed supplied by the existing caller.

```json
{
  "positions": [[2, 0, 1], [0, 2, 1]],
  "target": [0, 0, 0.7],
  "angular_step_deg": 0.75,
  "fov_deg": 40,
  "dropout": 0.2,
  "range_noise_m": 0.003,
  "observation_seed": 18446744073709551615
}
```

The override controls dropout and range noise for the existing ordered ray grid. Changing it can change which returns are sampled, their position along each ray and the range-dependent intensity. Organ IDs and classes still identify the first-hit surfaces. With zero dropout and zero range noise, the output is seed invariant. Matching seeds reproduce observations for the same mesh and scanner configuration. Across different plants, using the same observation seed pairs the random draws for matching ray indices while preserving differences in their surfaces.

The scanner option is separate from the run specification. Scanning committed geometry leaves the simulation frames, state hashes and parameter provenance intact. Comparison manifests can keep the requested scanner configuration and the acknowledged seed alongside point and scan statistics outputs.

The `cropsim scan` success summary and `cs_scan_stats` report the top-level `effective_observation_seed` as an exact integer for results published with an explicit override. The key is absent for legacy fallback. The C ABI still reports scanner option validation through the asynchronous job status and its last-error message. Before any successful explicitly seeded result, statistics omit the acknowledgment. A failed or cancelled explicit scan preserves any prior published points and their acknowledgment. The original `scanner` field in C ABI statistics echoes the input configuration.

Semantic seed validation reports `/observation_seed: expected an integer in [0, 18446744073709551615]`. A scanner document that fails JSON syntax or cannot represent its numbers can fail during parsing.
