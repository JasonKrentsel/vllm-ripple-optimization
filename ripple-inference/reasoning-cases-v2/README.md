# Natural reasoning cases v2

This is a **separate dataset**, `ripple-natural-reasoning-v2`, created after the first two v1 cases reached the16384-token limit. Preserve those original cases and results. Do not replace capped v1 records, pool v1/v2 as identical tasks, or compare a v2 speculation-on result with a v1 speculation-off result.

Two smaller tasks prioritize correct natural completion:

| ID | Task | Exact answer |
|---|---|---|
| `reasoning_v2_assignment_6x6` | Minimum-cost bijection between six workers and six tasks | Unique minimum78; A→6, B→4, C→5, D→1, E→2, F→3. |
| `reasoning_v2_schedule_6jobs` | Six jobs with precedence, two workers and shared power | Minimum makespan12; any feasible optimal schedule is accepted. Example starts A0,B0,C3,D5,E5,F9. |

The assignment oracle enumerates all720 permutations and asserts a unique minimum; an independent subset dynamic program agrees. The next-best cost is79. A sequential row-minimum greedy allocation costs82, so the validator requires global optimality rather than a greedy answer. The scheduling oracle uses event-state DP with intentional idling and is independently checked by an integer-time BFS; a separate interval validator checks the submitted witness.

The goal is a useful natural reasoning block, potentially3K–10K tokens, **not a promised length**. Neither prompt asks for verbosity, repeated calculations or a minimum token count. The scheduling case may be a shorter completion control. Keep `max_tokens=16384`, allow natural EOS, and label `finish_reason=length` inconclusive even if an apparent answer is present. Actual length and correctness must be measured.

Interface matches v1: `tasks.json` contains top-level `schema_version`, `dataset_id`, `tasks`; each task has `id`, `category`, `messages`, `max_tokens`, `temperature`, `seed`, `parameters`, `answer_schema`, `oracle`. Send only messages plus the common sampling/output settings. The schema is for offline validation; do not enable `response_format` for these natural reasoning trials.

```text
python oracle.py list
python oracle.py self-test
python oracle.py expected all
python oracle.py check reasoning_v2_assignment_6x6 --answer-file final.txt --finish-reason stop
```

The standalone standard-library oracle accepts final assistant text containing one plain/fenced JSON object. It returns JSON `pass`, `status`, `reason`; exit0=pass,1=fail,2=inconclusive. It executes no answer-provided code, uses no GPU/network, and needs no v1 files. Local CPU self-tests pass, including both independent optimum checks, valid witnesses, malformed/incorrect witnesses, duplicate objects and capped completions.

Run new paired v2 speculation-on/off trials with identical messages and settings, preserving task/oracle/tokenizer/measurement hashes. Report correctness, natural reasoning-token count, interior reasoning output tokens/second, overall output tokens/second and request-level draft metrics. Do not describe request-level acceptance as reasoning-specific without phase-scoped counters. Keep capped/failed runs visible and unqualified; count only verified natural completions when claiming completed-work speedups.
