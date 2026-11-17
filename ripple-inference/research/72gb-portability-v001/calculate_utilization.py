"""Offline conversion of the tested vLLM sizing budget to a supplied CUDA total.

Does not query a GPU, choose a new budget, launch vLLM, or establish capacity.
"""
import argparse
import json
import math

TESTED_REQUEST_BYTES = 66794182411


def calculate(cuda_total_bytes, target_budget_bytes=TESTED_REQUEST_BYTES):
    if type(cuda_total_bytes) is not int or type(target_budget_bytes) is not int:
        raise ValueError("Use integer bytes")
    if not 0 < target_budget_bytes <= cuda_total_bytes:
        raise ValueError("Requested budget must be positive and no larger than CUDA total")
    utilization = target_budget_bytes / cuda_total_bytes
    # The pinned worker uses ceil(total * utilization), with Python floats.
    # Prevent roundoff from increasing the requested byte budget by one byte.
    while math.ceil(cuda_total_bytes * utilization) > target_budget_bytes:
        utilization = math.nextafter(utilization, 0.0)
    requested = math.ceil(cuda_total_bytes * utilization)
    if requested != target_budget_bytes:
        raise ValueError("Cannot reproduce the requested integer byte budget exactly")
    return {"cuda_total_bytes": cuda_total_bytes, "target_budget_bytes": target_budget_bytes,
            "gpu_memory_utilization_argument": repr(utilization),
            "pinned_formula_requested_bytes": requested,
            "cuda_total_minus_sizing_budget_bytes": cuda_total_bytes - requested,
            "warning": "Sizing-budget equivalence only. Preserve extensible KV sizing and whole-device guard; revalidate actual pool, two128K capacity, features, memory and speed on target hardware."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda-total-bytes", required=True, type=int)
    parser.add_argument("--target-budget-bytes", default=TESTED_REQUEST_BYTES, type=int)
    args = parser.parse_args()
    try:
        result = calculate(args.cuda_total_bytes, args.target_budget_bytes)
    except ValueError as error:
        parser.exit(2, str(error) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
