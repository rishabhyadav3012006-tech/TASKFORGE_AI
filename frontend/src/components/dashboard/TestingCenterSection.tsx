"use client";

import { useState } from "react";
import { FlaskConical, Loader2, Play } from "lucide-react";
import { generateTests, validateTask } from "@/lib/api";
import type {
  CodingTask,
  GeneratedTestSuite,
  ReferenceSolution,
  RepositoryAnalysisReport,
  ValidationResult,
} from "@/types/taskforge";

interface TestingCenterSectionProps {
  activeRepo: RepositoryAnalysisReport | null;
  tasks: CodingTask[];
  selectedTask: CodingTask | null;
  solutions: Record<string, ReferenceSolution>;
  testSuites: Record<string, GeneratedTestSuite>;
  validations: ValidationResult[];
  onSuiteGenerated: (suite: GeneratedTestSuite) => void;
  onValidated: (result: ValidationResult) => void;
}

export function TestingCenterSection({
  activeRepo,
  tasks,
  selectedTask,
  solutions,
  testSuites,
  validations,
  onSuiteGenerated,
  onValidated,
}: TestingCenterSectionProps) {
  const [taskId, setTaskId] = useState(selectedTask?.task_id ?? tasks[0]?.task_id ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeTask =
    tasks.find((t) => t.task_id === taskId) ?? selectedTask ?? tasks[0] ?? null;
  const solution = activeTask ? solutions[activeTask.task_id] : undefined;
  const suite = activeTask ? testSuites[activeTask.task_id] : undefined;
  const latestValidation = activeTask
    ? validations.find((v) => v.task_id === activeTask.task_id)
    : undefined;

  const handleGenerateTests = async () => {
    if (!activeRepo || !activeTask) return;
    setBusy(true);
    setError(null);
    try {
      const res = await generateTests(activeRepo.root_path, activeTask, solution);
      onSuiteGenerated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Test generation failed");
    } finally {
      setBusy(false);
    }
  };

  const handleRunValidation = async () => {
    if (!activeRepo || !activeTask || !solution || !suite) return;
    setBusy(true);
    setError(null);
    try {
      const res = await validateTask(
        activeRepo.root_path,
        activeTask,
        solution,
        suite
      );
      onValidated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation execution failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="glass-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex flex-1 items-center gap-3">
          <FlaskConical className="h-5 w-5 text-indigo-600" />
          <select
            value={activeTask?.task_id ?? ""}
            onChange={(e) => setTaskId(e.target.value)}
            className="glass-input max-w-md"
          >
            {tasks.length === 0 ? (
              <option value="">No tasks available</option>
            ) : (
              tasks.map((t) => (
                <option key={t.task_id} value={t.task_id}>
                  {t.task_id} — {t.title}
                </option>
              ))
            )}
          </select>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!activeRepo || !activeTask || busy}
            onClick={handleGenerateTests}
            className="btn-secondary"
          >
            {busy && <Loader2 className="h-4 w-4 animate-spin" />}
            Generate Test Suite
          </button>
          <button
            type="button"
            disabled={!activeRepo || !activeTask || !solution || !suite || busy}
            onClick={handleRunValidation}
            className="btn-primary"
          >
            {busy ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            Execute in Isolated Sandbox
          </button>
        </div>
      </div>

      {error && <p className="text-xs font-medium text-rose-600">{error}</p>}

      {latestValidation && (
        <div className="glass-card space-y-4 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h4 className="text-base font-semibold text-slate-900">
                Execution Outcome: {latestValidation.status}
              </h4>
              <p className="text-xs text-slate-500">
                Isolation: {latestValidation.isolation_mode} • Workspace destroyed:{" "}
                {latestValidation.workspace_destroyed ? "Yes" : "No"} •{" "}
                {latestValidation.duration_ms}ms
              </p>
            </div>
            <div className="flex gap-3 text-xs font-medium">
              <span className="rounded-xl bg-emerald-50 px-3 py-1.5 text-emerald-700">
                Passed: {latestValidation.test_summary.passed}
              </span>
              <span className="rounded-xl bg-rose-50 px-3 py-1.5 text-rose-700">
                Failed: {latestValidation.test_summary.failed}
              </span>
              <span className="rounded-xl bg-indigo-50 px-3 py-1.5 text-indigo-700">
                Pass Rate: {latestValidation.test_summary.pass_rate_pct}%
              </span>
            </div>
          </div>

          <div className="space-y-2">
            {latestValidation.step_logs.map((log) => (
              <div
                key={log.step_name}
                className="rounded-xl border border-slate-200 bg-slate-900 p-3 text-xs text-slate-100"
              >
                <div className="mb-1 flex items-center justify-between font-mono text-[11px] text-slate-400">
                  <span>
                    {log.step_name} — {log.command}
                  </span>
                  <span>
                    exit={log.exit_code} ({log.duration_ms}ms)
                  </span>
                </div>
                <pre className="max-h-40 overflow-auto whitespace-pre-wrap font-mono text-[11px]">
                  {log.stdout || log.stderr || "(no output)"}
                </pre>
              </div>
            ))}
          </div>
        </div>
      )}

      {suite && (
        <div className="glass-card space-y-4 p-6">
          <div className="flex items-center justify-between">
            <h4 className="text-sm font-semibold text-slate-900">
              Requirement Traceability & Coverage (
              {suite.coverage_report.requirement_coverage_pct}%)
            </h4>
            <span className="text-xs text-slate-500">
              {suite.coverage_report.covered_requirements}/
              {suite.coverage_report.total_requirements} requirements covered
            </span>
          </div>
          <div className="space-y-2">
            {suite.coverage_report.traceability_matrix.map((row) => (
              <div
                key={row.requirement}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white/75 px-4 py-2 text-xs"
              >
                <span className="text-slate-700">{row.requirement}</span>
                <span className="font-mono text-[11px] text-indigo-700">
                  {row.linked_test_names.join(", ") || "Uncovered"}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
