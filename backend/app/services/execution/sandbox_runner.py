"""Isolated workspace execution and validation pipeline (Phase 6)."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from app.models.solutions import ReferenceSolution
from app.models.tasks import CodingTask
from app.models.tests import GeneratedTestSuite
from app.models.validation import (
    ExecutionStepLog,
    IsolationConfig,
    TestRunSummary,
    ValidationResult,
    ValidationStatus,
)

PYTEST_COUNT_RE = re.compile(r"(\d+)\s+(passed|failed|errors?|skipped)")


class IsolatedExecutionEngine:
    """Executes reference solutions and automated tests inside an isolated workspace."""

    def validate(
        self,
        repo_path: str | Path,
        task: CodingTask,
        reference_solution: ReferenceSolution,
        test_suite: GeneratedTestSuite,
        config: IsolationConfig | None = None,
    ) -> ValidationResult:
        """Run the 10-step isolated validation workflow and destroy the workspace afterward."""
        cfg = config or IsolationConfig()
        root = Path(repo_path).resolve()
        if not root.exists() or not root.is_dir():
            raise ValueError(f"Invalid repository directory: {root}")

        started_ns = time.perf_counter_ns()
        execution_id = f"exec_{uuid.uuid4().hex[:10]}"
        step_logs: list[ExecutionStepLog] = []
        isolation_mode = (
            "docker_container"
            if (cfg.use_docker_if_available and self._docker_available())
            else "restricted_subprocess"
        )

        # 1. Create isolated temporary workspace
        tmp_base = Path(tempfile.mkdtemp(prefix="taskforge_exec_"))
        workspace = tmp_base / "repo"
        workspace_destroyed = False

        static_ok = False
        build_ok = False
        tests_ok = False
        test_summary = TestRunSummary()
        status: ValidationStatus = "Execution Error"

        try:
            # 2. Copy original repository into isolated workspace
            shutil.copytree(
                root,
                workspace,
                ignore=shutil.ignore_patterns(
                    ".git", "node_modules", ".venv", "venv", "__pycache__", ".next", "dist", "build"
                ),
            )

            # 3. Apply reference solution & generated test files inside workspace
            self._apply_solution_and_tests(workspace, reference_solution, test_suite)

            # 4. Controlled dependency installation (if explicitly enabled)
            if cfg.install_dependencies and (workspace / "requirements.txt").is_file():
                dep_log = self._run_step(
                    step_name="install_dependencies",
                    cmd=[
                        sys.executable,
                        "-m",
                        "pip",
                        "install",
                        "--quiet",
                        "--disable-pip-version-check",
                        "-r",
                        "requirements.txt",
                    ],
                    cwd=workspace,
                    timeout=cfg.timeout_seconds,
                    isolation_mode=isolation_mode,
                    cfg=cfg,
                )
                step_logs.append(dep_log)

            # 5. Static analysis (ruff on Python files)
            py_files_exist = any(workspace.rglob("*.py"))
            if py_files_exist:
                static_log = self._run_step(
                    step_name="static_analysis",
                    cmd=[sys.executable, "-m", "ruff", "check", "--select", "E4,E7,E9,F", "."],
                    cwd=workspace,
                    timeout=cfg.timeout_seconds,
                    isolation_mode=isolation_mode,
                    cfg=cfg,
                )
                step_logs.append(static_log)
                static_ok = static_log.exit_code == 0 and not static_log.timed_out
            else:
                static_ok = True

            # 6. Build / compilation check
            if py_files_exist:
                build_log = self._run_step(
                    step_name="build_compile",
                    cmd=[sys.executable, "-m", "compileall", "-q", "."],
                    cwd=workspace,
                    timeout=cfg.timeout_seconds,
                    isolation_mode=isolation_mode,
                    cfg=cfg,
                )
                step_logs.append(build_log)
                build_ok = build_log.exit_code == 0 and not build_log.timed_out
            else:
                build_ok = True

            # 7. Execute automated tests (pytest)
            has_pytest_files = any(tf.framework == "pytest" for tf in test_suite.test_files)
            if has_pytest_files:
                test_log = self._run_step(
                    step_name="execute_tests",
                    cmd=[sys.executable, "-m", "pytest", "-v", "--tb=short"],
                    cwd=workspace,
                    timeout=cfg.timeout_seconds,
                    isolation_mode=isolation_mode,
                    cfg=cfg,
                )
                step_logs.append(test_log)
                # 8. Collect test output
                test_summary = self._parse_pytest_output(test_log.stdout + "\n" + test_log.stderr)
                tests_ok = (
                    test_log.exit_code == 0
                    and not test_log.timed_out
                    and test_summary.passed > 0
                    and test_summary.failed == 0
                    and test_summary.errors == 0
                )
                # 9. Determine validation status
                status = self._classify_status(
                    static_ok=static_ok,
                    build_ok=build_ok,
                    test_log=test_log,
                    summary=test_summary,
                )
            else:
                status = "Passed" if (static_ok and build_ok) else "Failed"
                tests_ok = static_ok and build_ok

        finally:
            # 10. Always destroy the temporary workspace
            shutil.rmtree(tmp_base, ignore_errors=True)
            workspace_destroyed = not tmp_base.exists()

        duration_ms = int((time.perf_counter_ns() - started_ns) / 1_000_000)

        return ValidationResult(
            execution_id=execution_id,
            task_id=task.task_id,
            solution_id=reference_solution.solution_id,
            suite_id=test_suite.suite_id,
            status=status,
            static_analysis_passed=static_ok,
            build_passed=build_ok,
            tests_passed=tests_ok,
            test_summary=test_summary,
            step_logs=step_logs,
            workspace_destroyed=workspace_destroyed,
            isolation_mode=isolation_mode,  # type: ignore[arg-type]
            environment_metadata={
                "python_version": platform.python_version(),
                "platform": platform.system(),
                "timeout_seconds": cfg.timeout_seconds,
                "memory_limit_mb": cfg.memory_limit_mb,
                "network_disabled": cfg.network_disabled,
            },
            duration_ms=duration_ms,
        )

    def _apply_solution_and_tests(
        self,
        workspace: Path,
        solution: ReferenceSolution,
        test_suite: GeneratedTestSuite,
    ) -> None:
        ws_resolved = workspace.resolve()
        for fc in solution.implementation_files:
            target = (workspace / fc.file_path).resolve()
            if ws_resolved not in target.parents and target != ws_resolved:
                raise ValueError(f"Blocked path traversal in solution: {fc.file_path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(fc.updated_content, encoding="utf-8")

        for tf in test_suite.test_files:
            target = (workspace / tf.file_path).resolve()
            if ws_resolved not in target.parents and target != ws_resolved:
                raise ValueError(f"Blocked path traversal in test file: {tf.file_path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(tf.content, encoding="utf-8")

    def _run_step(
        self,
        step_name: str,
        cmd: list[str],
        cwd: Path,
        timeout: int,
        isolation_mode: str,
        cfg: IsolationConfig,
    ) -> ExecutionStepLog:
        actual_cmd = cmd
        if isolation_mode == "docker_container":
            network_flag = ["--network", "none"] if cfg.network_disabled else []
            actual_cmd = [
                "docker",
                "run",
                "--rm",
                *network_flag,
                "--memory",
                f"{cfg.memory_limit_mb}m",
                "--cpus",
                "1",
                "-v",
                f"{cwd}:/workspace",
                "-w",
                "/workspace",
                "python:3.12-slim",
                *(["python", *cmd[1:]] if cmd[0] == sys.executable else cmd),
            ]

        sanitized_env = self._build_sanitized_env(cwd)
        started = time.perf_counter_ns()
        try:
            proc = subprocess.run(
                actual_cmd,
                cwd=str(cwd),
                env=sanitized_env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            elapsed = int((time.perf_counter_ns() - started) / 1_000_000)
            return ExecutionStepLog(
                step_name=step_name,
                command=" ".join(cmd),
                exit_code=proc.returncode,
                duration_ms=elapsed,
                stdout=proc.stdout[-8000:],
                stderr=proc.stderr[-4000:],
                timed_out=False,
            )
        except subprocess.TimeoutExpired as exc:
            elapsed = int((time.perf_counter_ns() - started) / 1_000_000)
            return ExecutionStepLog(
                step_name=step_name,
                command=" ".join(cmd),
                exit_code=124,
                duration_ms=elapsed,
                stdout=(exc.stdout or "")[-4000:] if isinstance(exc.stdout, str) else "",
                stderr=f"Timed out after {timeout}s",
                timed_out=True,
            )

    def _build_sanitized_env(self, workspace: Path) -> dict[str, str]:
        """Construct a minimal environment stripping API keys and host secrets."""
        env: dict[str, str] = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUNBUFFERED": "1",
            "PYTHONPATH": str(workspace),
            "HOME": str(workspace),
        }
        for win_var in ("SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP"):
            if win_var in os.environ:
                env[win_var] = os.environ[win_var]
        return env

    def _parse_pytest_output(self, output: str) -> TestRunSummary:
        counts = {"passed": 0, "failed": 0, "errors": 0, "skipped": 0}
        for num_str, label in PYTEST_COUNT_RE.findall(output):
            num = int(num_str)
            if label == "passed":
                counts["passed"] = num
            elif label == "failed":
                counts["failed"] = num
            elif label.startswith("error"):
                counts["errors"] = num
            elif label == "skipped":
                counts["skipped"] = num

        total = counts["passed"] + counts["failed"] + counts["errors"] + counts["skipped"]
        pass_rate = round((counts["passed"] / total) * 100.0, 2) if total > 0 else 0.0
        return TestRunSummary(
            framework="pytest",
            total_tests=total,
            passed=counts["passed"],
            failed=counts["failed"],
            errors=counts["errors"],
            skipped=counts["skipped"],
            pass_rate_pct=pass_rate,
        )

    def _classify_status(
        self,
        static_ok: bool,
        build_ok: bool,
        test_log: ExecutionStepLog,
        summary: TestRunSummary,
    ) -> ValidationStatus:
        if test_log.timed_out or not build_ok or summary.errors > 0 or test_log.exit_code >= 2:
            return "Execution Error"
        if summary.passed > 0 and summary.failed == 0 and static_ok:
            return "Passed"
        if summary.passed > 0 and summary.failed > 0:
            return "Partially Passed"
        return "Failed"

    def _docker_available(self) -> bool:
        try:
            proc = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                timeout=2,
                check=False,
            )
            return proc.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False
