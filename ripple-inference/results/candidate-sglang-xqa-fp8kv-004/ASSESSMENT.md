# Rejected XQA candidate

Changed SGLang003 target decode/verification to TRTLLM MHA/XQA and page64, retaining FlashInfer prefill and explicit Triton draft. Startup, model parameter coverage and graph capture succeeded. Sampled whole-GPU peak68,669,145,088bytes stayed within the constraint.

Only1/4 feature checks passed. Plain READY passed. Nested JSON was syntactically valid but contained the wrong first item name. The conflicting-prompt schema test produced excessive whitespace/repetition and ended at the2048-token limit with incomplete JSON. The tool test produced garbled content and no tool call. No capacity or speed ranking was attempted after this failed gate.

This exact backend/page configuration is rejected. It does not invalidate the compatible SGLang003 baseline. The root cause is not isolated: both decode backend and its required page size changed. Source advertises SM120, FP8 KV and SWA support; source support did not predict valid behavior for this complete Ripple tuple. No model-support port or extended backend repair is planned in this goal.

The primary deliberately stopped the candidate after preserving evidence; exit-9 reflects that stop.
