#!/usr/bin/env python3
"""CPU-only exact answer oracles. No imports beyond the Python standard library."""
from __future__ import annotations

import argparse
from collections import defaultdict
from functools import lru_cache
from itertools import combinations, permutations
import json
from pathlib import Path
import sys

DATASET = Path(__file__).with_name("tasks.json")


def load_tasks():
    return {t["id"]: t for t in json.loads(DATASET.read_text(encoding="utf-8"))["tasks"]}


def solve_assignment(p):
    rows = p["workers"]
    tasks = p["tasks"]
    matrix = p["costs"]
    ranked = sorted((sum(matrix[i][order[i]] for i in range(len(rows))), order)
                    for order in permutations(range(len(tasks))))
    cost, order = ranked[0]
    assert sum(value == cost for value, _ in ranked) == 1, "Fixture must have a unique optimum"
    return {"minimum_cost": cost, "assignment": {name: tasks[order[i]] for i, name in enumerate(rows)}}


def assignment_subset_optimum(p):
    matrix = p["costs"]
    n = len(matrix)
    @lru_cache(None)
    def best(mask):
        row = mask.bit_count()
        if row == n:
            return 0
        return min(matrix[row][j] + best(mask | (1 << j)) for j in range(n) if not mask & (1 << j))
    return best(0)


def check_assignment_witness(p, answer, optimum):
    if set(answer) != {"minimum_cost", "assignment"} or type(answer.get("minimum_cost")) is not int:
        return False, "Expected integer minimum_cost and assignment"
    assignment = answer.get("assignment")
    if not isinstance(assignment, dict) or set(assignment) != set(p["workers"]):
        return False, "Assignment must include every worker exactly once"
    if any(type(value) is not str for value in assignment.values()) or sorted(assignment.values()) != sorted(p["tasks"]):
        return False, "Assignment must use every task exactly once"
    actual = sum(p["costs"][i][p["tasks"].index(assignment[name])] for i, name in enumerate(p["workers"]))
    if actual != answer["minimum_cost"]:
        return False, "Reported cost does not match the assignment"
    if actual != optimum:
        return False, f"Assignment is not optimal: expected cost {optimum}"
    return True, "Optimal assignment and cost verified independently"


def domino_cell_polynomial(p):
    rows, cols = p["rows"], p["columns"]
    occupied = sum(1 << ((r - 1) * cols + c - 1) for r, c in p["blocked"])
    full = (1 << (rows * cols)) - 1

    @lru_cache(None)
    def visit(mask):
        if mask == full:
            return (1,)
        bit = (full ^ mask) & -(full ^ mask)
        cell = bit.bit_length() - 1
        row, col = divmod(cell, cols)
        result = []
        for neighbor, vertical in ((cell + 1, 0), (cell + cols, 1)):
            if (not vertical and col + 1 == cols) or (vertical and row + 1 == rows):
                continue
            other = 1 << neighbor
            if mask & other:
                continue
            child = visit(mask | bit | other)
            while len(result) < len(child) + vertical:
                result.append(0)
            for v, count in enumerate(child):
                result[v + vertical] += count
        return tuple(result)

    return visit(occupied)


def domino_column_polynomial(p):
    """A separately structured transfer DP: horizontal frontier, then column fill."""
    rows, cols = p["rows"], p["columns"]
    blocked = [0] * cols
    for r, c in p["blocked"]:
        blocked[c - 1] |= 1 << (r - 1)
    full = (1 << rows) - 1
    states = {(0, 0): 1}
    for col in range(cols):
        next_states = defaultdict(int)
        for (incoming, verticals), multiplicity in states.items():
            if incoming & blocked[col]:
                continue

            def fill(mask, outgoing, added):
                if mask == full:
                    next_states[outgoing, verticals + added] += multiplicity
                    return
                bit = (full ^ mask) & -(full ^ mask)
                row = bit.bit_length() - 1
                if row + 1 < rows and not mask & (bit << 1):
                    fill(mask | bit | (bit << 1), outgoing, added + 1)
                if col + 1 < cols and not blocked[col + 1] & bit:
                    fill(mask | bit, outgoing | bit, added)

            fill(incoming | blocked[col], 0, 0)
        states = next_states
    max_v = max((v for (frontier, v) in states if frontier == 0), default=0)
    return tuple(states.get((0, v), 0) for v in range(max_v + 1))


def solve_domino(p):
    counts = domino_cell_polynomial(p)
    k = p["vertical_required"]
    return {"total_tilings": sum(counts), f"exactly_{k}_vertical": counts[k] if k < len(counts) else 0}


def solve_schedule(p):
    """Enumerate all event-aligned schedules, including intentional idle choices.

    For this static integer-duration problem an optimal left-shifted schedule
    exists: every start is at zero or a completion. A non-event start can move
    left to the previous start/completion without violating availability or
    resource constraints, possibly making later completions earlier. We branch
    over all subsets of ready jobs at each event, including no new starts when
    a job is already running. Thus non-delay schedules are NOT assumed.
    """
    jobs = p["jobs"]
    names = {j["id"]: i for i, j in enumerate(jobs)}
    n = len(jobs)
    complete = (1 << n) - 1
    predecessor = [sum(1 << names[x] for x in j["predecessors"]) for j in jobs]
    choices = {}

    @lru_cache(None)
    def remaining(done, running):
        if done == complete:
            return 0
        started = done | sum(1 << i for i, _ in running)
        ready = [i for i in range(n) if not started & (1 << i) and predecessor[i] & done == predecessor[i]]
        free_workers = p["workers"] - len(running)
        free_power = p["power_capacity"] - sum(jobs[i]["power"] for i, _ in running)
        best = float("inf")
        for size in range(min(free_workers, len(ready)) + 1):
            for new in combinations(ready, size):
                if not running and not new:
                    continue
                if sum(jobs[i]["power"] for i in new) > free_power:
                    continue
                active = running + tuple((i, jobs[i]["duration"]) for i in new)
                delta = min(left for _, left in active)
                after_done = done | sum(1 << i for i, left in active if left == delta)
                after_running = tuple(sorted((i, left - delta) for i, left in active if left > delta))
                score = delta + remaining(after_done, after_running)
                if score < best:
                    best = score
                    choices[done, running] = (new, delta, after_done, after_running)
        return best

    optimum = remaining(0, ())
    if optimum == float("inf"):
        raise ValueError("The fixture has no feasible schedule")
    starts = {}
    done, running, now = 0, (), 0
    while done != complete:
        new, delta, done, next_running = choices[done, running]
        for i in new:
            starts[jobs[i]["id"]] = now
        running = next_running
        now += delta
    return {"makespan": optimum, "start_times": dict(sorted(starts.items()))}


def check_schedule_witness(p, answer, optimum):
    if set(answer) != {"makespan", "start_times"}:
        return False, "Expected exactly makespan and start_times"
    jobs = {j["id"]: j for j in p["jobs"]}
    starts = answer.get("start_times")
    if type(answer.get("makespan")) is not int or not isinstance(starts, dict) or set(starts) != set(jobs):
        return False, "Invalid makespan or job key set"
    if any(type(v) is not int or v < 0 for v in starts.values()):
        return False, "All start times must be nonnegative integers"
    finishes = {name: starts[name] + job["duration"] for name, job in jobs.items()}
    makespan = max(finishes.values())
    for name, job in jobs.items():
        if any(finishes[pred] > starts[name] for pred in job["predecessors"]):
            return False, f"Predecessor violation at {name}"
    # Check only interval endpoints; resource use is constant between them.
    for t in sorted(set(starts.values()) | set(finishes.values())):
        active = [jobs[name] for name in jobs if starts[name] <= t < finishes[name]]
        if len(active) > p["workers"] or sum(j["power"] for j in active) > p["power_capacity"]:
            return False, f"Resource violation at time {t}"
    if makespan != answer["makespan"]:
        return False, "Reported makespan does not match the witness"
    if makespan != optimum:
        return False, f"Feasible schedule is not optimal: expected makespan {optimum}"
    return True, "Optimal feasible schedule verified independently"


def schedule_unit_time_optimum(p):
    """Independent optimum check allowing starts at EVERY integer time.

    Breadth-first search advances one time unit, not to the next event, so it
    does not rely on the left-shifting argument of the main oracle. Earlier
    arrival at an identical state dominates later arrival because there are
    no release dates, time-dependent resources, or deadlines in these tasks.
    """
    jobs = p["jobs"]
    names = {j["id"]: i for i, j in enumerate(jobs)}
    pred = [sum(1 << names[x] for x in j["predecessors"]) for j in jobs]
    complete = (1 << len(jobs)) - 1
    frontier = {(0, ())}
    seen = set(frontier)
    for time in range(sum(j["duration"] for j in jobs) + 1):
        if any(done == complete for done, _ in frontier):
            return time
        following = set()
        for done, running in frontier:
            started = done | sum(1 << i for i, _ in running)
            ready = [i for i in range(len(jobs)) if not started & (1 << i) and pred[i] & done == pred[i]]
            for size in range(min(p["workers"] - len(running), len(ready)) + 1):
                for new in combinations(ready, size):
                    active = running + tuple((i, jobs[i]["duration"]) for i in new)
                    if sum(jobs[i]["power"] for i, _ in active) > p["power_capacity"]:
                        continue
                    after_done = done | sum(1 << i for i, left in active if left == 1)
                    after_running = tuple(sorted((i, left - 1) for i, left in active if left > 1))
                    state = (after_done, after_running)
                    if state not in seen:
                        following.add(state)
        seen.update(following)
        frontier = following
    raise ValueError("No feasible schedule in the serial upper bound")


def combine_crt(a, m, b, n):
    return (a + m * ((b - a) * pow(m, -1, n) % n)) % (m * n), m * n


def modular_solutions(p):
    possibilities = [(p["linear_residue"] % p["linear_modulus"], p["linear_modulus"])]
    for prime, residue in p["square_congruences"]:
        roots = [x for x in range(prime) if x * x % prime == residue % prime]
        possibilities = [combine_crt(a, m, root, prime) for a, m in possibilities for root in roots]
    return sorted({a if a else modulus for a, modulus in possibilities})


def modular_progression_sieve(p):
    """Independent check: filter arithmetic progressions, not all-root CRT products."""
    congruences = p["square_congruences"]
    period = p["linear_modulus"]
    for prime, _ in congruences:
        period *= prime
    modulus = p["linear_modulus"]
    residues = [p["linear_residue"] % modulus]
    for prime, target in congruences[:2]:
        residues = [base + k * modulus for base in residues for k in range(prime)
                    if (base + k * modulus) ** 2 % prime == target]
        modulus *= prime
    found = []
    for base in residues:
        for value in range(base, period, modulus):
            if all(value * value % prime == target for prime, target in congruences[2:]):
                found.append(value or period)
    return sorted(found)


def solve_modular(p):
    solutions = modular_solutions(p)
    return {"smallest_n": solutions[0], "solutions_in_period": len(solutions)}


def expected(task):
    return {"assignment": solve_assignment, "domino": solve_domino, "schedule": solve_schedule, "modular": solve_modular}[task["oracle"]["kind"]](task["parameters"])


def parse_answer(text):
    """Accept plain/fenced final JSON, or a single JSON object after brief prose."""
    text = text.strip()
    decoder = json.JSONDecoder()
    candidates = []
    cursor = 0
    while cursor < len(text):
        start = text.find("{", cursor)
        if start < 0:
            break
        try:
            value, length = decoder.raw_decode(text[start:])
        except json.JSONDecodeError:
            cursor = start + 1
            continue
        candidates.append(value)
        cursor = start + length
    if len(candidates) != 1 or not isinstance(candidates[0], dict):
        raise ValueError("Final content must contain exactly one JSON object")
    return candidates[0]


def check(task, text, finish_reason):
    if finish_reason == "length":
        return {"pass": False, "status": "inconclusive", "reason": "Output token limit reached; natural completion was not observed"}
    if finish_reason not in ("stop", "eos"):
        return {"pass": False, "status": "inconclusive", "reason": f"Unexpected finish reason: {finish_reason}"}
    try:
        answer = parse_answer(text)
    except ValueError as exc:
        return {"pass": False, "status": "fail", "reason": str(exc)}
    solution = expected(task)
    if task["oracle"]["kind"] == "assignment":
        passed, reason = check_assignment_witness(task["parameters"], answer, solution["minimum_cost"])
    elif task["oracle"]["kind"] == "schedule":
        passed, reason = check_schedule_witness(task["parameters"], answer, solution["makespan"])
    else:
        passed = set(answer) == set(solution) and all(type(answer.get(k)) is int and answer[k] == v for k, v in solution.items())
        reason = "Exact answer verified" if passed else "Answer does not match the exact oracle"
    return {"pass": passed, "status": "pass" if passed else "fail", "reason": reason, "expected": solution, "answer": answer}


def self_test(tasks):
    reports = []
    for task in tasks.values():
        p = task["parameters"]
        kind = task["oracle"]["kind"]
        solution = expected(task)
        if kind == "assignment":
            assert assignment_subset_optimum(p) == solution["minimum_cost"]
            assert check_assignment_witness(p, solution, solution["minimum_cost"])[0]
            bad = {"minimum_cost": solution["minimum_cost"], "assignment": dict(solution["assignment"])}
            bad["assignment"][p["workers"][0]] = bad["assignment"][p["workers"][1]]
            assert not check_assignment_witness(p, bad, solution["minimum_cost"])[0]
        elif kind == "domino":
            left, right = domino_cell_polynomial(p), domino_column_polynomial(p)
            width = max(len(left), len(right))
            assert left + (0,) * (width - len(left)) == right + (0,) * (width - len(right))
        elif kind == "modular":
            assert modular_solutions(p) == modular_progression_sieve(p)
        else:
            assert check_schedule_witness(p, solution, solution["makespan"])[0]
            assert schedule_unit_time_optimum(p) == solution["makespan"]
            bad = {"makespan": solution["makespan"], "start_times": dict(solution["start_times"])}
            bad["start_times"][p["jobs"][-1]["id"]] = 0
            assert not check_schedule_witness(p, bad, solution["makespan"])[0]
        assert check(task, json.dumps(solution), "stop")["pass"]
        assert check(task, "```json\n" + json.dumps(solution) + "\n```", "stop")["pass"]
        assert check(task, json.dumps(solution), "length")["status"] == "inconclusive"
        assert not check(task, "{}", "stop")["pass"]
        assert not check(task, json.dumps(solution) + json.dumps(solution), "stop")["pass"]
        reports.append({"task": task["id"], "expected": solution})
    # Small independent scheduling sanity cases.
    chain = {"workers": 2, "power_capacity": 2, "jobs": [
        {"id": "A", "duration": 2, "power": 1, "predecessors": []},
        {"id": "B", "duration": 3, "power": 1, "predecessors": ["A"]}]}
    assert solve_schedule(chain)["makespan"] == 5
    assert schedule_unit_time_optimum(chain) == 5
    parallel = {"workers": 2, "power_capacity": 2, "jobs": [
        {"id": name, "duration": 1, "power": 1, "predecessors": []} for name in "ABCDE"]}
    assert solve_schedule(parallel)["makespan"] == 3
    assert schedule_unit_time_optimum(parallel) == 3
    return {"pass": True, "status": "pass", "tasks": reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("self-test")
    exp = sub.add_parser("expected")
    exp.add_argument("task", nargs="?", default="all")
    chk = sub.add_parser("check")
    chk.add_argument("task")
    chk.add_argument("--answer-file", type=Path, required=True)
    chk.add_argument("--finish-reason", default="stop")
    args = parser.parse_args()
    tasks = load_tasks()
    if args.command == "list":
        result = {"tasks": list(tasks)}
    elif args.command == "self-test":
        result = self_test(tasks)
    elif args.command == "expected":
        selected = tasks if args.task == "all" else {args.task: tasks[args.task]}
        result = {key: expected(task) for key, task in selected.items()}
    else:
        result = check(tasks[args.task], args.answer_file.read_text(encoding="utf-8-sig"), args.finish_reason)
    print(json.dumps(result, sort_keys=True))
    return 0 if result.get("pass", True) else 2 if result.get("status") == "inconclusive" else 1


if __name__ == "__main__":
    sys.exit(main())
