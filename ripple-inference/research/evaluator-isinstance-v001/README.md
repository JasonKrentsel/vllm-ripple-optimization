# Offline isinstance evaluator correction

This package is a versioned, offline correction to the context coding checker. The prompt permits safe builtins but the frozen worker omitted `isinstance`. The only worker change adds this builtin. The original server, prompts, fixtures, generated answers, speed measurements, checker flags and controller return codes remain unchanged.

The previous worker hash is `fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c`. The new worker is `7b45e098ddadcf0b71ad50794331aca42be9939d70dfa4efe67b8673f5d4e011`. The new oracle changes only the worker path/hash, retaining the same 96 cases and the strict integer contract: integer-valued floats and Booleans fail. The fixture file is byte-identical to the original.

Generated code runs only through an isolated CPython child (`-I -S`), with a parent timeout and the existing Linux resource limits where available. The tests exercise real children, retained imports/attributes/dunders/class/decorator restrictions and timeout termination. This restricted exercise worker is not a general sandbox guarantee for arbitrary adversarial code.

The revalidator inventories all 76 coding response slots: 19 per A026, A027, B005 and B006. Each configuration has 12 original slots and seven slots in the separately frozen headroom cohort. Every naturally completed response is evaluated under both workers. Missing or non-final archives, capped answers and incomplete responses remain explicit entries. The older utility-module task has a different oracle and is excluded.

A supplemental group passes only when all its lanes pass the new checker and the old checker outcome is reproduced. Any changed failure must be the exact old safe-call rejection. Unchanged outcomes cannot promote an originally unqualified stage. The reviewed original/headroom readers independently bind source, payload, prompt counts, cache reset and process evidence, raw stream/final usage, output phase, memory and concurrent overlap. Only semantic eligibility and the corresponding original exit code 1 can be supplemented. An execution error or missing evidence never becomes a pass because the new worker succeeds.

The output preserves the complete original stage evidence and puts the new result in `supplemental_semantic_qualification`. It reuses existing generation metrics without inventing timing formulas. This package does not produce paired speedup or cross-pod rankings. A later paired report must retain original and supplemental qualification separately and require identical within-pod inputs.

Run from the repository with the established virtual environment:

```powershell
& .venv/Scripts/python.exe -B -m unittest discover -s ripple-inference/research/evaluator-isinstance-v001 -p 'test_*.py' -v
& .venv/Scripts/python.exe -B ripple-inference/research/evaluator-isinstance-v001/revalidate.py `
  --a026 PATH_TO_FINAL_A026 --a027 PATH_TO_A027 `
  --b005 PATH_TO_FINAL_B005 --b006 PATH_TO_B006 `
  --original-prepared PATH_TO_ORIGINAL_PREPARED --headroom-prepared PATH_TO_HEADROOM_PREPARED `
  --source-lock ripple-inference/context-matrix-v001/source-lock.json `
  --cache-helper PATH_TO_EXACT_DAE4399_CACHE_HELPER --output NEW_REPORT_DIRECTORY
```

Archive directory basenames must match the four frozen run IDs. A configuration is evaluated only after its archive contains a clean `server_exited` state. The CLI refuses an existing output directory, so an initial report with missing counterparts can be retained and a complete report generated later. Source locks and runtime pins are recorded in `source-manifest.json`; no network or GPU operation is part of this package.
