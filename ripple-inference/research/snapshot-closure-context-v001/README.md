# Context sweep snapshot closure

The collector now includes the isolated context sweep, its prepared inputs and the owner controller in a new complete named snapshot. It verifies the context source lock's `files` mapping relative to the isolated deployment root and includes all referenced bytes regardless of extension. Original run snapshots and historical source packages remain unchanged.

Eight actual collector CLI tests pass, including the six previous refusal/closure cases and new checks for a non-glob isolated dependency and refusal of changed dependency bytes. The test copy is kept here so the earlier research package remains intact. This change affects evidence collection, not inference behavior.
