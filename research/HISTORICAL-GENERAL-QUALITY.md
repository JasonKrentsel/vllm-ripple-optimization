# Historical general-task quality audit

The observed failures are **genuine answer errors, not ambiguous oracles or formatting-only false negatives**. No historical result, checker or prompt was changed.

| Archived run | General tasks passed | Failed tasks |
|---|---:|---|
| vLLM004 / agentic-tuning-c1-001 | 2 / 4 | Field projection; UTC ordering |
| SGLang003 / agentic-v2-c1 | 3 / 4 | UTC ordering |
| SGLang003 / agentic-v2-c2 | 3 / 4 | UTC ordering |

For **field projection**, the prompt explicitly selects records that are both enabled and west, sorted by name. The only valid rows are `ash:Bo` and `iris:Li`. vLLM004 returned `ash:Bo` and `birch:Ada`; birch belongs to the east region and iris was omitted. Both SGLang runs returned the correct rows. Independently parsing the record attributes and filtering/sorting confirms the existing expected answer.

For **UTC ordering**, the independently converted times are A=08:00Z, C=08:15Z, B=08:30Z and D=08:45Z, so the unique expected order is `A,C,B,D`. All three runs returned exactly the same final text. It states the correct individual UTC conversions but concludes with the wrong order `A, C, D, B`. It also violates the explicit request for comma-separated IDs without spaces or other text. Even a grader that ignored the extra prose and formatting would still encounter a substantive ordering error.

The exact-string check strips outer whitespace and then compares the final content with the expected string. That strictness matches these prompts' explicit output formats. The UTC values were independently checked with Python timezone-aware datetimes; the projection answer was independently reconstructed from the input records. Actual saved request messages exactly match the frozen task prompts, and recomputing the check reproduces all twelve original general-task verdicts.

These failures stopped normally after only 9 or 42 output tokens under a 1,024-token cap, with completed transport, no recorded error and no exposed reasoning text. A larger output cap does not explain or remedy these particular historical mistakes. Whether a different thinking mode or deployment improves them requires a new, separately recorded experiment; changing the prompt or grader retroactively would invalidate the original comparison.

This small sample supports reporting a quality difference on field projection and a shared UTC-order failure. It does not isolate engine causality, establish broad model quality, or show that an inference API feature is unsupported. Preserve the original failures alongside current candidate results. The companion JSON records final answers, independent oracle values, hashes and twelve per-case verdicts; no private reasoning transcript is reproduced.
