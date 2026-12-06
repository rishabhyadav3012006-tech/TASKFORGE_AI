"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  BarChart3,
  Code2,
  Compass,
  FlaskConical,
  FolderGit2,
  History,
  LayoutDashboard,
  Menu,
  Sparkles,
  X,
} from "lucide-react";
import { ExecutionHistorySection } from "@/components/dashboard/ExecutionHistorySection";
import { OverviewSection } from "@/components/dashboard/OverviewSection";
import { QualityAnalyticsSection } from "@/components/dashboard/QualityAnalyticsSection";
import { ReferenceSolutionsSection } from "@/components/dashboard/ReferenceSolutionsSection";
import { RepositoryAnalyzerSection } from "@/components/dashboard/RepositoryAnalyzerSection";
import { TaskExplorerSection } from "@/components/dashboard/TaskExplorerSection";
import { TaskGeneratorSection } from "@/components/dashboard/TaskGeneratorSection";
import { TestingCenterSection } from "@/components/dashboard/TestingCenterSection";
import type {
  CodingTask,
  GeneratedTestSuite,
  QualityEvaluationReport,
  ReferenceSolution,
  RepositoryAnalysisReport,
  ValidationResult,
} from "@/types/taskforge";

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "analyzer", label: "Repository Analyzer", icon: FolderGit2 },
  { id: "generator", label: "Task Generator", icon: Sparkles },
  { id: "explorer", label: "Task Explorer", icon: Compass },
  { id: "solutions", label: "Reference Solutions", icon: Code2 },
  { id: "testing", label: "Testing Center", icon: FlaskConical },
  { id: "analytics", label: "Quality Analytics", icon: BarChart3 },
  { id: "history", label: "Execution History", icon: History },
] as const;

export default function DashboardPage() {
  const [activeTab, setActiveTab] = useState<string>("overview");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [repositories, setRepositories] = useState<RepositoryAnalysisReport[]>([]);
  const [activeRepo, setActiveRepo] = useState<RepositoryAnalysisReport | null>(null);
  const [tasks, setTasks] = useState<CodingTask[]>([]);
  const [selectedTask, setSelectedTask] = useState<CodingTask | null>(null);
  const [solutions, setSolutions] = useState<Record<string, ReferenceSolution>>({});
  const [testSuites, setTestSuites] = useState<Record<string, GeneratedTestSuite>>({});
  const [validations, setValidations] = useState<ValidationResult[]>([]);
  const [qualityReport, setQualityReport] = useState<QualityEvaluationReport | null>(null);

  const handleRepoAnalyzed = (report: RepositoryAnalysisReport) => {
    setActiveRepo(report);
    setRepositories((prev) => [
      report,
      ...prev.filter((r) => r.root_path !== report.root_path),
    ]);
  };

  const handleTasksGenerated = (newTasks: CodingTask[]) => {
    setTasks((prev) => {
      const existingIds = new Set(prev.map((t) => t.task_id));
      const uniqueNew = newTasks.filter((t) => !existingIds.has(t.task_id));
      return [...uniqueNew, ...prev];
    });
    if (newTasks[0]) setSelectedTask(newTasks[0]);
  };

  return (
    <div className="min-h-screen">
      <div className="mx-auto flex max-w-[1440px] gap-6 px-4 py-6 sm:px-6 lg:px-8">
        {/* Desktop Sidebar */}
        <aside className="hidden w-64 shrink-0 lg:block">
          <div className="glass-card sticky top-6 p-4">
            <div className="mb-6 flex items-center gap-2.5 px-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-sm">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <h1 className="text-sm font-bold tracking-tight text-slate-900">
                  TASKFORGE AI
                </h1>
                <p className="text-[11px] text-slate-500">Task & Validation Lab</p>
              </div>
            </div>

            <nav className="space-y-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setActiveTab(item.id)}
                    className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-xs font-medium transition ${
                      active
                        ? "bg-indigo-600 text-white shadow-sm"
                        : "text-slate-600 hover:bg-white/80 hover:text-slate-900"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </button>
                );
              })}
            </nav>
          </div>
        </aside>

        {/* Main Content */}
        <div className="min-w-0 flex-1 space-y-6">
          {/* Top Header */}
          <header className="glass-card flex items-center justify-between px-5 py-4">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen((v) => !v)}
                className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
                aria-label="Toggle navigation"
              >
                {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
              </button>
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  {NAV_ITEMS.find((n) => n.id === activeTab)?.label}
                </h2>
                <p className="text-xs text-slate-500">
                  {activeRepo
                    ? `Active repository: ${activeRepo.repository_name}`
                    : "No repository connected"}
                </p>
              </div>
            </div>

            <div className="hidden text-xs text-slate-500 sm:block">
              {tasks.length} tasks • {validations.length} runs
            </div>
          </header>

          {mobileMenuOpen && (
            <div className="glass-card grid grid-cols-2 gap-2 p-3 lg:hidden">
              {NAV_ITEMS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setActiveTab(item.id);
                    setMobileMenuOpen(false);
                  }}
                  className={`rounded-xl px-3 py-2 text-left text-xs font-medium ${
                    activeTab === item.id
                      ? "bg-indigo-600 text-white"
                      : "bg-white/60 text-slate-700"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          )}

          <AnimatePresence mode="wait">
            <motion.main
              key={activeTab}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.16 }}
            >
              {activeTab === "overview" && (
                <OverviewSection
                  repositories={repositories}
                  tasks={tasks}
                  solutions={solutions}
                  validations={validations}
                  qualityReport={qualityReport}
                  onNavigate={setActiveTab}
                />
              )}
              {activeTab === "analyzer" && (
                <RepositoryAnalyzerSection
                  activeRepo={activeRepo}
                  onRepoAnalyzed={handleRepoAnalyzed}
                />
              )}
              {activeTab === "generator" && (
                <TaskGeneratorSection
                  activeRepo={activeRepo}
                  onTasksGenerated={handleTasksGenerated}
                  onSelectTask={(task) => {
                    setSelectedTask(task);
                    setActiveTab("explorer");
                  }}
                />
              )}
              {activeTab === "explorer" && (
                <TaskExplorerSection
                  tasks={tasks}
                  selectedTask={selectedTask}
                  onSelectTask={setSelectedTask}
                  onGenerateSolution={(task) => {
                    setSelectedTask(task);
                    setActiveTab("solutions");
                  }}
                  onGenerateTests={(task) => {
                    setSelectedTask(task);
                    setActiveTab("testing");
                  }}
                />
              )}
              {activeTab === "solutions" && (
                <ReferenceSolutionsSection
                  activeRepo={activeRepo}
                  tasks={tasks}
                  selectedTask={selectedTask}
                  solutions={solutions}
                  onSolutionGenerated={(sol) =>
                    setSolutions((prev) => ({ ...prev, [sol.task_id]: sol }))
                  }
                />
              )}
              {activeTab === "testing" && (
                <TestingCenterSection
                  activeRepo={activeRepo}
                  tasks={tasks}
                  selectedTask={selectedTask}
                  solutions={solutions}
                  testSuites={testSuites}
                  validations={validations}
                  onSuiteGenerated={(suite) =>
                    setTestSuites((prev) => ({ ...prev, [suite.task_id]: suite }))
                  }
                  onValidated={(val) => setValidations((prev) => [val, ...prev])}
                />
              )}
              {activeTab === "analytics" && (
                <QualityAnalyticsSection
                  activeRepo={activeRepo}
                  tasks={tasks}
                  solutions={solutions}
                  testSuites={testSuites}
                  validations={validations}
                  qualityReport={qualityReport}
                  onEvaluated={setQualityReport}
                />
              )}
              {activeTab === "history" && (
                <ExecutionHistorySection validations={validations} />
              )}
            </motion.main>
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
