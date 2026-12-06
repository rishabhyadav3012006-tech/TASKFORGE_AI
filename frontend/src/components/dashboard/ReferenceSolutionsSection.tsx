"use client";

import { useState } from "react";
import { CheckCircle2, Code2, Loader2, XCircle } from "lucide-react";
import { generateReferenceSolution } from "@/lib/api";
import type {
  CodingTask,
  ReferenceSolution,
  RepositoryAnalysisReport,
} from "@/types/taskforge";

interface ReferenceSolutionsSectionProps {
  activeRepo: RepositoryAnalysisReport | null;
  tasks: CodingTask[];
  selectedTask: CodingTask | null;
  solutions: Record<string, ReferenceSolution>;
  onSolutionGenerated: (solution: ReferenceSolution) => void;
}

export function ReferenceSolutionsSection({
  activeRepo,
  tasks,
  selectedTask,
  solutions,
  onSolutionGenerated,
}: ReferenceSolutionsSectionProps) {
  const [taskId, setTaskId] = useState(selectedTask?.task_id ?? tasks[0]?.task_id ?? "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeTask =
    tasks.find((t) => t.task_id === taskId) ?? selectedTask ?? tasks[0] ?? null;
  const solution = activeTask ? solutions[activeTask.task_id] : undefined;

  const handleGenerate = async () => {
    if (!activeRepo || !activeTask) return;
    setLoading(true);
    setError(null);
    try {
      const res = await generateReferenceSolution(activeRepo.root_path, activeTask);
      onSolutionGenerated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate solution");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="glass-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex flex-1 flex-wrap items-center gap-3">
          <Code2 className="h-5 w-5 text-indigo-600" />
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

        <button
          type="button"
          disabled={!activeRepo || !activeTask || loading}
          onClick={handleGenerate}
          className="btn-primary"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          Generate Reference Solution
        </button>
      </div>

      {error && <p className="text-xs font-medium text-rose-600">{error}</p>}

      {solution ? (
        <div className="space-y-6">
          <div className="glass-card space-y-3 p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {solution.accepted ? (
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                ) : (
                  <XCircle className="h-5 w-5 text-rose-600" />
                )}
                <h4 className="text-base font-semibold text-slate-900">
                  Solution {solution.solution_id} (
                  {solution.accepted ? "Verified & Accepted" : "Rejected"})
                </h4>
              </div>
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5">
                  Compiles: {solution.verification.compiles ? "Yes" : "No"}
                </span>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5">
                  Imports: {solution.verification.imports_valid ? "Valid" : "Invalid"}
                </span>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5">
                  Symbols Preserved:{" "}
                  {solution.verification.preserves_existing_symbols ? "Yes" : "No"}
                </span>
              </div>
            </div>
            <p className="text-sm text-slate-700">{solution.explanation}</p>
          </div>

          {solution.implementation_files.map((fc) => (
            <div key={fc.file_path} className="glass-card space-y-3 p-5">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-indigo-700">
                  {fc.file_path} ({fc.action})
                </span>
                <span className="text-xs text-slate-500">{fc.diff_summary}</span>
              </div>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div>
                  <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Original Code
                  </p>
                  <pre className="max-h-72 overflow-auto rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-xs text-slate-700">
                    {fc.original_content ?? "(new file)"}
                  </pre>
                </div>
                <div>
                  <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-emerald-700">
                    Modified Reference Implementation
                  </p>
                  <pre className="max-h-72 overflow-auto rounded-xl border border-emerald-200 bg-slate-900 p-3 font-mono text-xs text-emerald-100">
                    {fc.updated_content}
                  </pre>
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="glass-card flex h-56 items-center justify-center text-sm text-slate-500">
          Select a task and click Generate Reference Solution to inspect code changes.
        </div>
      )}
    </div>
  );
}
