# Cold rebuild014: serving validation passed

The restored environment successfully rebuilt writable serving caches and ran baseline005's unchanged engine arguments on the existing RTX PRO 6000 Blackwell SM120 GPU. Startup, four feature checks, strict concurrent near-limit capacity, and an independently checked natural reasoning task passed. This validates the tested rebuild; it does not establish universal output determinism, a speed improvement, or operation on actual 72 GB hardware.

Machine-readable results and 18 evidence-file hashes are in [COLD-REBUILD-014.json](COLD-REBUILD-014.json).

| Check | Evidence |
|---|---|
| Package restoration | New venv and initially empty installer cache; 199 pinned packages restored from hashed local wheels; exact versions and WHEEL/METADATA text hashes passed; dependency check exited 0 |
| Serving configuration | Baseline005 command arguments after the executable match exactly; executable changed to `vllm-offline-check-001`; fresh cache/offline environment overlay applied |
| Fresh startup | Preflight recorded absent cache/runtime roots; service ready after **987.095 seconds** |
| Subsequent warm startup | Primary reports **36.215 seconds** for run015 reusing these caches; its state was not independently inspected here |
| Features | Streaming, nested JSON schema, schema enforcement against a conflicting prompt, and actual tool execution plus follow-up: **4/4 passed** |
| Memory | Whole-device sampled peak **67,762,585,600 bytes = 67.7625856 GB**, below 70,000,000,000; accounting used `max(NVML used, total−free)`; guard exited 0 |

The config retains the Red Hat mixed-NVFP4 target, FP8 E4M3 target KV, BF16 DFlash draft KV, seven speculative tokens, 131,072 model context, two sequences, 1,024-token prefill chunks, `.655` memory fraction and graph capture sizes `[1,2,8,16]`. That fraction is calibrated to this GPU; see the portable-memory budget before moving to a 72 GB device.

## Two simultaneous near-limit requests

The requests used **128,992 and 128,991 prompt tokens**, each generated **2,048 tokens**, and reached total lengths **131,040 and 131,039** within the 131,072 limit. Their output intervals overlapped for **16.857474 seconds**; 64 server samples inside that interval recorded two running requests. The strict sampled-overlap audit passed with zero measured preemptions.

This was a capacity stress test. Its retrieval-answer check was false and is not part of the capacity pass; it must not be presented as successful long-context retrieval or reasoning quality. Running-gauge correlation supports concurrent capacity but is not a full scheduler trace. Memory sampling cannot exclude shorter transients.

## Natural reasoning matched baseline005

The scheduling task used exactly equal request JSON. Both runs stopped naturally with the independently verified optimum 12 and the same feasible schedule. The full reasoning text (**16,123 characters**) and final answer (**68 characters**) are UTF-8-byte identical; hashes are recorded in the JSON report. Both reported 268 prompt tokens, 5,186 reasoning tokens, and 5,226 total completion tokens.

| Metric | Original005 | Rebuilt014 |
|---|---:|---:|
| Observed reasoning-interior tokens | 5,171 | 5,171 |
| Reasoning-interior duration | 55.458176 s | 55.471901 s |
| Reasoning-interior output speed | **93.2414 tok/s** | **93.2184 tok/s** |
| Whole-request accepted/proposed draft tokens | 3,909/9,219 | 3,911/9,205 |
| Speculative steps | 1,317 | 1,315 |

Rebuilt014 passed the strict cumulative-token/final-usage reconciliation audit. The observed rate difference is −0.0247%, from one run per environment: no speed-win or formal performance-equivalence claim follows. The metric excludes prefill, phase-boundary bursts and final answer. Whole-request acceptance is not reasoning-phase acceptance.

## Cache and offline boundaries

Cold014 produced 24 managed CUTLASS FP4 autotune entries under `ed76a4cc5f7b6139`. Compared with the archived original cache, **M8/M16 choices stayed unchanged for both MLP shapes; eight other bucket choices changed**. Stored tactic choices alone do not prove runtime replay or speedup. The new ID follows changed installed RECORD fingerprints; see [AUTOTUNE-ENV-IDENTITY.md](AUTOTUNE-ENV-IDENTITY.md).

The **1,721-file / 310,048,301-byte** cache inventory was generated **after run014 stopped, during early run015 startup reusing the same cache root**. It contains per-file hashes, not an atomic snapshot limited to run014 or a complete archive of compiled-cache bytes. `environment/cold014-rebuild-evidence/launch-and-autotune-inputs.tar` preserves the exact launch inputs, guard, preflight, receipt, and managed autotune manifest/entries.

Offline protection was at the library/installer level: `UV_OFFLINE`, no index, initially empty installer cache, Hugging Face/Transformers offline flags, `FLASHINFER_NO_DOWNLOAD`, and disabled remote compiler caches. Container network-namespace isolation was unavailable; this is **not OS-enforced network isolation**. Rebuilding still requires the archived 199 wheels, pinned model/tokenizer files, compatible OS/Python/system CUDA toolchain, host driver and hardware. Wheel restoration does not archive or guarantee the future availability of every host dependency.

Sources: local run014 `state.json`, `config.json`, smoke/capacity/natural-reasoning results and strict audits; baseline005 scheduling request/response/summary; offline restore reports; cold014 cache report, inventory and launch/autotune archive. This report made no remote or GPU changes.
