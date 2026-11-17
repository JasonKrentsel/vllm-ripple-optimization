# Separate final-validation release v002

The TAR contains only `bench-v3-r4-isinstance/` and `final-validation-v002/`. It does not overwrite any existing timed matrix harness, controller, task or helper. Verify `manifest.json` and every member hash before staging these new directories; refuse unexpected or existing paths with different bytes.

The controller changes only versioned paths and the approved worker hash. The harness runtime changes only the addition of `isinstance` to the safe builtins. The original v001 package and all original benchmark flags remain preserved. This revision was prepared before first heldout inference and is not a response to heldout answers.

The new source-lock schema is `final-agentic-source-lock-v002`, with31 file entries. The collector must include both new directories and the source lock itself in the fresh authoritative final server-input manifest. The lock's five external files retain their previous byte pins: the deployed `c3c3...` task file, original `dae4399...` cache helper, owned reset, authenticated runner and snapshot helper. Use the exact existing deployed bytes; normalized Git copies are not substitutes.

No deployment, reset, GPU request or heldout inference was executed to build this release. The selected owner supplies the live run ID, complete final manifest/SHA, GPU UUID, venv path and explicit suite runtime bound. Invoke concurrency2 first and review its retained evidence before separately invoking concurrency1, following `final-validation-v002/README.md`. The source lock and manifest record every version used.
