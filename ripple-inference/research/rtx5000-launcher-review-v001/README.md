# Portable launcher source review

The bounded CPU-only source review clears launcher SHA `7ec1b89f8d8db1f502bef4655496a8eb6bfae117b792bf5e3c36c974caf1449a` and package pins SHA `7bf26bc1be476b89cf11203aac00ee724a3e21a480a0af16459ca1c49db5ac0b`. The compatibility agent separately owns the launcher test suite. This review made no GPU calls and establishes no actual RTX PRO 5000 performance or capacity result.

The launcher binds the exact final028 319-file manifest, template and guard. It verifies the 19 model/tokenizer files and the recorded 199-distribution environment through the existing pinned helpers. The standard profile changes the utilization argument to reproduce the tested sizing budget; the fair profile additionally changes only the batch budget and long-prefill threshold. Both retain FP8 target KV, FP8 draft weights, BF16 draft KV, the memory guard, parser and loopback endpoint.

Six independent CPU cases cover both profiles at synthetic CUDA totals of 72 decimal GB, 72 GiB and 102 decimal GB. Every case requests exactly 66,794,182,411 bytes through the pinned `ceil(total * utilization)` formula, preserves the expected command/environment, uses a 3,600-second startup allowance, and disables only runtime expiry. The attached JSON records these calculations. No KV byte override changes the tested extensible allocation mode.

Fresh deployment/config/run paths are required. Model and source verification precede the launch. CUDA inventory runs in a short-lived child; a second NVML-only child checks the idle device before the non-CUDA guard starts. The launcher retains the guard PID, exact configuration hash and release identity, and does not stop unrelated processes or replace an existing listener.

The initial review found that a stale saved `ready` state could be accepted after abrupt guard death. The revised source checks the live `Popen` before every readiness loop and again after an authenticated local `/v1/models` response confirms the served model. That closes the finding. The key and authentication response errors are not written to the report.

The 70,000,000,000-byte guard remains sampled protection, not a hardware allocation limit. The portable sizing calculation preserves the tested requested budget, not every device-specific activation or driver allocation. Fresh target-device feature, independent dual-128K capacity and peak-memory checks remain necessary. No speed estimate for the 72GB device follows from these CPU checks.
