# Isinstance evaluator review

The worker/oracle boundary is cleared at worker SHA256 `7b45e098ddadcf0b71ad50794331aca42be9939d70dfa4efe67b8673f5d4e011` and oracle `c5e4719f43d87c82f0872ee21072ec078b5b19083849dcdc134bb8dbcd7479f3`. This checkpoint does **not** clear a supplemental result-qualification reader or assert a new model pass; those require separate review. Original worker, source lock, runtime answers and qualification flags remain unchanged.

The exact worker byte delta is one additional SAFE_BUILTINS entry, `isinstance`. The oracle changes only its worker location/hash. The fixture/case generator is byte-identical. All96 invoice tests, input-mutation check and strict final dictionary/integer contract remain. In particular, Boolean and integer-valued float outputs still fail, despite Python equality and `isinstance(True, int)` behavior.

AST syntax was not expanded. Attribute access, imports, classes, dunder names, decorators and calls outside the approved builtin/exercise-function set remain forbidden. JSON copies constrain the case arguments to serialized values. Execution remains an isolated `-I -S` Python child with a bounded parent timeout; Linux CPU/address-space/file/descriptors limits are unchanged. This remains a restricted artificial-exercise evaluator, not a general hostile-code sandbox.

Nine tests passed independently: all six author boundary tests and three reviewer tests exercising the real oracle/child process. They show original rejection/new acceptance for legitimate `isinstance`, unchanged96-case success, strict float/Boolean rejection, retained syntax/IO restrictions, capped-output inconclusive status, and actual parent termination of an infinite loop. These were Windows CPU tests; they do not claim fresh Linux resource-limit validation.

Independent AST inspection of all32 natural coding responses in complete A026/B005 controls found only the two reported B005 unsupported-name cases: original114K C1 and headroom64K C2 lane0. This identifies evaluator-coverage candidates, not semantic success. A026's distinct semantic failures remain unaffected. Equal revalidation should inventory76 slots across A026/A027/B005/B006:12 original coding lanes plus7 selected headroom lanes per configuration. Every natural completion receives both evaluator versions; caps, errors and not-yet-archived outputs remain visible. Old utility-module tasks use another oracle and are outside this invoice96-case condition.

Exact source and test pins are in `WORKER-REVIEW.json`. No server files, GPU jobs, benchmark inputs or cap selection were changed.
