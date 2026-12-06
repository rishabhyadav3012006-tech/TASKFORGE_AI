"use client";

import { useState } from "react";
import { Code2, FlaskConical, Search } from "lucide-react";
import type { CodingTask } from "@/types/taskforge";

interface TaskExplorerSectionProps {
  tasks: CodingTask[];
  selectedTask: CodingTask | null;
  onSelectTask: (task: CodingTask) => void;
  onGenerateSolution: (task: CodingTask) => void;
  onGenerateTests: (task: CodingTask) => void;
}

export function TaskExplorerSection({
  tasks,
  selectedTask,
  onSelectTask,
  onGenerateSolution,
  onGenerateTests,
}: TaskExplorerSectionProps) {
  const [query, setQuery] = useState("");
  const [diffFilter, setDiffFilter] = useState("all");

  const filtered = tasks.filter((t) => {
    const matchesDiff = diffFilter === "all" || t.difficulty === diffFilter;
    const q = query.toLowerCase();
    const matchesQuery =
      !q ||
      t.title.toLowerCase().includes(q) ||
      t.problem_statement.toLowerCase().includes(q) ||
      t.expected_modified_files.some((f) => f.toLowerCase().includes(q));
    return matchesDiff && matchesQuery;
  });

  const active = selectedTask ?? filtered[0] ?? null;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <div className="glass-card space-y-3 p-4">
        <div className="relative">
          <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search tasks or files..."
            className="glass-input pl-9"
          />
        </div>
        <select
          value={diffFilter}
          onChange={(e) => setDiffFilter(e.target.value)}
          className="glass-input"
        >
          <option value="all">All Difficulties</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>

        <div className="max-h-[480px] space-y-2 overflow-auto pr-1">
          {filtered.length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">
              No matching tasks found.
            </p>
          ) : (
            filtered.map((task) => (
              <button
                key={task.task_id}
                type="button"
                onClick={() => onSelectTask(task)}
                className={`w-full rounded-xl border p-3 text-left transition ${
                  active?.task_id === task.task_id
                    ? "border-indigo-400 bg-indigo-50/70"
                    : "border-slate-200/70 bg-white/70 hover:bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] text-slate-500">
                    {task.task_id}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium capitalize text-slate-700">
                    {task.difficulty}
                  </span>
                </div>
                <p className="mt-1 text-xs font-semibold text-slate-900">
                  {task.title}
                </p>
              </button>
            ))
          )}
        </div>
      </div>

      <div className="glass-card p-6 lg:col-span-2">
        {active ? (
          <div className="space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <span className="font-mono text-xs text-indigo-600">
                  {active.task_id} • {active.category.replace(/_/g, " ")} •{" "}
                  {active.estimated_completion_minutes} min
                </span>
                <h3 className="mt-1 text-lg font-semibold text-slate-900">
                  {active.title}
                </h3>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => onGenerateSolution(active)}
                  className="btn-primary"
                >
                  <Code2 className="h-4 w-4" />
                  Reference Solution
                </button>
                <button
                  type="button"
                  onClick={() => onGenerateTests(active)}
                  className="btn-secondary"
                >
                  <FlaskConical className="h-4 w-4" />
                  Generate Tests
                </button>
              </div>
            </div>

            <p className="text-sm text-slate-700">{active.problem_statement}</p>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl bg-white/75 p-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Functional Requirements
                </h4>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-700">
                  {active.functional_requirements.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </div>
              <div className="rounded-xl bg-white/75 p-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Acceptance Criteria
                </h4>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-700">
                  {active.acceptance_criteria.map((a) => (
                    <li key={a}>{a}</li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl bg-white/75 p-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Edge Cases
                </h4>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-700">
                  {active.edge_cases.map((e) => (
                    <li key={e}>{e}</li>
                  ))}
                </ul>
              </div>
              <div className="rounded-xl bg-white/75 p-4">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Affected Files
                </h4>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {active.expected_modified_files.map((f) => (
                    <span
                      key={f}
                      className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono text-xs text-slate-700"
                    >
                      {f}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex h-64 items-center justify-center text-sm text-slate-500">
            Select or generate a task to inspect its requirements and criteria.
          </div>
        )}
      </div>
    </div>
  );
}
