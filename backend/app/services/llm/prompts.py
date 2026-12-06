"""Versioned prompt templates for AI coding task generation."""

from __future__ import annotations

TASK_GENERATION_PROMPT_VERSION = "v1.0"

TASK_GENERATION_SYSTEM_PROMPT = """You are a Principal Software Architect designing realistic, self-contained coding challenges grounded in an existing software repository.

Rules:
1. Return ONLY valid JSON matching the requested schema.
2. Every file path in `expected_modified_files` MUST exist in the repository or be a logical new test/module path inside an existing directory.
3. All requirements, acceptance criteria, and edge cases must be specific, testable, and consistent with the target difficulty and category.
4. Do not invent non-existent frameworks or unrelated subsystems."""


def build_task_generation_prompt(
    repository_name: str,
    architecture_style: str,
    frameworks: list[str],
    opportunity_title: str,
    opportunity_description: str,
    category: str,
    difficulty: str,
    affected_files: list[str],
    relevant_functions: list[str],
    expected_behavior: str,
    code_context: str,
) -> str:
    """Render the structured user prompt for generating a single CodingTask JSON object."""
    return f"""Repository: {repository_name}
Architecture Style: {architecture_style}
Detected Frameworks: {', '.join(frameworks) or 'None'}

Selected Opportunity:
- Title: {opportunity_title}
- Description: {opportunity_description}
- Target Category: {category}
- Target Difficulty: {difficulty}
- Affected Files: {', '.join(affected_files)}
- Relevant Existing Functions/Symbols: {', '.join(relevant_functions) or 'N/A'}
- Expected Behavior: {expected_behavior}

Relevant Code Context:
```
{code_context[:4000]}
```

Generate a complete coding task JSON object with these exact keys:
- title (string)
- problem_statement (string, clear engineering problem statement)
- background_context (string, how this fits into the existing repository)
- functional_requirements (array of >= 3 specific strings)
- technical_requirements (array of >= 2 specific strings)
- acceptance_criteria (array of >= 3 verifiable strings)
- input_output_specs (array of >= 1 objects with keys: input_description, output_description, example_input, example_output)
- edge_cases (array of >= 3 boundary/error cases)
- constraints (array of >= 2 engineering constraints)
- expected_modified_files (array of >= 1 repository file paths)
- category (must be "{category}")
- difficulty (must be "{difficulty}")
- estimated_completion_minutes (integer: easy 15-60, medium 45-120, hard 90-240)
- testing_requirements (array of >= 2 automated test requirements)"""


SOLUTION_GENERATION_PROMPT_VERSION = "v1.0"

SOLUTION_GENERATION_SYSTEM_PROMPT = """You are a Senior Full-Stack Engineer implementing a reference solution for a coding task in an existing repository.

Rules:
1. Return ONLY valid JSON.
2. Modify ONLY the files listed in `expected_modified_files` (unless a small companion test/helper is strictly required).
3. Preserve all existing public functions, classes, and API routes.
4. Handle all edge cases and invalid inputs explicitly.
5. Output complete updated file contents (not partial diffs) so files compile cleanly."""


def build_solution_generation_prompt(
    task_title: str,
    problem_statement: str,
    functional_requirements: list[str],
    technical_requirements: list[str],
    edge_cases: list[str],
    file_contents: dict[str, str],
) -> str:
    """Render the prompt for generating a ReferenceSolution JSON payload."""
    files_block = "\n\n".join(
        f"=== {path} ===\n```\n{content[:4000]}\n```"
        for path, content in file_contents.items()
    )
    return f"""Task: {task_title}
Problem Statement: {problem_statement}

Functional Requirements:
{chr(10).join(f'- {r}' for r in functional_requirements)}

Technical Requirements:
{chr(10).join(f'- {r}' for r in technical_requirements)}

Edge Cases:
{chr(10).join(f'- {r}' for r in edge_cases)}

Current File Contents:
{files_block}

Return a JSON object with:
- implementation_files: array of {{file_path, action ("modify"|"create"), updated_content, diff_summary}}
- explanation: string explaining the changes
- dependency_changes: array of strings (empty if none needed)"""


TEST_GENERATION_PROMPT_VERSION = "v1.0"

TEST_GENERATION_SYSTEM_PROMPT = """You are a QA Automation Architect generating comprehensive, runnable automated test suites for a coding task.

Rules:
1. Return ONLY valid JSON.
2. Cover functional requirements, acceptance criteria, boundary conditions, invalid inputs, error handling, and regression scenarios.
3. Explicitly map every test case to the requirement strings it verifies."""


def build_test_generation_prompt(
    task_title: str,
    functional_requirements: list[str],
    acceptance_criteria: list[str],
    edge_cases: list[str],
    expected_modified_files: list[str],
    code_context: str,
) -> str:
    """Render prompt for generating structured test files and traceability specs."""
    return f"""Task: {task_title}
Target Files: {', '.join(expected_modified_files)}

Functional Requirements:
{chr(10).join(f'- {r}' for r in functional_requirements)}

Acceptance Criteria:
{chr(10).join(f'- {a}' for a in acceptance_criteria)}

Edge Cases:
{chr(10).join(f'- {e}' for e in edge_cases)}

Implementation Context:
```
{code_context[:4000]}
```

Return JSON with:
- test_files: array of {{file_path, framework ("pytest"|"vitest"|"jest"|"playwright"), test_type ("unit"|"integration"|"api"|"frontend_component"|"e2e"), content, test_count}}
- test_cases: array of {{name, test_type, target_file, description, covered_requirements, scenario_category ("happy_path"|"boundary"|"invalid_input"|"error_handling"|"regression")}}"""
