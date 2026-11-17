# WIP — do not execute

Development stopped at the user's pause request on November 17, 2026 UTC. Only an unfinished `run_agentic.py` draft exists. It has not been tested, reviewed, deployed or used for inference. The required `source-lock.json` and CPU tests have not been created. No final heldout request was consumed.

Known pending correction: the draft resolves the supplied Python path through symlinks. A virtual environment interpreter must retain its entry-point path; resolving it to the system executable can bypass the intended environment. This must be corrected before any use. Deadline, process-group cleanup, immutable binding, ownership, C1-after-C2 and failed-suite snapshot paths also still require the planned tests and review.

Completed execution guidance is in `../research/FINAL-HELDOUT-RUN-V001.md`, committed at `9b51084dc1`. This WIP controller does not supersede that note and is not authorized for execution while the goal is paused.

The complete B004 archive was reported available by its owner, but no B004 comparison was started before pausing. Preserve its original capped cold pair and separate retry when work resumes.
