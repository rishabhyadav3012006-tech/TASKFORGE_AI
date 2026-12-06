"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, Sparkles } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { generateTasks } from "@/lib/api";
import type {
  CodingTask,
  DifficultyLevel,
  RepositoryAnalysisReport,
  TaskCategory,
} from "@/types/taskforge";

const ALL_CATEGORIES: TaskCategory[] = [
  "feature_development",
  "bug_fixing",
  "api_development",
  "database_modifications",
  "frontend_development",
  "backend_development",
  "refactoring",
  "performance_optimization",
  "security_improvements",
];

const formSchema = z.object({
  count: z.coerce.number().int().min(1).max(15),
  difficulty: z.enum(["all", "easy", "medium", "hard"]),
  category: z.string(),
});

type GeneratorFormValues = z.infer<typeof formSchema>;

interface TaskGeneratorSectionProps {
  activeRepo: RepositoryAnalysisReport | null;
  onTasksGenerated: (tasks: CodingTask[]) => void;
  onSelectTask: (task: CodingTask) => void;
}

export function TaskGeneratorSection({
  activeRepo,
  onTasksGenerated,
  onSelectTask,
}: TaskGeneratorSectionProps) {
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastBatch, setLastBatch] = useState<CodingTask[]>([]);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<GeneratorFormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: { count: 3, difficulty: "all", category: "all" },
  });

  const onSubmit = async (values: GeneratorFormValues) => {
    if (!activeRepo) return;
    setLoading(true);
    setError(null);
    setStatusMsg("Detecting opportunities and generating validated tasks...");
    try {
      const difficulties: DifficultyLevel[] | undefined =
        values.difficulty === "all"
          ? ["easy", "medium", "hard"]
          : [values.difficulty];
      const categories: TaskCategory[] | undefined =
        values.category === "all"
          ? undefined
          : [values.category as TaskCategory];

      const res = await generateTasks({
        repo_path: activeRepo.root_path,
        count: values.count,
        difficulties,
        categories,
      });
      setLastBatch(res.tasks);
      onTasksGenerated(res.tasks);
      setStatusMsg(
        `Generated ${res.total_generated} task(s)` +
          (res.total_rejected > 0
            ? ` (${res.total_rejected} rejected by validator)`
            : "")
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Task generation failed");
      setStatusMsg(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit(onSubmit)} className="glass-card space-y-4 p-6">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              AI Coding Task Generator
            </h3>
            <p className="text-xs text-slate-500">
              {activeRepo
                ? `Target repository: ${activeRepo.repository_name}`
                : "Analyze a repository first in Repository Analyzer."}
            </p>
          </div>
          <Sparkles className="h-5 w-5 text-indigo-600" />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">
              Task Quantity
            </label>
            <input
              type="number"
              min={1}
              max={15}
              className="glass-input"
              {...register("count")}
            />
            {errors.count && (
              <p className="mt-1 text-xs text-rose-600">{errors.count.message}</p>
            )}
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">
              Difficulty Level
            </label>
            <select className="glass-input" {...register("difficulty")}>
              <option value="all">Mixed (Easy, Medium, Hard)</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">
              Task Category
            </label>
            <select className="glass-input" {...register("category")}>
              <option value="all">Auto-Select Across Categories</option>
              {ALL_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat.replace(/_/g, " ")}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <button
            type="submit"
            disabled={!activeRepo || loading}
            className="btn-primary"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            Generate Coding Tasks
          </button>
          {statusMsg && (
            <span className="text-xs font-medium text-emerald-700">
              {statusMsg}
            </span>
          )}
          {error && (
            <span className="text-xs font-medium text-rose-600">{error}</span>
          )}
        </div>
      </form>

      {lastBatch.length > 0 && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {lastBatch.map((task) => (
            <div key={task.task_id} className="glass-card space-y-3 p-5">
              <div className="flex items-start justify-between gap-3">
                <h4 className="text-sm font-semibold text-slate-900">
                  {task.title}
                </h4>
                <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium capitalize text-indigo-700">
                  {task.difficulty}
                </span>
              </div>
              <p className="line-clamp-2 text-xs text-slate-600">
                {task.problem_statement}
              </p>
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span>{task.category.replace(/_/g, " ")}</span>
                <button
                  type="button"
                  onClick={() => onSelectTask(task)}
                  className="font-medium text-indigo-600 hover:text-indigo-800"
                >
                  Inspect Task →
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
