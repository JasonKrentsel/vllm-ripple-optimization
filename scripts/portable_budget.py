"""CPU-only proposal calculator. Prints JSON; never imports CUDA or launches vLLM."""
from __future__ import annotations

import argparse
import json
import math

SOURCE_CUDA_TOTAL_BYTES = 101_975_851_008
SOURCE_UTILIZATION = 0.655
SOURCE_REQUESTED_BYTES = 66_794_182_411
WHOLE_DEVICE_CEILING_BYTES = 70_000_000_000


def derive_fraction(cuda_total_bytes: int, budget_bytes: int = SOURCE_REQUESTED_BYTES):
    """Match exact pinned vLLM ceil(total * fraction), without exceeding budget."""
    if type(cuda_total_bytes) is not int or type(budget_bytes) is not int:
        raise ValueError("Capacities and budget must be integer bytes.")
    if not (0 < budget_bytes <= cuda_total_bytes < 2**53):
        raise ValueError("Require 0 < budget <= measured CUDA total < 2**53 bytes.")
    if budget_bytes >= WHOLE_DEVICE_CEILING_BYTES:
        raise ValueError("Budget must leave space below the whole-device ceiling.")
    fraction = budget_bytes / cuda_total_bytes
    for _ in range(8):
        effective = math.ceil(cuda_total_bytes * fraction)
        if effective == budget_bytes:
            break
        fraction = math.nextafter(fraction, 0.0 if effective > budget_bytes else 1.0)
    else:
        raise ValueError("Cannot reproduce exact integer budget with a float fraction.")
    if not (0.0 < fraction <= 1.0):
        raise ValueError("Derived fraction is outside vLLM's permitted range.")
    return {
        "status": "proposal_requires_hardware_validation",
        "source_cuda_total_bytes": SOURCE_CUDA_TOTAL_BYTES,
        "source_utilization": SOURCE_UTILIZATION,
        "source_requested_bytes": SOURCE_REQUESTED_BYTES,
        "destination_cuda_total_bytes": cuda_total_bytes,
        "requested_budget_bytes": budget_bytes,
        "gpu_memory_utilization": fraction,
        "gpu_memory_utilization_cli": repr(fraction),
        "vllm_ceil_requested_bytes": effective,
        "whole_device_ceiling_bytes": WHOLE_DEVICE_CEILING_BYTES,
        "ceiling_minus_requested_budget_bytes": WHOLE_DEVICE_CEILING_BYTES - effective,
        "guard_required": True,
        "kv_cache_memory_bytes": None,
        "preserve_extensible_kv_cache": True,
        "remaining_validation": [
            "Exact destination GPU, SM, driver, backend and graph behavior",
            "Final pool at least reference 40872 blocks with unchanged geometry",
            "Two independent near-131072 contexts advancing concurrently",
            "Whole-device startup and workload peaks, quality and output TPS",
        ],
        "warning": "Requested budget is not a whole-device hard cap or a fit guarantee.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda-total-bytes", type=int, required=True,
                        help="Actual torch.accelerator.get_memory_info(device)[1].")
    parser.add_argument("--budget-bytes", type=int, default=SOURCE_REQUESTED_BYTES,
                        help="Explicit alternative is a new candidate, not the reference.")
    args = parser.parse_args()
    try:
        result = derive_fraction(args.cuda_total_bytes, args.budget_bytes)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
