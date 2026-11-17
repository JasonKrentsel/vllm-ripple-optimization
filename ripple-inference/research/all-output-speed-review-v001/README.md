# Review of the user's revised output-speed policy

Cleared `research/all-output-speed-v001/context_view.py`, SHA256 `026f1d482dfccacbe185f3479a2bf07ffb2b476c9cfd3baa8fa18b6eab4940c0`.

The new view recomputes all four unchanged, pinned original/headroom readers and requires full object equality to their immutable prior reports. It then removes only answer-grade and natural-EOS exclusions from output TPS eligibility. Capped streams must still finish cleanly with valid final usage, full512-token measurement coverage, exact request/source/model binding, complete memory evidence, unchanged cache/process/counter controls and actual C2 overlap. Forced-length capacity traffic remains excluded. The frozen comparator supplies the timing ratio; no timing formula is changed.

Caps and old answer grades remain explicit annotations. A valid capped stream measures generated-output TPS, not completed-task speed. Changed natural trajectories and differing lengths/overlap still affect finite-pair comparisons. This review does not assert answer equivalence or optimization-caused answer changes.

The three targeted CPU tests were independently rerun and passed in0.132s, including12 nonsemantic refusal mutations, missing phase coverage, absent C2 overlap, and acceptance of otherwise valid capped/wrong-answer output intervals. No new oracle replay, inference or GPU work occurred. No concrete source/measurement blocker was found. The author's fresh recomputation and saved50-pair view remain separately identifiable from the original graded reports.
