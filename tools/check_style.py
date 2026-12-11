import ast
import io
import logging
import sys
import tokenize
from pathlib import Path

MAX_LINES = 100
EXEMPT_NAMES = {"schemas.py", "vocab.py", "prompts.py"}
BANNED_CALLS = {"map", "filter", "reduce"}
EXPR_RULES: dict[type[ast.expr], str] = {
    ast.Lambda: "lambda",
    ast.ListComp: "list comprehension",
    ast.DictComp: "dict comprehension",
    ast.SetComp: "set comprehension",
    ast.GeneratorExp: "generator expression",
}
DOC_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)

logger = logging.getLogger("check_style")


def is_length_exempt(path: Path) -> bool:
    if path.name in EXEMPT_NAMES or "tests" in path.parts:
        return True
    return "eval" in path.parts and "data" in path.parts


def comment_violations(path: Path, source: str) -> list[str]:
    found: list[str] = []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            found.append(f"{path.as_posix()}:{token.start[0]}: comment")
    return found


def tree_violations(path: Path, tree: ast.Module) -> list[str]:
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.expr):
            rule = EXPR_RULES.get(type(node))
            if rule:
                found.append(f"{path.as_posix()}:{node.lineno}: {rule}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            name = node.func.id
            if name in BANNED_CALLS:
                found.append(f"{path.as_posix()}:{node.lineno}: {name} call")
        if isinstance(node, DOC_OWNERS) and node.body and ast.get_docstring(node, clean=False):
            found.append(f"{path.as_posix()}:{node.body[0].lineno}: docstring")
    return found


def find_violations(path: Path, source: str) -> list[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return [f"{path.as_posix()}:{error.lineno or 1}: syntax error"]
    found = comment_violations(path, source) + tree_violations(path, tree)
    code_lines = 0
    for line in source.splitlines():
        if line.strip():
            code_lines += 1
    if code_lines > MAX_LINES and not is_length_exempt(path):
        found.append(f"{path.as_posix()}:1: file over {MAX_LINES} lines")
    return found


def main(args: list[str]) -> int:
    found: list[str] = []
    for name in args:
        root = Path(name)
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.py")):
            found.extend(find_violations(path, path.read_text(encoding="utf-8")))
    for violation in found:
        logger.error(violation)
    return 1 if found else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main(sys.argv[1:]))
