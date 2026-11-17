# Independent bench-v3-r2 review

**Cleared for integration and runtime validation.** No remaining blocker was found within the requested cumulative-token, phase-time union, task aggregation and matched-input scope. This is a CPU/code audit, not proof of GPU measurement accuracy or engine quality.

The original bench-v3 remains untouched. Review used an isolated copy under `work/reference-build/review-bench-v3-r2/snapshot`. All 46 CPU tests pass. The final reviewed comparator SHA-256 is `0ece5e77fc5a7b3c23c4ce2ed7159a17c9d41109db4826beb3e2d0d64a9b41c5`; Client SHA-256 is `b4a7fc885fdc6910f591219d0c473ab00b5841f46634b9d6b4874177ea9fe775`; strict analyzer SHA-256 is `50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd`.

Independent reproductions of the original four findings now behave correctly:

- A correct textual answer with missing final completion usage retains its quality pass, but completion count is absent, validation errors are recorded, and primary speed eligibility is false.
- A completion counter of `10**400` no longer crashes legacy division or discards the response. Raw stream/response artifacts survive; validated counts and rates are unavailable and cannot qualify.
- Nonfinite elapsed time produces explicit counter errors and unavailable phase rates; the task is ineligible. Negative/reversed times and invalid count types are also covered by the test suite.
- Changed workload, analyzer or fixture hashes and changed actual initial request payloads suppress paired comparisons. Identical artifacts relocated between paths still match, including lexical dot segments. Engine/model aliases and the SGLang speculation-statistics extension are recorded allowed differences.

For valid data, cumulative deltas exclude the first burst, duplicate counts do not multiply tokens, and reasoning interiors exclude mixed/boundary events. The aggregator unions actual eligible intervals rather than summing overlapping request durations. Failed, capped, short and instrumentation-invalid cases remain visible and cannot enter the qualified ranking. Whole-request speculative counters remain whole-request measurements, not reasoning-only acceptance claims.

The local tokenizer/template and effective server defaults still need runtime evidence of equivalence; accepting different model aliases does not establish that both aliases serve the same weights or template. Client event timing measures delivered cumulative counts, not individual token device timestamps. Preserve these qualifications in the final benchmark report.

Detailed repro artifacts and the 46-test log are in the owned review directory; the original findings remain in [BENCH-V3-REVIEW.md](BENCH-V3-REVIEW.md).
