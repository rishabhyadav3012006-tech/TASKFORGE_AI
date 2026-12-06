"use client";

import {
  CheckCircle2,
  FolderGit2,
  Layers,
  ListChecks,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type {
  CodingTask,
  QualityEvaluationReport,
  ReferenceSolution,
  RepositoryAnalysisReport,
  ValidationResult,
} from "@/types/taskforge";

interface OverviewSectionProps {
  repositories: RepositoryAnalysisReport[];
  tasks: CodingTask[];
  solutions: Record<string, ReferenceSolution>;
  validations: ValidationResult[];
  qualityReport: QualityEvaluationReport | null;
  onNavigate: (tab: string) => void;
}

export function OverviewSection({
  repositories,
  tasks,
  solutions,
  validations,
  qualityReport,
  onNavigate,
}: OverviewSectionProps) {
  const validatedTaskIds = new Set(
    validations.filter((v) => v.status === "Passed").map((v) => v.task_id)
  );
  const solutionList = Object.values(solutions);
  const solutionSuccessRate =
    solutionList.length > 0
      ? Math.round(
          (solutionList.filter((s) => s.accepted).length / solutionList.length) *
            100
        )
      : 0;

  const avgTestPassRate =
    validations.length > 0
      ? Math.round(
          validations.reduce((acc, v) => acc + v.test_summary.pass_rate_pct, 0) /
            validations.length
        )
      : 0;

  const diversityScore = qualityReport
    ? Math.round(qualityReport.diversity.diversity_score)
    : 0;

  const cards = [
    {
      label: "Repositories Analyzed",
      value: String(repositories.length),
      icon: FolderGit2,
      accent: "from-indigo-500/15 to-blue-500/15 text-indigo-700",
    },
    {
      label: "Tasks Generated",
      value: String(tasks.length),
      icon: ListChecks,
      accent: "from-violet-500/15 to-purple-500/15 text-violet-700",
    },
    {
      label: "Validated Tasks",
      value: String(validatedTaskIds.size),
      icon: CheckCircle2,
      accent: "from-emerald-500/15 to-teal-500/15 text-emerald-700",
    },
    {
      label: "Reference Solution Success",
      value: solutionList.length > 0 ? `${solutionSuccessRate}%` : "—",
      icon: ShieldCheck,
      accent: "from-sky-500/15 to-cyan-500/15 text-sky-700",
    },
    {
      label: "Test Pass Rate",
      value: validations.length > 0 ? `${avgTestPassRate}%` : "—",
      icon: Layers,
      accent: "from-amber-500/15 to-orange-500/15 text-amber-700",
    },
    {
      label: "Task Diversity Score",
      value: qualityReport ? `${diversityScore}/100` : "—",
      icon: Sparkles,
      accent: "from-pink-500/15 to-rose-500/15 text-rose-700",
    },
  ];

  const categoryCounts = tasks.reduce<Record<string, number>>((acc, t) => {
    const label = t.category.replace(/_/g, " ");
    acc[label] = (acc[label] || 0) + 1;
    return acc;
  }, {});
  const chartData = Object.entries(categoryCounts).map(([name, count]) => ({
    name,
    count,
  }));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="glass-card p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
                  {card.label}
                </span>
                <div
                  className={`flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br ${card.accent}`}
                >
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-3xl font-semibold tracking-tight text-slate-900">
                {card.value}
              </p>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="glass-card p-6">
          <h3 className="text-sm font-semibold text-slate-800">
            Generated Tasks by Category
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Live distribution from analyzed repositories
          </p>
          {chartData.length > 0 ? (
            <div className="mt-4 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#6366f1" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="mt-6 flex h-48 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-white/50 p-6 text-center">
              <p className="text-sm text-slate-500">
                No tasks generated yet. Analyze a repository to begin.
              </p>
              <button
                type="button"
                onClick={() => onNavigate("analyzer")}
                className="btn-primary mt-3"
              >
                Open Repository Analyzer
              </button>
            </div>
          )}
        </div>

        <div className="glass-card p-6">
          <h3 className="text-sm font-semibold text-slate-800">
            Recent Validation Runs
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Isolated sandbox execution results
          </p>
          {validations.length > 0 ? (
            <div className="mt-4 space-y-2.5">
              {validations.slice(0, 5).map((val) => (
                <div
                  key={val.execution_id}
                  className="flex items-center justify-between rounded-xl border border-slate-200/70 bg-white/75 px-4 py-2.5 text-sm"
                >
                  <div>
                    <p className="font-mono text-xs font-medium text-slate-800">
                      {val.task_id}
                    </p>
                    <p className="text-xs text-slate-500">
                      {val.test_summary.passed}/{val.test_summary.total_tests}{" "}
                      tests passed ({val.duration_ms}ms)
                    </p>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                      val.status === "Passed"
                        ? "bg-emerald-100 text-emerald-700"
                        : val.status === "Partially Passed"
                          ? "bg-amber-100 text-amber-700"
                          : "bg-rose-100 text-rose-700"
                    }`}
                  >
                    {val.status}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="mt-6 flex h-48 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-white/50 p-6 text-center">
              <p className="text-sm text-slate-500">
                No isolated validations executed yet.
              </p>
              <button
                type="button"
                onClick={() => onNavigate("testing")}
                className="btn-secondary mt-3"
              >
                Go to Testing Center
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
