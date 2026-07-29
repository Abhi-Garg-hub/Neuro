import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import * as api from "@/lib/api";

// --- Projects Queries & Mutations ---
export function useProjects() {
  return useQuery({
    queryKey: ["projects"],
    queryFn: api.fetchProjects,
  });
}

export function useCreateProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ name, description }: { name: string; description?: string }) =>
      api.createProject(name, description),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
    },
  });
}

export function useDeleteProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.deleteProject,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
    },
  });
}

import { useEffect, useState } from "react";

export function useAnalysis(id: number) {
  const queryClient = useQueryClient();
  const [sseConnected, setSseConnected] = useState(true);

  const query = useQuery({
    queryKey: ["analysis", id],
    queryFn: () => api.fetchAnalysis(id),
    refetchOnWindowFocus: false,
    refetchInterval: (queryData) => {
      if (!queryData || !id) return false;
      const st = (queryData as any)?.status;
      if (!sseConnected) return 3000;
      if (st === "SUCCESS" || st === "FAILURE") return false;
      return false;
    },
  });

  const status = query.data?.status;

  useEffect(() => {
    if (!id || status === "SUCCESS" || status === "FAILURE") return;

    const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    let eventSource: EventSource | null = null;

    function connectSSE() {
      setSseConnected(false);
      eventSource = new EventSource(`${API_BASE}/api/analysis/${id}/stream`);

      eventSource.onmessage = (event) => {
        try {
          const progressData = JSON.parse(event.data);
          if (progressData.error) {
            console.error("SSE Progress Error:", progressData.error);
            eventSource?.close();
            return;
          }

          setSseConnected(true);

          queryClient.setQueryData(["analysis", id], (oldData: any) => {
            if (!oldData) return oldData;
            return {
              ...oldData,
              status: progressData.status,
              progress: progressData.progress,
              error_message: progressData.error_message,
            };
          });

          if (progressData.status === "SUCCESS" || progressData.status === "FAILURE") {
            queryClient.invalidateQueries({ queryKey: ["analysis", id] });
            eventSource?.close();
          }
        } catch (err) {
          console.error("Failed to parse SSE event:", err);
        }
      };

      eventSource.onerror = () => {
        setSseConnected(false);
      };
    }

    connectSSE();

    return () => {
      eventSource?.close();
    };
  }, [id, status, queryClient]);

  return { ...query, sseConnected };
}

export function useProjectAnalyses(projectId: number) {
  return useQuery({
    queryKey: ["project-analyses", projectId],
    queryFn: () => api.fetchProjectAnalyses(projectId),
  });
}

export function useUploadCreative() {
  return useMutation({
    mutationFn: (file: File) => api.uploadFile(file),
  });
}

export function useTriggerAnalysis() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      filename,
      filePath,
      fileUrl,
      projectId,
      campaignObjective,
      targetPlatform,
    }: {
      filename: string;
      filePath: string;
      fileUrl: string;
      projectId?: number;
      campaignObjective?: string;
      targetPlatform?: string;
    }) => api.triggerAnalysis(filename, filePath, fileUrl, projectId, campaignObjective, targetPlatform),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["analysis", data.id] });
      queryClient.invalidateQueries({ queryKey: ["all-analyses"] });
      if (data.project_id) {
        queryClient.invalidateQueries({ queryKey: ["project-analyses", data.project_id] });
      }
    },
  });
}

export function useDeleteAnalysis(projectId?: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.deleteAnalysis,
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: ["analysis", id] });
      queryClient.invalidateQueries({ queryKey: ["all-analyses"] });
      if (projectId) {
        queryClient.invalidateQueries({ queryKey: ["project-analyses", projectId] });
      }
    },
  });
}

export function useAllAnalyses(limit: number = 10) {
  return useQuery({
    queryKey: ["all-analyses", limit],
    queryFn: () => api.fetchAllAnalyses(limit),
    staleTime: 5000,
    refetchOnWindowFocus: false,
  });
}

export function useComparison(id: number) {
  const queryClient = useQueryClient();
  const [sseConnected, setSseConnected] = useState(true);

  const query = useQuery({
    queryKey: ["comparison", id],
    queryFn: () => api.fetchComparison(id),
    refetchOnWindowFocus: false,
    refetchInterval: (queryData) => {
      if (!queryData || !id) return false;
      const st = (queryData as any)?.status;
      if (!sseConnected) return 3000;
      if (st === "SUCCESS" || st === "FAILURE") return false;
      return false;
    },
  });

  const status = query.data?.status;

  useEffect(() => {
    if (!id || status === "SUCCESS" || status === "FAILURE") return;

    const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    let eventSource: EventSource | null = null;

    function connectSSE() {
      setSseConnected(false);
      eventSource = new EventSource(`${API_BASE}/api/analysis/compare/${id}/stream`);

      eventSource.onmessage = (event) => {
        try {
          const progressData = JSON.parse(event.data);
          if (progressData.error) {
            console.error("Comparison SSE Progress Error:", progressData.error);
            eventSource?.close();
            return;
          }

          setSseConnected(true);

          queryClient.setQueryData(["comparison", id], (oldData: any) => {
            if (!oldData) return oldData;
            return {
              ...oldData,
              status: progressData.status,
              progress: progressData.progress,
              error_message: progressData.error_message,
            };
          });

          if (progressData.status === "SUCCESS" || progressData.status === "FAILURE") {
            queryClient.invalidateQueries({ queryKey: ["comparison", id] });
            queryClient.invalidateQueries({ queryKey: ["all-comparisons"] });
            eventSource?.close();
          }
        } catch (err) {
          console.error("Failed to parse Comparison SSE event:", err);
        }
      };

      eventSource.onerror = () => {
        setSseConnected(false);
      };
    }

    connectSSE();

    return () => {
      eventSource?.close();
    };
  }, [id, status, queryClient]);

  return { ...query, sseConnected };
}

export function useTriggerComparison() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.triggerComparison,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["comparison", data.id] });
      queryClient.invalidateQueries({ queryKey: ["all-comparisons"] });
    },
  });
}

export function useDeleteComparison() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.deleteComparison,
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: ["comparison", id] });
      queryClient.invalidateQueries({ queryKey: ["all-comparisons"] });
    },
  });
}

export function useAllComparisons(limit: number = 10) {
  return useQuery({
    queryKey: ["all-comparisons", limit],
    queryFn: () => api.fetchAllComparisons(limit),
  });
}


