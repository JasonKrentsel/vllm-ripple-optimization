# Long-context diagnosis only

021 runs the same engine settings as the FP8 width7 reference016 under Nsight node tracing. It uses one lane of the frozen long reasoning fixture, with 114,544 actual prompt tokens. The controller observed516 completion tokens in unfinished reasoning before requesting16 profiled iterations. Generation subsequently finished naturally with4,890 completion tokens. Profiled timings are not speed-ranking evidence.

The guard recorded a sampled peak of68,672,094,208 bytes and normal owned shutdown. Raw Nsight artifacts are stored outside Git under `outputs/profiler-artifacts/profile021/profiles/` on the user's computer and `/workspace/ripple-opt/profiles/` on podA. Kernel attribution is a separate analysis; HTTP profile acceptance alone is not trace validation.

The downloaded archive `profile021-final.tar.gz` has SHA256 `242ed38011de8c117726a64589b99786c75d2bfde7ffd9165e82760ab10c38ed`. This directory preserves the run, input snapshot, controller calls, actual request/response/stream, server log and memory telemetry.
