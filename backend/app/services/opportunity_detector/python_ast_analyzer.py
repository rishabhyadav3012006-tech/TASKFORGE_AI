"""Deep Python AST analyzer for Phase 2 coding opportunity detection."""

from __future__ import annotations

import ast
import hashlib
import re
from dataclasses import dataclass, field

TODO_COMMENT_RE = re.compile(r"#\s*(TODO|FIXME|XXX)\b[:\s]*(.*)")
BLOCKING_CALLS = {
    ("time", "sleep"),
    ("requests", "get"),
    ("requests", "post"),
    ("requests", "put"),
    ("requests", "delete"),
    ("urllib", "urlopen"),
}
QUERY_ATTRS = {"query", "execute", "scalars", "scalar", "fetch", "fetchall", "fetchone", "get"}


@dataclass
class RawOpportunity:
    """Intermediate finding before deduplication and scoring."""

    title: str
    description: str
    category: str
    difficulty: str
    affected_files: list[str]
    relevant_functions: list[str]
    expected_behavior: str
    complexity_score: int
    estimated_minutes: int
    complexity_rationale: str
    evidence: list[str] = field(default_factory=list)
    relevance_score: float = 0.8


@dataclass
class FunctionFingerprint:
    """Normalized AST structural fingerprint for duplicate-pattern detection."""

    file_path: str
    func_name: str
    line_number: int
    statement_count: int
    digest: str


def extract_python_functions(content: str) -> list[str]:
    """Return top-level and class method names defined in a Python module."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.append(node.name)
        elif isinstance(node, ast.ClassDef):
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    names.append(f"{node.name}.{child.name}")
    return names


def analyze_python_file(
    rel_path: str,
    content: str,
    fingerprints_out: list[FunctionFingerprint],
) -> list[RawOpportunity]:
    """Inspect a Python source file using AST for Phase 2 opportunities."""
    findings: list[RawOpportunity] = []
    try:
        tree = ast.parse(content, filename=rel_path)
    except SyntaxError:
        return findings

    # 1. Comment-level TODO/FIXME markers
    for idx, line in enumerate(content.splitlines(), start=1):
        match = TODO_COMMENT_RE.search(line)
        if match:
            tag = match.group(1)
            msg = match.group(2).strip() or f"Complete {tag} item"
            findings.append(
                RawOpportunity(
                    title=f"Resolve {tag} in {rel_path}: {msg[:60]}",
                    description=f"An explicit `{tag}` marker at `{rel_path}:{idx}` indicates unfinished work: {msg}",
                    category="incomplete_implementation",
                    difficulty="easy",
                    affected_files=[rel_path],
                    relevant_functions=[],
                    expected_behavior=f"Implement the behavior described by `{tag}` ({msg}) and remove the marker.",
                    complexity_score=3,
                    estimated_minutes=30,
                    complexity_rationale="Localized change anchored by an existing TODO/FIXME comment.",
                    evidence=[f"{rel_path}:{idx}: {line.strip()}"],
                    relevance_score=0.88,
                )
            )

    # 2. Walk functions and methods
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        _check_incomplete_stub(rel_path, node, findings)
        _check_error_handling_gaps(rel_path, node, findings)
        _check_missing_validation(rel_path, node, findings)
        _check_performance_patterns(rel_path, node, findings)
        _check_high_complexity(rel_path, node, findings)

        fp = _compute_fingerprint(rel_path, node)
        if fp is not None:
            fingerprints_out.append(fp)

    return findings


def detect_repeated_python_patterns(
    fingerprints: list[FunctionFingerprint],
) -> list[RawOpportunity]:
    """Group functions with identical normalized AST structure into repeated-pattern opportunities."""
    by_digest: dict[str, list[FunctionFingerprint]] = {}
    for fp in fingerprints:
        by_digest.setdefault(fp.digest, []).append(fp)

    findings: list[RawOpportunity] = []
    for digest, group in by_digest.items():
        if len(group) < 2:
            continue
        files = sorted({fp.file_path for fp in group})
        funcs = [f"{fp.file_path}:{fp.func_name}" for fp in group]
        evidence = [
            f"{fp.file_path}:{fp.line_number} `{fp.func_name}` ({fp.statement_count} statements, AST hash {digest[:8]})"
            for fp in group
        ]
        findings.append(
            RawOpportunity(
                title=f"Extract shared helper for repeated logic in {', '.join(fp.func_name for fp in group[:3])}",
                description=(
                    f"Detected {len(group)} functions with identical structural AST control flow "
                    f"({group[0].statement_count} statements each). Extracting a parameterized shared "
                    "helper will eliminate duplication and reduce maintenance risk."
                ),
                category="repeated_pattern",
                difficulty="medium",
                affected_files=files,
                relevant_functions=funcs,
                expected_behavior=(
                    "Extract the duplicated logic into a reusable helper function while preserving "
                    "existing inputs, outputs, and behavior across all call sites."
                ),
                complexity_score=5,
                estimated_minutes=45,
                complexity_rationale=f"Requires refactoring {len(group)} structurally identical functions.",
                evidence=evidence,
                relevance_score=0.84,
            )
        )
    return findings


def _check_incomplete_stub(
    rel_path: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    findings: list[RawOpportunity],
) -> None:
    body = _strip_docstring(node.body)
    if not body:
        return

    is_not_impl = any(
        isinstance(stmt, ast.Raise) and _is_not_implemented_exc(stmt.exc)
        for stmt in ast.walk(node)
    )
    is_pass_only = len(body) == 1 and isinstance(body[0], ast.Pass)

    if is_not_impl or is_pass_only:
        kind = "raises NotImplementedError" if is_not_impl else "contains only a `pass` stub"
        findings.append(
            RawOpportunity(
                title=f"Implement `{node.name}` in {rel_path}",
                description=f"Function `{node.name}` at `{rel_path}:{node.lineno}` {kind} and needs a complete implementation.",
                category="incomplete_implementation",
                difficulty="medium",
                affected_files=[rel_path],
                relevant_functions=[node.name],
                expected_behavior=f"Implement `{node.name}` with full business logic, input validation, and error handling.",
                complexity_score=5,
                estimated_minutes=45,
                complexity_rationale="Stub function exists with signature but lacks implementation.",
                evidence=[f"{rel_path}:{node.lineno}: def {node.name}(...) {kind}"],
                relevance_score=0.95,
            )
        )


def _check_error_handling_gaps(
    rel_path: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    findings: list[RawOpportunity],
) -> None:
    for child in ast.walk(node):
        if isinstance(child, ast.ExceptHandler):
            is_bare = child.type is None
            handler_body = _strip_docstring(child.body)
            swallows = len(handler_body) == 1 and isinstance(handler_body[0], ast.Pass)
            if is_bare or swallows:
                reason = "bare `except:`" if is_bare else "swallowed exception (`except ...: pass`)"
                findings.append(
                    RawOpportunity(
                        title=f"Fix {reason} in `{node.name}`",
                        description=(
                            f"Function `{node.name}` at `{rel_path}:{child.lineno}` uses a {reason}, "
                            "which hides failures and complicates debugging."
                        ),
                        category="error_handling_gap",
                        difficulty="easy",
                        affected_files=[rel_path],
                        relevant_functions=[node.name],
                        expected_behavior=(
                            "Catch specific exception types, log or surface meaningful error context, "
                            "and return or re-raise an appropriate error."
                        ),
                        complexity_score=3,
                        estimated_minutes=25,
                        complexity_rationale="Focused exception-handling improvement within a single function.",
                        evidence=[f"{rel_path}:{child.lineno}: {reason} in `{node.name}`"],
                        relevance_score=0.87,
                    )
                )


def _check_missing_validation(
    rel_path: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    findings: list[RawOpportunity],
) -> None:
    is_write_route = False
    for dec in node.decorator_list:
        if (
            isinstance(dec, ast.Call)
            and isinstance(dec.func, ast.Attribute)
            and dec.func.attr.lower() in {"post", "put", "patch"}
        ):
            is_write_route = True
            break

    if not is_write_route:
        return

    # Check if any parameter is untyped or typed as dict/Any
    weak_params: list[str] = []
    for arg in node.args.args:
        if arg.arg in {"self", "cls", "request", "req", "db", "session"}:
            continue
        if arg.annotation is None:
            weak_params.append(arg.arg)
        else:
            ann_str = ast.unparse(arg.annotation).lower()
            if ann_str in {"dict", "any"} or ann_str.startswith("dict["):
                weak_params.append(f"{arg.arg}: {ast.unparse(arg.annotation)}")

    if weak_params:
        findings.append(
            RawOpportunity(
                title=f"Add schema validation to write endpoint `{node.name}`",
                description=(
                    f"Write endpoint `{node.name}` at `{rel_path}:{node.lineno}` accepts unvalidated "
                    f"payload parameters ({', '.join(weak_params)}) instead of a typed Pydantic schema."
                ),
                category="missing_validation",
                difficulty="medium",
                affected_files=[rel_path],
                relevant_functions=[node.name],
                expected_behavior=(
                    "Define a strict Pydantic request model with field constraints and reject "
                    "invalid or malformed payloads with HTTP 422/400."
                ),
                complexity_score=4,
                estimated_minutes=35,
                complexity_rationale="Requires defining a Pydantic schema and updating the route signature.",
                evidence=[f"{rel_path}:{node.lineno}: weak params ({', '.join(weak_params)})"],
                relevance_score=0.90,
            )
        )


def _check_performance_patterns(
    rel_path: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    findings: list[RawOpportunity],
) -> None:
    # 1. Blocking I/O inside async def
    if isinstance(node, ast.AsyncFunctionDef):
        for child in ast.walk(node):
            if (
                isinstance(child, ast.Call)
                and isinstance(child.func, ast.Attribute)
                and isinstance(child.func.value, ast.Name)
            ):
                pair = (child.func.value.id, child.func.attr)
                if pair in BLOCKING_CALLS:
                        findings.append(
                            RawOpportunity(
                                title=f"Replace blocking `{pair[0]}.{pair[1]}` in async `{node.name}`",
                                description=(
                                    f"Async function `{node.name}` at `{rel_path}:{child.lineno}` invokes "
                                    f"blocking `{pair[0]}.{pair[1]}()`, which stalls the event loop."
                                ),
                                category="performance_opportunity",
                                difficulty="medium",
                                affected_files=[rel_path],
                                relevant_functions=[node.name],
                                expected_behavior=(
                                    "Replace synchronous blocking calls with async equivalents "
                                    "(e.g., `asyncio.sleep`, `httpx.AsyncClient`)."
                                ),
                                complexity_score=5,
                                estimated_minutes=40,
                                complexity_rationale="Requires converting synchronous I/O to async/await.",
                                evidence=[f"{rel_path}:{child.lineno}: {pair[0]}.{pair[1]}() inside async def {node.name}"],
                                relevance_score=0.89,
                            )
                        )

    # 2. Potential N+1 query inside loop
    for child in ast.walk(node):
        if isinstance(child, (ast.For, ast.AsyncFor, ast.While)):
            for inner in ast.walk(child):
                if (
                    isinstance(inner, ast.Call)
                    and isinstance(inner.func, ast.Attribute)
                    and inner.func.attr in QUERY_ATTRS
                    and _looks_like_db_or_http(inner.func.value)
                ):
                    findings.append(
                        RawOpportunity(
                            title=f"Eliminate N+1 query/fetch loop in `{node.name}`",
                            description=(
                                f"Function `{node.name}` at `{rel_path}:{inner.lineno}` executes "
                                f"`.{inner.func.attr}()` inside a loop, risking N+1 latency."
                            ),
                            category="performance_opportunity",
                            difficulty="hard",
                            affected_files=[rel_path],
                            relevant_functions=[node.name],
                            expected_behavior=(
                                "Batch the lookup outside the loop using an IN-query, eager join, "
                                "or bulk fetch."
                            ),
                            complexity_score=7,
                            estimated_minutes=60,
                            complexity_rationale="Requires batching data access and preserving loop semantics.",
                            evidence=[f"{rel_path}:{inner.lineno}: .{inner.func.attr}() inside loop"],
                            relevance_score=0.86,
                        )
                    )
                    return


def _check_high_complexity(
    rel_path: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    findings: list[RawOpportunity],
) -> None:
    branches = sum(
        1
        for child in ast.walk(node)
        if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With))
    )
    end_lineno = getattr(node, "end_lineno", node.lineno) or node.lineno
    line_span = end_lineno - node.lineno + 1

    if branches >= 8 or line_span >= 50:
        findings.append(
            RawOpportunity(
                title=f"Refactor complex function `{node.name}` into modular helpers",
                description=(
                    f"Function `{node.name}` at `{rel_path}:{node.lineno}` spans {line_span} lines "
                    f"with {branches} control-flow branches, making it harder to test and maintain."
                ),
                category="potential_improvement",
                difficulty="medium",
                affected_files=[rel_path],
                relevant_functions=[node.name],
                expected_behavior=(
                    "Decompose the function into smaller, single-purpose helper functions with "
                    "shallow nesting and preserved public behavior."
                ),
                complexity_score=6,
                estimated_minutes=50,
                complexity_rationale=f"High branching ({branches}) and length ({line_span} lines).",
                evidence=[f"{rel_path}:{node.lineno}: {line_span} lines, {branches} branches"],
                relevance_score=0.76,
            )
        )


def _compute_fingerprint(
    rel_path: str, node: ast.FunctionDef | ast.AsyncFunctionDef
) -> FunctionFingerprint | None:
    body = _strip_docstring(node.body)
    if len(body) < 4:
        return None

    # Normalize AST node types and structure while ignoring identifier names
    tokens: list[str] = []
    for stmt in body:
        for sub in ast.walk(stmt):
            tokens.append(type(sub).__name__)

    digest = hashlib.sha256("|".join(tokens).encode("utf-8")).hexdigest()
    return FunctionFingerprint(
        file_path=rel_path,
        func_name=node.name,
        line_number=node.lineno,
        statement_count=len(body),
        digest=digest,
    )


def _strip_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[1:]
    return body


def _is_not_implemented_exc(exc: ast.expr | None) -> bool:
    if isinstance(exc, ast.Name):
        return exc.id == "NotImplementedError"
    if isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name):
        return exc.func.id == "NotImplementedError"
    return False


def _looks_like_db_or_http(value: ast.expr) -> bool:
    text = ast.unparse(value).lower()
    return any(tok in text for tok in ("db", "session", "conn", "cursor", "client", "http", "model"))
