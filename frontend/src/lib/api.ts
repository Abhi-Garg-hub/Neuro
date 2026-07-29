const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface Project {
  id: number;
  name: string;
  description?: string;
  created_at: string;
  updated_at: string;
}


export interface Analysis {
  id: number;
  project_id?: number;
  status: "PENDING" | "PROCESSING" | "SUCCESS" | "FAILURE";
  original_filename: string;
  original_url: string;
  heatmap_url?: string;
  density_map_url?: string;
  memorability_score?: number;
  aesthetic_score?: string;
  perception_data?: any;
  ocr_content?: {
    full_text: string;
    elements?: Array<{
      text: string;
      confidence: number;
      bbox: [number, number, number, number];
    }>;
  };
  layout_metrics?: {
    attention_score: number;
    cta_score: number | null;
    cta_detected?: boolean;
    hierarchy_score: number;
    clutter_score: number;
    contrast_score: number;
    focus_score?: number;
    cognitive_demand?: number;
    message_completeness?: number;
    metric_consistency?: {
      metric_conflict_detected?: boolean;
      explanation?: string;
    };
    attention_breakdown?: Array<{ category: string; attention_pct: number; text: string; rank?: number }>;
    wcag_contrast_details?: Array<{ text: string; contrast_ratio: number; wcag_aa: boolean; wcag_aaa: boolean }>;
  };
  campaign_objective?: string;
  target_platform?: string;
  benchmark_comparison?: Array<{ metric: string; current: number; benchmark: number; delta: number }>;
  platform_compliance?: Array<{ rule: string; detail: string; status: 'pass' | 'fail' | 'warn' }>;
  attention_score?: number;
  cta_score?: number;
  cta_detected?: boolean;
  hierarchy_score?: number;
  clutter_score?: number;
  ocr_text?: string;
  neurobrain_review?: string;
  progress?: Record<string, any>;
  image_hash?: string;
  image_phash?: string;
  timing_breakdown?: Record<string, any>;
  fallbacks?: string[];
  neurobrain_version?: string;
  cache_source_id?: number;
  variants?: Array<{
    type: string;
    name: string;
    image_path: string;
    image_url: string;
    heatmap_path: string;
    heatmap_url: string;
    density_map_path: string;
    density_map_url: string;
    layout_metrics: {
      attention_score: number;
      cta_score: number | null;
      hierarchy_score: number;
      clutter_score: number;
      contrast_score: number;
    };
    deltas: {
      attention_score_delta: string;
      cta_score_delta: string;
      hierarchy_score_delta: string;
      clutter_score_delta: string;
      contrast_score_delta: string;
    };
  }>;
  error_message?: string;
  created_at: string;
  updated_at: string;
}

export async function fetchProjects(): Promise<Project[]> {
  const res = await fetch(`${API_BASE}/api/projects`);
  if (!res.ok) throw new Error("Failed to fetch projects");
  return res.json();
}

export async function createProject(name: string, description?: string): Promise<Project> {
  const res = await fetch(`${API_BASE}/api/projects/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, description }),
  });
  if (!res.ok) throw new Error("Failed to create project");
  return res.json();
}

export async function deleteProject(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/api/projects/${id}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete project");
}

export async function uploadFile(file: File): Promise<{ filename: string; file_path: string; file_url: string }> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE}/api/analysis/upload`, {
    method: "POST",
    body: formData,
  });
  
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Upload failed" }));
    throw new Error(err.detail || "Failed to upload file");
  }
  
  return res.json();
}

export async function triggerAnalysis(
  originalFilename: string,
  originalPath: string,
  originalUrl: string,
  projectId?: number,
  campaignObjective?: string,
  targetPlatform?: string
): Promise<Analysis> {
  const formData = new FormData();
  formData.append("original_filename", originalFilename);
  formData.append("original_path", originalPath);
  formData.append("original_url", originalUrl);
  if (projectId) {
    formData.append("project_id", projectId.toString());
  }
  if (campaignObjective) {
    formData.append("campaign_objective", campaignObjective);
  }
  if (targetPlatform) {
    formData.append("target_platform", targetPlatform);
  }

  const res = await fetch(`${API_BASE}/api/analysis/`, {
    method: "POST",
    body: formData,
  });
  
  if (!res.ok) throw new Error("Failed to schedule analysis pipeline");
  return res.json();
}

export async function fetchAnalysis(id: number): Promise<Analysis> {
  const res = await fetch(`${API_BASE}/api/analysis/${id}`);
  if (!res.ok) throw new Error("Failed to fetch analysis details");
  return res.json();
}

export async function fetchProjectAnalyses(projectId: number): Promise<Analysis[]> {
  const res = await fetch(`${API_BASE}/api/analysis/project/${projectId}`);
  if (!res.ok) throw new Error("Failed to fetch project analyses");
  return res.json();
}

export async function deleteAnalysis(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/api/analysis/${id}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete analysis");
}

export async function fetchAllAnalyses(limit: number = 10): Promise<Analysis[]> {
  const res = await fetch(`${API_BASE}/api/analysis/?limit=${limit}`);
  if (!res.ok) throw new Error("Failed to fetch recent analyses");
  return res.json();
}

export function getFullMediaUrl(path: string | undefined): string {
  if (!path) return "";
  if (path.startsWith("http")) return path;
  return `${API_BASE}${path}`;
}

export interface ComparisonResponse {
  id: number;
  project_id?: number;
  status: "PENDING" | "PROCESSING" | "SUCCESS" | "FAILURE";
  user_original_filename: string;
  user_original_url: string;
  benchmark_original_filename: string;
  benchmark_original_url: string;
  user_heatmap_url?: string;
  user_density_map_url?: string;
  benchmark_heatmap_url?: string;
  benchmark_density_map_url?: string;
  user_signature?: any;
  benchmark_signature?: any;
  compatibility_status?: "COMPATIBLE" | "INCOMPATIBLE";
  compatibility_reason?: string;
  dimension_deltas?: Record<string, any>;
  detected_gaps?: Array<any>;
  comparative_reasoning?: any;
  user_pipeline_signals?: any;
  benchmark_pipeline_signals?: any;
  campaign_objective?: string;
  target_platform?: string;
  progress?: Record<string, any>;
  timing_breakdown?: Record<string, any>;
  error_message?: string;
  neurobrain_version?: string;
  created_at: string;
  updated_at: string;
}

export async function triggerComparison(payload: {
  user_original_filename: string;
  user_original_path: string;
  user_original_url: string;
  benchmark_original_filename: string;
  benchmark_original_path: string;
  benchmark_original_url: string;
  project_id?: number;
  campaign_objective?: string;
  target_platform?: string;
}): Promise<ComparisonResponse> {
  const res = await fetch(`${API_BASE}/api/analysis/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_original_filename: payload.user_original_filename,
      user_original_path: payload.user_original_path,
      user_original_url: payload.user_original_url,
      benchmark_original_filename: payload.benchmark_original_filename,
      benchmark_original_path: payload.benchmark_original_path,
      benchmark_original_url: payload.benchmark_original_url,
      project_id: payload.project_id,
      campaign_objective: payload.campaign_objective,
      target_platform: payload.target_platform,
    }),
  });
  if (!res.ok) throw new Error("Failed to trigger pairwise comparison");
  return res.json();
}

export async function fetchComparison(id: number): Promise<ComparisonResponse> {
  const res = await fetch(`${API_BASE}/api/analysis/compare/${id}`);
  if (!res.ok) throw new Error("Failed to fetch comparison details");
  return res.json();
}

export async function deleteComparison(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/api/analysis/compare/${id}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete comparison report");
}

export async function fetchAllComparisons(limit: number = 10): Promise<ComparisonResponse[]> {
  const res = await fetch(`${API_BASE}/api/analysis/compare?limit=${limit}`);
  if (!res.ok) throw new Error("Failed to fetch recent comparisons");
  return res.json();
}


