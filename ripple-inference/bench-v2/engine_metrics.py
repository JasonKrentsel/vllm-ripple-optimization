"""Version-scoped speculative counters; preserve raw data and denominator meaning.

SGLang schema/formulas verified at 0bcd822377da7b5718e674eaf9c870d349424dd1
(0.5.19), tokenizer_manager.py:2785-2864 and batch_result_processor.py:700-775.
Its proposed count is nominal, and accepted counts are before terminal grammar
trimming. Neither is silently relabeled as emitted useful tokens.
"""
import math

SGLANG_REVISION = "0bcd822377da7b5718e674eaf9c870d349424dd1"


def nonnegative_integer(value):
    return type(value) is int and value >= 0


def normalize_speculation(engine, server_metrics, sglext_history):
    if engine == "vllm":
        value = server_metrics.get("speculative_decoding") if isinstance(server_metrics, dict) else None
        if not isinstance(value, dict):
            return None, {"engine": engine, "status": "unavailable", "source": "metrics.speculative_decoding"}
        keys = ("num_spec_steps", "num_draft_tokens", "num_verified_draft_tokens", "num_accepted_draft_tokens")
        errors = [key + " must be a nonnegative integer" for key in keys if key in value and not nonnegative_integer(value[key])]
        proposed, verified, accepted = (value.get(key) for key in keys[1:])
        if all(nonnegative_integer(x) for x in (proposed, verified, accepted)) and not proposed >= verified >= accepted:
            errors.append("Expected proposed >= verified >= accepted")
        if errors:
            return None, {"engine": engine, "status": "invalid", "errors": errors, "source": "metrics.speculative_decoding"}
        return dict(value), {"engine": engine, "status": "validated", "source": "metrics.speculative_decoding",
                             "proposal_denominator_kind": "server_reported_proposals", "accepted_semantics": "vLLM server-reported accepted draft count; retain server-revision semantics",
                             "missing_fields": [key for key in keys if key not in value]}
    if engine != "sglang":
        raise ValueError("Unknown engine: " + engine)
    snapshots = [entry for entry in sglext_history if isinstance(entry.get("value"), dict) and "spec_tokens_details" in entry["value"]]
    provenance = {"engine": engine, "source": "sglext.spec_tokens_details", "schema_revision": SGLANG_REVISION,
                  "snapshot_count": len(snapshots), "proposal_denominator_kind": "configured_width_times_verification_rounds",
                  "accepted_semantics": "verifier-accepted draft tokens before terminal grammar-retained truncation; may exceed useful emitted drafts"}
    if not snapshots:
        return None, {**provenance, "status": "unavailable"}
    # The pinned server emits one final details object. Preserve every raw
    # occurrence; if additional cumulative snapshots appear, never sum them.
    last = snapshots[-1]
    detail = last["value"]["spec_tokens_details"]
    provenance.update(location=last.get("location"), snapshot_policy="last details object; all raw occurrences retained")
    if not isinstance(detail, dict):
        return None, {**provenance, "status": "unsupported_shape", "note": "Array/multi-choice details remain raw and are not pooled"}
    fields = ("spec_verify_ct", "spec_num_correct_drafts", "spec_num_proposed_drafts")
    errors = [key + " must be a nonnegative integer" for key in fields if not nonnegative_integer(detail.get(key))]
    if errors:
        return None, {**provenance, "status": "invalid", "errors": errors}
    rounds, accepted, nominal = (detail[key] for key in fields)
    if accepted > nominal or (rounds == 0 and (accepted or nominal)):
        errors.append("Inconsistent accepted/nominal/verification-round counts")
    histogram = detail.get("spec_correct_drafts_histogram")
    if histogram is not None:
        if not isinstance(histogram, list) or any(not nonnegative_integer(x) for x in histogram):
            errors.append("Invalid accepted-draft histogram")
        elif histogram and (sum(histogram) != rounds or sum(i * count for i, count in enumerate(histogram)) != accepted):
            errors.append("Accepted-draft histogram disagrees with rounds or accepted count")
    for key in ("spec_accept_rate", "spec_accept_length", "spec_cap_length", "spec_block_accept_length"):
        if key in detail and (type(detail[key]) not in (int, float) or not math.isfinite(detail[key]) or detail[key] < 0):
            errors.append(key + " must be finite and nonnegative")
    if errors:
        return None, {**provenance, "status": "invalid", "errors": errors}
    normalized = {"num_spec_steps": rounds, "num_accepted_draft_tokens": accepted,
                  "num_draft_tokens": None, "num_verified_draft_tokens": None,
                  "num_draft_tokens_nominal": nominal, "acceptance_histogram": histogram,
                  "draft_acceptance_rate": None,
                  "nominal_draft_acceptance_rate": accepted / nominal if nominal else None,
                  "mean_acceptance_length": 1 + accepted / rounds if rounds else None,
                  "mean_acceptance_length_definition": "1 + verifier-accepted drafts / verification rounds; includes one nominal bonus per round, before grammar truncation",
                  "server_reported_mean_acceptance_length": detail.get("spec_accept_length"),
                  "server_reported_mean_acceptance_length_definition": "SGLang completion_tokens / verification rounds",
                  "server_reported_draft_acceptance_rate": detail.get("spec_accept_rate"),
                  "proposal_denominator_kind": provenance["proposal_denominator_kind"],
                  "accepted_semantics": provenance["accepted_semantics"]}
    return normalized, {**provenance, "status": "validated", "actual_proposed_and_verified_counts": "unavailable in this pinned response schema"}


def speculation_is_active(speculation):
    if not isinstance(speculation, dict):
        return None
    rounds = speculation.get("num_spec_steps")
    proposed = speculation.get("num_draft_tokens")
    if proposed is None:
        proposed = speculation.get("num_draft_tokens_nominal")
    if not nonnegative_integer(rounds) or not nonnegative_integer(proposed):
        return None
    return rounds > 0 and proposed > 0
