export type DifficultyLevel = "easy" | "medium" | "hard";

export type TaskCategory =
  | "feature_development"
  | "bug_fixing"
  | "api_development"
  | "database_modifications"
  | "frontend_development"
  | "backend_development"
  | "refactoring"
  | "performance_optimization"
  | "security_improvements";

export type ValidationStatus =
  | "Passed"
  | "Failed"
  | "Partially Passed"
  | "Execution Error";

export interface FileTreeNode {
  name: string;
  path: string;
  node_type: "directory" | "file";
  language?: string | null;
  size_bytes?: number | null;
  children: FileTreeNode[];
}

export interface LanguageStat {
  language: string;
  file_count: number;
  line_count: number;
  total_bytes: number;
  percentage: number;
}

export interface ApiEndpoint {
  method: string;
  path: string;
  handler: string;
  file_path: string;
  line_number: number;
  framework: string;
}

export interface DatabaseModel {
  name: string;
  kind: string;
  file_path: string;
  line_number: number;
  table_name?: string | null;
  fields: { name: string; field_type: string; nullable: boolean }[];
}

export interface RepositoryAnalysisReport {
  repository_name: string;
  root_path: string;
  analyzed_at: string;
  scan: {
    total_files: number;
    total_directories: number;
    total_lines: number;
    languages: LanguageStat[];
    file_tree: FileTreeNode;
  };
  dependencies: {
    total_dependencies: number;
    frameworks: { name: string; category: string; ecosystem: string; evidence: string }[];
  };
  architecture: {
    entry_points: { path: string; kind: string; framework?: string | null; reason: string }[];
    api_endpoints: ApiEndpoint[];
    database_models: DatabaseModel[];
    tests: {
      total_test_files: number;
      total_test_cases: number;
      frameworks: string[];
      untested_source_modules: string[];
    };
  };
  report: {
    summary: string;
    architecture_style: string;
    primary_languages: string[];
    detected_frameworks: string[];
    api_surface_count: number;
    data_model_count: number;
    test_coverage_status: string;
    markdown_report: string;
  };
}

export interface InputOutputSpec {
  input_description: string;
  output_description: string;
  example_input: string;
  example_output: string;
}

export interface CodingTask {
  task_id: string;
  title: string;
  problem_statement: string;
  background_context: string;
  functional_requirements: string[];
  technical_requirements: string[];
  acceptance_criteria: string[];
  input_output_specs: InputOutputSpec[];
  edge_cases: string[];
  constraints: string[];
  expected_modified_files: string[];
  category: TaskCategory;
  difficulty: DifficultyLevel;
  estimated_completion_minutes: number;
  testing_requirements: string[];
  generation_mode: string;
  model_name: string;
  created_at: string;
}

export interface TaskGenerationResult {
  repository_name: string;
  root_path: string;
  total_generated: number;
  total_rejected: number;
  tasks: CodingTask[];
  rejected_tasks: { task_title: string; reasons: string[] }[];
}

export interface FileChange {
  file_path: string;
  action: "modify" | "create";
  original_content?: string | null;
  updated_content: string;
  diff_summary: string;
}

export interface ReferenceSolution {
  solution_id: string;
  task_id: string;
  implementation_files: FileChange[];
  modified_files: string[];
  explanation: string;
  dependency_changes: string[];
  verification: {
    compiles: boolean;
    imports_valid: boolean;
    scope_valid: boolean;
    preserves_existing_symbols: boolean;
    requirement_checks: string[];
    errors: string[];
  };
  accepted: boolean;
  created_at: string;
}

export interface GeneratedTestSuite {
  suite_id: string;
  task_id: string;
  test_files: {
    file_path: string;
    framework: string;
    test_type: string;
    content: string;
    test_count: number;
  }[];
  test_cases: {
    test_id: string;
    name: string;
    test_type: string;
    target_file: string;
    description: string;
    covered_requirements: string[];
    scenario_category: string;
  }[];
  coverage_report: {
    total_requirements: number;
    covered_requirements: number;
    requirement_coverage_pct: number;
    scenario_counts: Record<string, number>;
    test_type_counts: Record<string, number>;
    traceability_matrix: {
      requirement: string;
      requirement_type: string;
      linked_test_ids: string[];
      linked_test_names: string[];
      is_covered: boolean;
    }[];
  };
}

export interface ValidationResult {
  execution_id: string;
  task_id: string;
  solution_id?: string | null;
  suite_id?: string | null;
  status: ValidationStatus;
  static_analysis_passed: boolean;
  build_passed: boolean;
  tests_passed: boolean;
  test_summary: {
    framework: string;
    total_tests: number;
    passed: number;
    failed: number;
    errors: number;
    skipped: number;
    pass_rate_pct: number;
  };
  step_logs: {
    step_name: string;
    command: string;
    exit_code: number;
    duration_ms: number;
    stdout: string;
    stderr: string;
    timed_out: boolean;
  }[];
  workspace_destroyed: boolean;
  isolation_mode: string;
  executed_at: string;
  duration_ms: number;
}

export interface QualityEvaluationReport {
  repository_name: string;
  total_tasks: number;
  average_quality_score: number;
  diversity: {
    diversity_score: number;
    avg_semantic_similarity: number;
    max_semantic_similarity: number;
    duplicate_count: number;
    duplicate_pairs: {
      task_a_id: string;
      task_b_id: string;
      similarity_score: number;
      is_duplicate: boolean;
    }[];
    unique_affected_files_count: number;
    file_variation_ratio: number;
    category_entropy_score: number;
    difficulty_spread_score: number;
    behavior_variation_score: number;
  };
  task_qualities: {
    task_id: string;
    requirement_completeness: number;
    acceptance_criteria_clarity: number;
    test_coverage_score: number;
    reference_solution_validity: number;
    repository_relevance: number;
    reproducibility_score: number;
    overall_quality_score: number;
    has_execution_evidence: boolean;
  }[];
  reliability: {
    reliability_score: number;
    has_execution_evidence: boolean;
    reference_pass_rate_pct: number;
    test_execution_consistency_pct: number;
    repeated_execution_match_pct: number;
    build_success_rate_pct: number;
    regression_pass_rate_pct: number;
    total_executions: number;
  };
}
