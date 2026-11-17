# Comparator v002: verified served-name aliases

`work/speed-compare-v002/` adds a local metadata identity check to the frozen v001 comparator. It preserves the original workload, quality, memory, concurrency, and reasoning-window checks. It does not modify the benchmark harness or contact a server.

```text
python speed-compare-v002/compare_speed.py RUN_A RUN_B --output NEW_DIRECTORY --server-inputs-a A/inputs-manifest.json --server-inputs-b B/inputs-manifest.json --model-manifest environment/models.lock.json
```

Different `payload.model` names are permitted only after all these checks pass:

1. Each supplied server-input file's bytes match the SHA256 recorded as that run's `server_manifest` in the benchmark manifest.
2. Both server-input files record one unambiguous, identical `models.lock.json` hash.
3. The supplied common model manifest's bytes match that hash.
4. The common manifest contains exactly one `RedHatAI/Ripple-65B-Preview-NVFP4` target at revision `b23d6f294102d2266a77f166bd0a35574579810b`.
5. Its target tokenizer-file hashes match both recorded benchmark tokenizer hashes.

Only the model-name field is additionally ignored after this gate passes. Prompts, output caps, temperature, other sampling settings, measurement code, and all existing controls must still match. The alias difference and proof are explicit in JSON and Markdown. Missing, altered, inconsistent, or wrong-target evidence suppresses comparison ratios. No manual assertion bypass is provided.

This verifies the recorded metadata chain. It does not rehash large model shards or prove which bytes a live process loaded. Existing deployment verification remains necessary. Identical lock hashes also preserve the recorded draft manifest, including in a speculation-off control that retains the same lock file.

Six new focused tests passed alongside the ten original tests: valid identity, tampered server inputs, tampered common model manifest, wrong target revision, wrong repository/tokenizer, and missing or ambiguous proof. Total: **16 CPU tests passed**. Frozen comparator v001 and the root repository were not changed.
