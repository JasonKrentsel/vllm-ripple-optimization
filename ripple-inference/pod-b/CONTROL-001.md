# Pod B width-7 control

Run `pod-b-fp8-width7-control-001` passed the four feature probes, strict independent near-limit C2 capacity, and all three selected speed groups. It was stopped cleanly after final evidence capture. The continuous sampled whole-device peak was **67,760,488,448 bytes**; startup from empty generated caches took996.243 seconds. Sampling cannot rule out shorter unobserved allocation peaks.

The capacity inputs match the preserved A fixture:128,992 and128,991 prompt tokens,2,048 forced output tokens per request,131,072 total window. Decode intervals intersected for14.396 seconds, with54 correlated samples showing two running requests and zero measured preemptions. This forced-length capacity check is not an answer-quality benchmark.

| Frozen group | Primary measured output rate | Qualification |
|---|---:|---|
| General short C1 |176.040 tokens/s|Exact answer, natural completion, strict stream and cache gates passed|
| General short C2 |306.002 aggregate tokens/s|Both answers correct;28.208-second phase overlap; strict gates passed|
| Scheduling reasoning C1 |96.229 reasoning tokens/s|Optimal feasible schedule independently verified; natural completion; strict gates passed|

General rates count output after the first burst; reasoning rates count only fully interior reasoning intervals. C2 aggregation divides counted output by the union of active intervals. These are single-trial control observations, not a width15 gain or a cross-pod comparison. Raw request, stream, usage, speculation, telemetry and frozen-input records are under `../results/pod-b-fp8-width7-control-001/`.

The original restored156-file input TAR omitted `matrix-plan-003/README.md`, while its pinned package manifest requires that file. The initial speed preflight correctly refused before sending requests. The original4,927-byte README was restored with SHA256`cb629c16ce299a2bbf781b78f112e2fa800204608c0b119c88b1c277071a19aa`; the complete package verifier then passed. The original TAR and failed attempt remain unchanged. Separate `inputs-supplement-readme001.tar/.json` records preserve the missing bytes. Controller retry002 reused hashed passing feature/capacity evidence and then ran all three speed groups. No package check was bypassed.

Archive transport SHA256 is `ea39bd8214f201e2fbd8c715ad351e4407ddf2171b9428f0e9cd852e0bfda1d4`;177 files were verified and extracted locally. The actual private API credential was checked against every archived file and was absent. Model weights, wheelhouse and secrets remain outside Git.
