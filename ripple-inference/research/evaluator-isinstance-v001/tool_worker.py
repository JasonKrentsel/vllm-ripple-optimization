"""Execute constrained Python exercise code, never arbitrary shell commands.

Defense in depth for benchmark-generated code: AST allowlist, isolated interpreter,
small builtin set, CPU/address-space limits on Linux, parent timeout. This is not
a general-purpose hostile-code sandbox; keep these artificial exercises scoped.
"""
import ast
import json
from pathlib import Path
import sys

SAFE_BUILTINS = {name: __builtins__[name] if isinstance(__builtins__, dict) else getattr(__builtins__, name)
                 for name in ["len", "sum", "min", "max", "sorted", "range", "abs", "int", "str",
                              "bool", "float", "ValueError", "TypeError", "set", "list", "dict", "tuple",
                              "enumerate", "zip", "reversed", "all", "any", "isinstance"]}
ALLOWED = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Assign,
           ast.AugAssign, ast.AnnAssign, ast.For, ast.While, ast.If, ast.Break, ast.Continue,
           ast.Expr, ast.Call, ast.Name, ast.Load, ast.Store, ast.Constant,
           ast.List, ast.Tuple, ast.Dict, ast.Set, ast.ListComp, ast.DictComp,
           ast.SetComp, ast.GeneratorExp, ast.comprehension, ast.IfExp, ast.BoolOp,
           ast.Compare, ast.UnaryOp, ast.BinOp, ast.Subscript, ast.Slice,
           ast.Raise, ast.Pass, ast.keyword, ast.Lambda, ast.operator, ast.unaryop,
           ast.boolop, ast.cmpop)


def validate(code):
    if len(code.encode()) > 20000:
        raise ValueError("Exercise source exceeds 20 KB")
    tree = ast.parse(code)
    functions = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    if len(functions) > 8:
        raise ValueError("At most eight functions are allowed")
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) and not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
            raise ValueError("Top-level code must contain only function definitions or docstrings")
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED):
            raise ValueError("Unsupported exercise syntax: " + type(node).__name__)
        if isinstance(node, ast.Name) and "__" in node.id:
            raise ValueError("Dunder names are forbidden")
        if isinstance(node, ast.FunctionDef) and (node.decorator_list or "__" in node.name):
            raise ValueError("Decorators and dunder names are forbidden")
        if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id not in set(SAFE_BUILTINS) | functions):
            raise ValueError("Calls must target safe builtins or declared exercise functions")
    return tree


def evaluate(code, function, cases, forbid_mutation=False):
    tree = validate(code)
    namespace = {"__builtins__": SAFE_BUILTINS}
    exec(compile(tree, "<exercise>", "exec"), namespace, namespace)
    fn = namespace[function]
    results = []
    for i, case in enumerate(cases):
        try:
            arguments = json.loads(json.dumps(case["args"]))
            original = json.dumps(arguments, sort_keys=True)
            actual = fn(*arguments)
            # Serialize before comparison to reject exotic returned values.
            actual = json.loads(json.dumps(actual))
            mutation = json.dumps(arguments, sort_keys=True) != original
            results.append({"case": i, "pass": actual == case["expected"] and not (forbid_mutation and mutation),
                            "mutated_input": mutation,
                            "actual": actual, "expected": case["expected"]})
        except Exception as exc:
            results.append({"case": i, "pass": False, "error": type(exc).__name__ + ": " + str(exc)[:1000]})
    return {"pass": all(r["pass"] for r in results), "cases": results}


if __name__ == "__main__":
    try:
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
            resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
            resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
        except ImportError:
            pass
        spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        code = Path(sys.argv[2]).read_text(encoding="utf-8")
        print(json.dumps(evaluate(code, spec["function"], spec["cases"], spec.get("forbid_mutation", False))))
    except Exception as exc:
        print(json.dumps({"pass": False, "error": type(exc).__name__ + ": " + str(exc)[:1000]}))
        sys.exit(1)
