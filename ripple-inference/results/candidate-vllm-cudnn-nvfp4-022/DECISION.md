# cuDNN NVFP4 trial: do not promote

022 replaces only the target NVFP4 linear dispatch with `flashinfer_cudnn`, with isolated generated caches. Target/draft FP8 projections remain on their prior backend. The exact model, vLLM, dependency and input pins are in the accompanying manifest and snapshot. No vLLM source or custom GPU kernel was changed.

Startup selected `FlashInferCudnnNvFp4LinearKernel` and captured graphs successfully in 140.777 seconds. All four feature probes passed. The natural general C1 response achieved 169.688 primary output TPS versus 171.597 for reference016, approximately 1.11% slower. Reasoning C1 exhausted its 16,384-token limit and code C1 exhausted its 8,192-token limit. Their observed rates are **not qualifying successful-output speeds**. These different trajectories do not by themselves establish a numerical bug or an accuracy regression.

No long-context or concurrent capacity trial was run because the qualifying short results did not justify promotion. Final sampled whole-GPU peak was 67,643,047,936 bytes; normal owned shutdown exited0. Memory sampling remains a safeguard, not an allocation hard cap.

The immutable downloaded archive was `022-final.tar.gz`, SHA256 `9b4ded385ae47e56a2089eee7a521801cd284bfd21d01f2bd66e31166603fedc`. Raw requests, streams, quality reports, guard telemetry, logs and exact runtime inputs remain unchanged. Keep016 as the reference; preserve022 as a completed negative backend experiment.
