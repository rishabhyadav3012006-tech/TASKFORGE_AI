"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  ChevronDown,
  ChevronRight,
  FileCode2,
  Folder,
  FolderGit2,
  Loader2,
  Upload,
} from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import {
  analyzeGitHubRepo,
  analyzeRepositoryPath,
  uploadRepositoryZip,
} from "@/lib/api";
import type { FileTreeNode, RepositoryAnalysisReport } from "@/types/taskforge";

const repoSchema = z.object({
  inputMode: z.enum(["local", "github"]),
  location: z.string().min(2, "Enter a valid local path or GitHub URL"),
});

type RepoFormValues = z.infer<typeof repoSchema>;

interface RepositoryAnalyzerSectionProps {
  activeRepo: RepositoryAnalysisReport | null;
  onRepoAnalyzed: (report: RepositoryAnalysisReport) => void;
}

function TreeNode({ node, depth = 0 }: { node: FileTreeNode; depth?: number }) {
  const [open, setOpen] = useState(depth < 2);
  if (node.node_type === "file") {
    return (
      <div
        className="flex items-center justify-between py-1 text-xs text-slate-700"
        style={{ paddingLeft: `${depth * 14 + 8}px` }}
      >
        <span className="flex items-center gap-1.5 font-mono">
          <FileCode2 className="h-3.5 w-3.5 text-indigo-500" />
          {node.name}
        </span>
        <span className="text-[11px] text-slate-400">{node.language}</span>
      </div>
    );
  }
  return (
    <div>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="flex w-full items-center gap-1.5 rounded-lg py-1 text-left text-xs font-medium text-slate-800 hover:bg-slate-100/70"
        style={{ paddingLeft: `${depth * 14}px` }}
      >
        {open ? (
          <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
        )}
        <Folder className="h-3.5 w-3.5 text-amber-500" />
        <span>{node.name}</span>
      </button>
      {open &&
        node.children.map((child) => (
          <TreeNode key={child.path} node={child} depth={depth + 1} />
        ))}
    </div>
  );
}

export function RepositoryAnalyzerSection({
  activeRepo,
  onRepoAnalyzed,
}: RepositoryAnalyzerSectionProps) {
  const [scanning, setScanning] = useState(false);
  const [progressMsg, setProgressMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<RepoFormValues>({
    resolver: zodResolver(repoSchema),
    defaultValues: { inputMode: "local", location: "" },
  });

  const inputMode = watch("inputMode");

  const onSubmit = async (values: RepoFormValues) => {
    setScanning(true);
    setError(null);
    setProgressMsg(
      values.inputMode === "github"
        ? "Cloning GitHub repository and mapping architecture..."
        : "Scanning repository files, dependencies, and AST..."
    );
    try {
      const report =
        values.inputMode === "github"
          ? await analyzeGitHubRepo(values.location.trim())
          : await analyzeRepositoryPath(values.location.trim());
      onRepoAnalyzed(report);
      setProgressMsg("Repository inspection complete.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed");
      setProgressMsg(null);
    } finally {
      setScanning(false);
    }
  };

  const handleZipUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setScanning(true);
    setError(null);
    setProgressMsg(`Extracting and analyzing ${file.name}...`);
    try {
      const report = await uploadRepositoryZip(file);
      onRepoAnalyzed(report);
      setProgressMsg("ZIP repository inspection complete.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "ZIP upload failed");
      setProgressMsg(null);
    } finally {
      setScanning(false);
      e.target.value = "";
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleSubmit(onSubmit)}
          className="glass-card space-y-4 p-6 lg:col-span-2"
        >
          <div className="flex items-center gap-2">
            <FolderGit2 className="h-5 w-5 text-indigo-600" />
            <h3 className="text-base font-semibold text-slate-900">
              Connect Repository
            </h3>
          </div>

          <div className="flex gap-3">
            <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700">
              <input type="radio" value="local" {...register("inputMode")} />
              Local Path
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700">
              <input type="radio" value="github" {...register("inputMode")} />
              GitHub URL
            </label>
          </div>

          <div className="flex flex-col gap-3 sm:flex-row">
            <input
              type="text"
              placeholder={
                inputMode === "github"
                  ? "https://github.com/owner/repo"
                  : "C:\\path\\to\\repository"
              }
              className="glass-input flex-1"
              {...register("location")}
            />
            <button type="submit" disabled={scanning} className="btn-primary">
              {scanning && <Loader2 className="h-4 w-4 animate-spin" />}
              Analyze Repository
            </button>
          </div>
          {errors.location && (
            <p className="text-xs text-rose-600">{errors.location.message}</p>
          )}
          {progressMsg && (
            <p className="text-xs font-medium text-indigo-700">{progressMsg}</p>
          )}
          {error && <p className="text-xs font-medium text-rose-600">{error}</p>}
        </form>

        <div className="glass-card flex flex-col justify-between p-6">
          <div>
            <div className="flex items-center gap-2">
              <Upload className="h-5 w-5 text-violet-600" />
              <h3 className="text-base font-semibold text-slate-900">
                Upload Project ZIP
              </h3>
            </div>
            <p className="mt-1.5 text-xs text-slate-500">
              Upload a compressed repository archive (.zip) for read-only
              inspection.
            </p>
          </div>

          <label className="btn-secondary mt-4 cursor-pointer text-center">
            <Upload className="h-4 w-4" />
            Select ZIP Archive
            <input
              type="file"
              accept=".zip"
              onChange={handleZipUpload}
              disabled={scanning}
              className="hidden"
            />
          </label>
        </div>
      </div>

      {activeRepo && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="glass-card max-h-[460px] overflow-auto p-5">
            <h4 className="mb-3 text-sm font-semibold text-slate-800">
              File Tree ({activeRepo.scan.total_files} files)
            </h4>
            <TreeNode node={activeRepo.scan.file_tree} />
          </div>

          <div className="glass-card space-y-4 p-6 lg:col-span-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h4 className="text-base font-semibold text-slate-900">
                  {activeRepo.repository_name} — Architecture Report
                </h4>
                <p className="text-xs text-slate-500">
                  {activeRepo.report.architecture_style}
                </p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {activeRepo.report.detected_frameworks.map((fw) => (
                  <span
                    key={fw}
                    className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700"
                  >
                    {fw}
                  </span>
                ))}
              </div>
            </div>

            <p className="text-sm leading-relaxed text-slate-700">
              {activeRepo.report.summary}
            </p>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl bg-white/75 p-3">
                <p className="text-[11px] text-slate-500">Total Lines</p>
                <p className="text-lg font-semibold text-slate-900">
                  {activeRepo.scan.total_lines}
                </p>
              </div>
              <div className="rounded-xl bg-white/75 p-3">
                <p className="text-[11px] text-slate-500">API Endpoints</p>
                <p className="text-lg font-semibold text-slate-900">
                  {activeRepo.report.api_surface_count}
                </p>
              </div>
              <div className="rounded-xl bg-white/75 p-3">
                <p className="text-[11px] text-slate-500">Data Models</p>
                <p className="text-lg font-semibold text-slate-900">
                  {activeRepo.report.data_model_count}
                </p>
              </div>
              <div className="rounded-xl bg-white/75 p-3">
                <p className="text-[11px] text-slate-500">Existing Tests</p>
                <p className="text-lg font-semibold text-slate-900">
                  {activeRepo.architecture.tests.total_test_cases}
                </p>
              </div>
            </div>

            <div>
              <h5 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Markdown Report Preview
              </h5>
              <pre className="max-h-56 overflow-auto rounded-xl border border-slate-200/70 bg-slate-900/95 p-4 font-mono text-xs text-slate-100">
                {activeRepo.report.markdown_report}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
