"use client";

import { use } from "react";
import { useRouter } from "next/navigation";
import { ArrowLeft, AlertTriangle } from "lucide-react";
import { useAnalysis } from "@/hooks/use-analysis";
import ResultsDashboard from "@/components/results-dashboard";
import { Button } from "@/components/ui/button";

export default function AnalysisPage({ params }: { params: Promise<{ id: string }> }) {
  const router = useRouter();
  
  // Resolve params promise (Next.js 15 standard)
  const resolvedParams = use(params);
  const analysisId = Number(resolvedParams.id);

  // Poll analysis data using React Query
  const { data: analysis, isLoading, error, sseConnected } = useAnalysis(analysisId);

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[70vh] space-y-6 animate-pulse">
        <div className="relative">
          <div className="w-16 h-16 rounded-full border-4 border-primary/20 border-t-primary animate-spin" />
          <div className="absolute inset-0 flex items-center justify-center">
            <span className="material-symbols-outlined text-primary text-2xl font-fill">analytics</span>
          </div>
        </div>
        <div className="text-center space-y-2">
          <h2 className="text-lg font-black tracking-tight text-on-surface">Fetching Lab Records</h2>
          <p className="text-xs text-on-surface-variant/60 font-medium max-w-[200px] mx-auto">
            Retrieving the creative intelligence report #{analysisId} from the laboratory database...
          </p>
        </div>
      </div>
    );
  }

  if (error || !analysis) {
    return (
      <div className="max-w-md mx-auto text-center py-16 space-y-6">
        <div className="w-12 h-12 rounded-full bg-red-500/10 border border-red-500/20 flex items-center justify-center mx-auto text-red-500">
          <AlertTriangle className="h-6 w-6" />
        </div>
        <div className="space-y-2">
          <h2 className="text-lg font-bold text-on-surface">Record Fetch Failed</h2>
          <p className="text-xs text-on-surface-variant/70">
            The creative intelligence report #{analysisId} does not exist or API servers are offline.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => router.push("/")}>
          Back to Dashboard
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Navigation Return */}
      <div>
        <Button 
          variant="ghost" 
          size="sm" 
          onClick={() => router.push(analysis.project_id ? `/projects#project-${analysis.project_id}` : "/")} 
          className="px-2"
        >
          <ArrowLeft className="h-4 w-4 mr-2" /> Back
        </Button>
      </div>

      {/* Main Results View */}
      <ResultsDashboard analysis={analysis} sseConnected={sseConnected} />
    </div>
  );
}
