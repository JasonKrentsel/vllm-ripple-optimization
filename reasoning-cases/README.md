# Natural reasoning cases v1

Three original, deterministic mathematical tasks for the Ripple reasoning-speed comparison. They require counting, constrained planning, or modular calculation. Prompts do not request a minimum number of tokens, repeated work, padded text, or an artificially long chain. They request compact final JSON in prose; **do not attach `response_format` or constrained-decoding machinery to these natural reasoning trials.** Keep the normal reasoning-capable chat template/parser.

Actual reasoning length is unmeasured. The tasks are intended to elicit substantial natural reasoning, but no prompt can guarantee 3K–12K reasoning tokens or correctness. Report the observed length. A short completed answer remains a short-task result; do not relabel it as a long block. If all complete too quickly, create a separately versioned harder case rather than altering a fixture mid-comparison. The output budget is16384 tokens per request, covering reasoning and final output. Let EOS end the request naturally. `finish_reason=length` is **inconclusive**, even if a plausible answer appears near the limit.

## Interface

`tasks.json` has top-level `schema_version`, `dataset_id`, and `tasks`. Each task includes:

- `id`, `category:"reasoning"`, `style`, `messages`;
- `max_tokens:16384`, `temperature:0`, `seed:42`;
- `parameters`, `answer_schema`, and `oracle` for offline audit only.

Send only `messages` and the selected common sampling/output settings to the model. Do not put oracle metadata or expected answers in the prompt. The schema is documentation for offline checking, not a request to enable constrained generation. If the experiment uses nonzero temperature, save that intentional change and keep the settings paired across engines/speculation states.

```text
python oracle.py list
python oracle.py self-test
python oracle.py expected all
python oracle.py check reasoning_resource_schedule --answer-file final.txt --finish-reason stop
```

`final.txt` contains final assistant content, not the complete SSE transcript or hidden reasoning. The parser accepts plain JSON, fenced JSON, or one JSON object after brief prose. Multiple objects, missing fields, wrong types, and wrong answers fail. Successful validation emits JSON with `pass:true`, `status:"pass"`, and `reason`. Exit codes:0 pass,1 fail,2 inconclusive. `length` and unexpected finish reasons are inconclusive. The pure-Python module can also be imported and called with `check(task, final_text, finish_reason)`.

The local Windows CPU interpreter used for validation is `C:/Users/Jason/AppData/Local/Python/bin/python.exe`. The oracle uses only the standard library and makes no network calls, executes no answer-supplied code, and needs no GPU.

## Answers and independent checks

| Task | Exact result | Oracle and cross-check |
|---|---|---|
| `reasoning_domino_profile` | `{"total_tilings":661,"exactly_8_vertical":223}` | First-empty-cell bitmask polynomial recursion; independent column-frontier transfer DP agrees on every vertical-count coefficient. |
| `reasoning_resource_schedule` | Minimum makespan18; any feasible optimal schedule accepted | Exact event-state DP allows intentional idling. A separate breadth-first search allows starts at every integer time and also returns18. Interval validation independently checks submitted precedence, workers, power, and makespan. |
| `reasoning_modular_minimum` | `{"smallest_n":4881525,"solutions_in_period":16}` | Enumerates modular square roots and CRT combinations. An arithmetic-progression sieve independently finds the same full set of solutions. |

One optimal scheduling witness is `A:0, B:0, C:3, D:4, E:5, F:8, G:5, H:9, I:12, J:13, K:15`. The validator does not require this witness. The board and all congruence parameters appear explicitly in each prompt and again in machine-readable metadata.

## Measuring speculation during reasoning

Run paired speculation-on/off trials for the same fixture and settings, at concurrency1 first; concurrency2 is a separate throughput condition. Compare validated natural completions. Preserve failures and limits rather than scoring every emitted token as successful work. Run at least one repeat when time allows; deterministic sampling does not make runtime timing deterministic or prove identical floating-point trajectories across backends.

Report whole-request output tokens/second and the continuous reasoning-block rate separately. Use actual token/usage counts rather than counting SSE chunks. A phase rate should span a sufficiently long interior interval of reasoning, exclude phase-boundary bursts, and retain the timing method. Report final-output tokens separately where the engine exposes the split. Keep prompt prefill, first-token latency, total elapsed completion time, reasoning-token count and correctness next to the rate.

Keep proposed/verified/accepted draft tokens and speculative steps, with their engine-specific denominators. Unless metrics are explicitly scoped to reasoning intervals, label acceptance as **request-level**; do not assign a whole-request acceptance ratio to the reasoning phase. A longer reasoning trace after enabling speculation is not a speedup by itself. Record both output rate and the amount of valid completed work.

No GPU experiments or server changes were performed while constructing these fixtures.
