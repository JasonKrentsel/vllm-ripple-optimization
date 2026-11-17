# SGLang002 assessment

Feature smoke passed with measured DFlash verification and acceptance. Explicit thinking-prefill plus JSON schema passed the short arithmetic probe (6668): 90 completion tokens, 19 verification rounds and 71 verifier-accepted draft tokens. Direct JSON produced an incorrect arithmetic result. This is a quality failure, separate from JSON schema validity.

Two simultaneous independent 128K contexts did not pass. One request was aborted by the scheduler's logical KV allocation gate; the other completed. This is not evidence of two-request capacity. Full-run sampled NVML peak was 69,782,011,904 bytes, below the 70,000,000,000-byte limit. The eager configuration is not eligible to win the speed comparison.

The supervisor was deliberately stopped by the primary agent after collecting results. Exit code -9 on the stop is not an unexpected server failure. Candidate003 tests configured CUDA graphs, three scheduler request slots and 1024-token prefill chunks; its actual capacity workload remains two requests. No three-request 128K capacity claim is intended.
