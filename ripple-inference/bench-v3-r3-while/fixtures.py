"""Fixed task definitions. Evaluation assertions are separate from model prompts."""

TEXT_TASKS = [
    {"id": "general_extract", "category": "general", "split": "tuning",
     "prompt": "Read this note: 'The cobalt release ships Friday. Mira owns testing; Leon owns docs. The frozen version is 2.7.4.' Return exactly three lines: version, testing owner, shipping day. No labels.",
     "expected": "2.7.4\nMira\nFriday", "max_tokens": 1024},
    {"id": "reasoning_schedule", "category": "reasoning", "split": "tuning",
     "prompt": "Jobs A,B,C,D,E take 3,5,2,4,1 hours. B and C require A; D requires both B and C; E requires D. Unlimited workers, start at time 0. Explain the critical path and earliest completion, then end with ANSWER=<integer>.",
     "required": ["A", "B", "D", "E", "ANSWER=13"], "max_tokens": 2048},
    {"id": "reasoning_modular", "category": "reasoning", "split": "heldout",
     "prompt": "Find the smallest positive integer n such that n mod 7=3, n mod 9=4, and n mod 11=5. Show your reasoning and finish with ANSWER=<integer>.",
     "answer_regex": r"ANSWER\s*=\s*346\b", "max_tokens": 4096},
    {"id": "general_transform", "category": "general", "split": "heldout",
     "prompt": "Sort the following tickets by numeric priority ascending, then ticket ID alphabetically: AX:3, DZ:1, BY:1, CW:2. Return only their IDs separated by commas, with no spaces.",
     "expected": "BY,DZ,CW,AX", "max_tokens": 1024},
]

CODE_TASKS = [
    {"id": "shipping", "category": "coding", "split": "tuning", "filename": "shipping.py", "function": "shipping_cost",
     "prompt": "Fix shipping_cost(weight, zone) in shipping.py. Weight is a nonnegative integer number of grams. Zero weight costs 0. Local costs 5 for the first 500 grams and 2 for each started additional 500 grams. Remote adds a flat 7 surcharge to nonzero shipments. Valid zones are local and remote. Read the file, edit it, run tests, and repair failures.",
     "initial": "def shipping_cost(weight, zone):\n    return 5 + 2 * (weight // 500) + (7 if zone == 'remote' else 0)\n",
     "cases": [{"args": [0, "local"], "expected": 0}, {"args": [0, "remote"], "expected": 0},
               {"args": [1, "local"], "expected": 5}, {"args": [500, "local"], "expected": 5},
               {"args": [501, "local"], "expected": 7}, {"args": [1000, "remote"], "expected": 14},
               {"args": [1001, "remote"], "expected": 16}]},
    {"id": "spans", "category": "coding", "split": "heldout", "filename": "spans.py", "function": "merge_spans", "forbid_mutation": True,
     "prompt": "Fix merge_spans(spans) in spans.py. Inputs are unsorted closed intervals [start,end] with start<=end. Return sorted disjoint intervals, merging intervals that overlap or touch at the same endpoint. Do not merge intervals separated by a gap, even by 1. Do not mutate the input. Read, edit, run tests, and repair failures.",
     "initial": "def merge_spans(spans):\n    return sorted(spans)\n",
     "cases": [{"args": [[]], "expected": []}, {"args": [[[1, 3], [3, 8]]], "expected": [[1, 8]]},
               {"args": [[[5, 7], [1, 2], [2, 4], [6, 10]]], "expected": [[1, 4], [5, 10]]},
               {"args": [[[1, 10], [2, 3], [10, 10]]], "expected": [[1, 10]]},
               {"args": [[[0, 0], [1, 1]]], "expected": [[0, 0], [1, 1]]}]},
]

TOOLS = [
    {"type": "function", "function": {"name": "read_file", "description": "Read the task's Python source file.", "strict": True,
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "write_file", "description": "Replace the task's Python source file with complete code.", "strict": True,
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "run_tests", "description": "Execute the task's test suite and return actual pass/failure results.", "strict": True,
     "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}}},
]

CODE_SYSTEM = """You are fixing a small Python repository. Use the file tools, run the actual tests, and finish only after tests pass. This is a constrained exercise runner: no imports, no attribute access (including .append/.get), no decorators, no filesystem/process/network access inside submitted code. Use functions, loops, indexing, comprehensions, lambdas, and safe builtins such as len, sorted, range, sum, min, max, abs, list, dict, enumerate, zip. Only function definitions/docstrings are allowed at module level. Keep code concise. You may concatenate lists instead of .append. The tools handle file operations and test execution."""
