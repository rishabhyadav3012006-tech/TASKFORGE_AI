"""Structural pattern analyzer for TypeScript and JavaScript files (Phase 2)."""

from __future__ import annotations

import re

from app.services.opportunity_detector.python_ast_analyzer import RawOpportunity

JS_TODO_RE = re.compile(r"//\s*(TODO|FIXME|XXX)\b[:\s]*(.*)")
JS_FUNC_RE = re.compile(
    r"\b(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("
)
JS_RAW_BODY_RE = re.compile(r"(?:await\s+\w+\.json\s*\(\s*\)|\breq\.body\b)")
JS_ZOD_OR_SCHEMA_RE = re.compile(r"\b(?:safeParse|parse|zod|z\.object|validate)\b")
JS_LOOP_AWAIT_FETCH_RE = re.compile(
    r"\b(?:for|while)\s*\([^)]*\)\s*\{[^}]{0,400}\bawait\s+fetch\s*\(",
    re.DOTALL,
)


def extract_js_functions(content: str) -> list[str]:
    """Extract named function declarations from JS/TS source."""
    return JS_FUNC_RE.findall(content)


def analyze_js_file(rel_path: str, content: str) -> list[RawOpportunity]:
    """Inspect a JS/TS source file for validation, error-handling, performance, and TODO gaps."""
    findings: list[RawOpportunity] = []

    # 1. TODO/FIXME markers
    for idx, line in enumerate(content.splitlines(), start=1):
        match = JS_TODO_RE.search(line)
        if match:
            tag = match.group(1)
            msg = match.group(2).strip() or f"Complete {tag} item"
            findings.append(
                RawOpportunity(
                    title=f"Resolve {tag} in {rel_path}: {msg[:60]}",
                    description=f"Explicit `{tag}` comment at `{rel_path}:{idx}`: {msg}",
                    category="incomplete_implementation",
                    difficulty="easy",
                    affected_files=[rel_path],
                    relevant_functions=extract_js_functions(content)[:3],
                    expected_behavior=f"Implement the behavior described by `{tag}` ({msg}) and remove the marker.",
                    complexity_score=3,
                    estimated_minutes=30,
                    complexity_rationale="Localized change anchored by an existing comment.",
                    evidence=[f"{rel_path}:{idx}: {line.strip()}"],
                    relevance_score=0.86,
                )
            )

    is_api_file = "/api/" in rel_path.replace("\\", "/").lower() or "route." in rel_path.lower()

    # 2. Unvalidated request JSON/body in API handlers
    if is_api_file and JS_RAW_BODY_RE.search(content) and not JS_ZOD_OR_SCHEMA_RE.search(content):
        findings.append(
            RawOpportunity(
                title=f"Add Zod request validation in {rel_path}",
                description=(
                    f"API handler `{rel_path}` reads raw request JSON/body without schema validation "
                    "(e.g., Zod `safeParse`), risking runtime type errors on malformed payloads."
                ),
                category="missing_validation",
                difficulty="medium",
                affected_files=[rel_path],
                relevant_functions=extract_js_functions(content),
                expected_behavior=(
                    "Validate incoming request payloads using a Zod schema and return HTTP 400 "
                    "with structured field errors on validation failure."
                ),
                complexity_score=4,
                estimated_minutes=35,
                complexity_rationale="Requires defining a schema and returning 400 responses on invalid input.",
                evidence=[f"{rel_path}: raw request body parsed without schema validation"],
                relevance_score=0.89,
            )
        )

    # 3. API route missing try/catch error handling
    if is_api_file and "try" not in content and ("await " in content or "fetch(" in content):
        findings.append(
            RawOpportunity(
                title=f"Add structured error handling to API route {rel_path}",
                description=(
                    f"API handler `{rel_path}` performs async operations without a `try/catch` block, "
                    "which can leak unhandled 500 errors."
                ),
                category="error_handling_gap",
                difficulty="easy",
                affected_files=[rel_path],
                relevant_functions=extract_js_functions(content),
                expected_behavior=(
                    "Wrap async route logic in `try/catch`, log errors safely, and return "
                    "consistent JSON error responses with appropriate HTTP status codes."
                ),
                complexity_score=3,
                estimated_minutes=25,
                complexity_rationale="Focused error-handling wrapper in a single API route.",
                evidence=[f"{rel_path}: async API route lacks try/catch"],
                relevance_score=0.85,
            )
        )

    # 4. Sequential await fetch() inside loop
    if JS_LOOP_AWAIT_FETCH_RE.search(content):
        findings.append(
            RawOpportunity(
                title=f"Parallelize sequential fetch loop in {rel_path}",
                description=(
                    f"`{rel_path}` awaits `fetch()` sequentially inside a loop, causing serial network latency."
                ),
                category="performance_opportunity",
                difficulty="medium",
                affected_files=[rel_path],
                relevant_functions=extract_js_functions(content),
                expected_behavior=(
                    "Batch requests or execute independent fetches concurrently with `Promise.all` "
                    "(with bounded concurrency where appropriate)."
                ),
                complexity_score=5,
                estimated_minutes=40,
                complexity_rationale="Requires refactoring sequential loop into concurrent batching.",
                evidence=[f"{rel_path}: `await fetch(...)` inside loop"],
                relevance_score=0.84,
            )
        )

    return findings
