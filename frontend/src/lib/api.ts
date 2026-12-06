import type {
  CodingTask,
  DifficultyLevel,
  GeneratedTestSuite,
  QualityEvaluationReport,
  ReferenceSolution,
  RepositoryAnalysisReport,
  TaskCategory,
  TaskGenerationResult,
  ValidationResult,
} from "@/types/taskforge";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export async function analyzeRepositoryPath(
  repoPath: string
): Promise<RepositoryAnalysisReport> {
  return apiPost<RepositoryAnalysisReport>("/api/repositories/analyze", {
    repo_path: repoPath,
  });
}

export async function analyzeGitHubRepo(
  githubUrl: string
): Promise<RepositoryAnalysisReport> {
  return apiPost<RepositoryAnalysisReport>("/api/repositories/github", {
    github_url: githubUrl,
  });
}

export async function uploadRepositoryZip(
  file: File
): Promise<RepositoryAnalysisReport> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE}/api/repositories/upload`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Upload failed (${res.status})`);
  }
  return res.json() as Promise<RepositoryAnalysisReport>;
}

export async function generateTasks(params: {
  repo_path: string;
  count: number;
  difficulties?: DifficultyLevel[];
  categories?: TaskCategory[];
}): Promise<TaskGenerationResult> {
  return apiPost<TaskGenerationResult>("/api/tasks/generate", params);
}

export async function generateReferenceSolution(
  repoPath: string,
  task: CodingTask
): Promise<ReferenceSolution> {
  return apiPost<ReferenceSolution>("/api/tasks/reference-solution", {
    repo_path: repoPath,
    task,
  });
}

export async function generateTests(
  repoPath: string,
  task: CodingTask,
  referenceSolution?: ReferenceSolution
): Promise<GeneratedTestSuite> {
  return apiPost<GeneratedTestSuite>("/api/tasks/generate-tests", {
    repo_path: repoPath,
    task,
    reference_solution: referenceSolution ?? null,
  });
}

export async function validateTask(
  repoPath: string,
  task: CodingTask,
  referenceSolution: ReferenceSolution,
  testSuite: GeneratedTestSuite
): Promise<ValidationResult> {
  return apiPost<ValidationResult>("/api/tasks/validate", {
    repo_path: repoPath,
    task,
    reference_solution: referenceSolution,
    test_suite: testSuite,
  });
}

export async function evaluateQuality(params: {
  repository_name: string;
  tasks: CodingTask[];
  analysis?: RepositoryAnalysisReport | null;
  solutions?: ReferenceSolution[];
  test_suites?: GeneratedTestSuite[];
  validations?: ValidationResult[];
}): Promise<QualityEvaluationReport> {
  return apiPost<QualityEvaluationReport>("/api/analytics/evaluate", params);
}
