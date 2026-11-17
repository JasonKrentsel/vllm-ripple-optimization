# Clean agentic saved-run analysis

Category rates use the frozen cumulative-usage analyzer. Failed tasks and incomplete phase coverage remain visible; a failed complete suite receives no overall ranking.

| Run | Concurrency | Category | Correct | Category qualified | Primary phase TPS | Measured/expected turns |512-window turns|Tools|c2 overlap s|
|---|---:|---|---:|---|---:|---:|---:|---:|---:|
| pod-b-fp8-width7-repeat-003 |1|coding|4/4|True|118.284|20/20|1|16|0.000|
| pod-b-fp8-width7-repeat-003 |1|general|2/4|False|unqualified|4/4|0|0|0.000|
| pod-b-fp8-width7-repeat-003 |1|reasoning|4/4|True|129.780|3/3|2|0|0.000|
| pod-b-fp8-width7-repeat-003 |2|coding|4/4|False|unqualified|16/16|2|12|0.000|
| pod-b-fp8-width7-repeat-003 |2|general|2/4|False|unqualified|4/4|0|0|0.106|
| pod-b-fp8-width7-repeat-003 |2|reasoning|4/4|False|unqualified|3/3|2|0|0.000|
| pod-b-fp8-width15-candidate-002 |1|coding|4/4|True|145.760|16/16|2|12|0.000|
| pod-b-fp8-width15-candidate-002 |1|general|2/4|False|unqualified|4/4|0|0|0.000|
| pod-b-fp8-width15-candidate-002 |1|reasoning|4/4|True|144.144|4/4|3|0|0.000|
| pod-b-fp8-width15-candidate-002 |2|coding|4/4|False|unqualified|16/16|2|12|0.000|
| pod-b-fp8-width15-candidate-002 |2|general|2/4|False|unqualified|4/4|0|0|0.069|
| pod-b-fp8-width15-candidate-002 |2|reasoning|3/4|False|unqualified|4/4|3|0|24.904|

Coding primary rates include assistant/tool-call output after each initial burst. Reasoning rates exclude boundary bursts and final answers. Numerator is measured cumulative-token deltas; denominator is the union of active output intervals. C2 rates are aggregate, not per-stream speed. Tool/prefill idle is excluded from this denominator and retained in task/suite-wall metrics in JSON. A category needs at least one512-token window under the frozen rule; qualification does not say every turn has a sustained512-token span.

Coding reasoning-only coverage is separately retained and may be incomplete. General short replies and failed strict-answer tasks are not promoted into a speed score. Whole-request speculative counters are not reasoning-phase acceptance. Cache reset occurs once before each entire suite; later tool-history prefixes may be reused. Category comparisons remain conditional on external server/model/template/default equivalence; actual initial payloads, tools, task/test inputs, feedback chains, raw accounting and source hashes are checked here.
