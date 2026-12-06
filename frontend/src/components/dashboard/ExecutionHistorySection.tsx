"use client";

import { History } from "lucide-react";
import type { ValidationResult } from "@/types/taskforge";

interface ExecutionHistorySectionProps {
  validations: ValidationResult[];
}

export function ExecutionHistorySection({
  validations,
}: ExecutionHistorySectionProps) {
  return (
    <div className="glass-card space-y-4 p-6">
      <div className="flex items-center gap-2">
        <History className="h-5 w-5 text-indigo-600" />
        <h3 className="text-base font-semibold text-slate-900">
          Isolated Execution History ({validations.length} runs)
        </h3>
      </div>

      {validations.length === 0 ? (
        <div className="flex h-48 items-center justify-center text-sm text-slate-500">
          No isolated validation runs recorded yet.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-4">Execution ID</th>
                <th className="py-2 pr-4">Task ID</th>
                <th className="py-2 pr-4">Timestamp</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2 pr-4">Tests</th>
                <th className="py-2 pr-4">Duration</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {validations.map((val) => (
                <tr key={val.execution_id}>
                  <td className="py-2.5 pr-4 font-mono text-slate-700">
                    {val.execution_id}
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-slate-700">
                    {val.task_id}
                  </td>
                  <td className="py-2.5 pr-4 text-slate-500">
                    {new Date(val.executed_at).toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-4">
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-medium ${
                        val.status === "Passed"
                          ? "bg-emerald-100 text-emerald-700"
                          : val.status === "Partially Passed"
                            ? "bg-amber-100 text-amber-700"
                            : "bg-rose-100 text-rose-700"
                      }`}
                    >
                      {val.status}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 text-slate-700">
                    {val.test_summary.passed}/{val.test_summary.total_tests}
                  </td>
                  <td className="py-2.5 pr-4 text-slate-500">
                    {val.duration_ms}ms
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
