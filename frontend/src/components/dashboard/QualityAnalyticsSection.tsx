"use client";

import { useState } from "react";
import { BarChart3, Loader2 } from "lucide-react";
import {
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { evaluateQuality } from "@/lib/api";
import type {
  CodingTask,
  GeneratedTestSuite,
  QualityEvaluationReport,
  ReferenceSolution,
  RepositoryAnalysisReport,
  ValidationResult,
} from "@/types/taskforge";

interface QualityAnalyticsSectionProps {
  activeRepo: RepositoryAnalysisReport | null;
  tasks: CodingTask[];
  solutions: Record<string, ReferenceSolution>;
  testSuites: Record<string, GeneratedTestSuite>;
  validations: ValidationResult[];
  qualityReport: QualityEvaluationReport | null;
  onEvaluated: (report: QualityEvaluationReport) => void;
}

export function QualityAnalyticsSection({
  activeRepo,
  tasks,
  solutions,
  testSuites,
  validations,
  qualityReport,
  onEvaluated,
}: QualityAnalyticsSectionProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleEvaluate = async () => {
    if (!tasks.length) return;
    setLoading(true);
    setError(null);
    try {
      const report = await evaluateQuality({
        repository_name: activeRepo?.repository_name ?? "workspace",
        tasks,
        analysis: activeRepo,
        solutions: Object.values(solutions),
        test_suites: Object.values(testSuites),
        validations,
      });
      onEvaluated(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setLoading(false);
    }
  };

  const radarData = qualityReport
    ? [
        {
          metric: "Semantic Uniqueness",
          score: Math.round(
            (1 - qualityReport.diversity.avg_semantic_similarity) * 100
          ),
        },
        {
          metric: "File Variation",
          score: Math.round(qualityReport.diversity.file_variation_ratio * 100),
        },
        {
          metric: "Category Spread",
          score: Math.round(qualityReport.diversity.category_entropy_score * 100),
        },
        {
          metric: "Difficulty Spread",
          score: Math.round(qualityReport.diversity.difficulty_spread_score * 100),
        },
        {
          metric: "Behavior Variation",
          score: Math.round(qualityReport.diversity.behavior_variation_score * 100),
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="glass-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-5 w-5 text-indigo-600" />
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Task Quality, Diversity & Reliability Analytics
            </h3>
            <p className="text-xs text-slate-500">
              Scores are strictly backed by TF-IDF similarity and actual
              execution evidence.
            </p>
          </div>
        </div>
        <button
          type="button"
          disabled={tasks.length === 0 || loading}
          onClick={handleEvaluate}
          className="btn-primary"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          Run Quality & Diversity Evaluation
        </button>
      </div>

      {error && <p className="text-xs font-medium text-rose-600">{error}</p>}

      {qualityReport ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="glass-card p-6">
            <h4 className="text-sm font-semibold text-slate-800">
              Diversity Dimensions ({qualityReport.diversity.diversity_score}/100)
            </h4>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart data={radarData}>
                  <PolarGrid />
                  <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Radar
                    dataKey="score"
                    stroke="#6366f1"
                    fill="#6366f1"
                    fillOpacity={0.35}
                  />
                </RadarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="glass-card space-y-4 p-6">
            <h4 className="text-sm font-semibold text-slate-800">
              Reliability & Duplication Summary
            </h4>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-white/75 p-3">
                <p className="text-[11px] text-slate-500">Average Quality</p>
                <p className="text-xl font-semibold text-slate-900">
                  {qualityReport.average_quality_score}/100
                </p>
              </div>
              <div className="rounded-xl bg-white/75 p-3">
                <p className="text-[11px] text-slate-500">Reliability Score</p>
                <p className="text-xl font-semibold text-slate-900">
                  {qualityReport.reliability.has_execution_evidence
                    ? `${qualityReport.reliability.reliability_score}/100`
                    : "No Executions"}
                </p>
              </div>
              <div className="rounded-xl bg-white/75 p-3">
                <p className="text-[11px] text-slate-500">Duplicate Pairs</p>
                <p className="text-xl font-semibold text-slate-900">
                  {qualityReport.diversity.duplicate_count}
                </p>
              </div>
              <div className="rounded-xl bg-white/75 p-3">
                <p className="text-[11px] text-slate-500">Repeatability Match</p>
                <p className="text-xl font-semibold text-slate-900">
                  {qualityReport.reliability.repeated_execution_match_pct}%
                </p>
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="glass-card flex h-56 items-center justify-center text-sm text-slate-500">
          Generate tasks and run evaluation to view diversity, quality, and
          reliability analytics.
        </div>
      )}
    </div>
  );
}
