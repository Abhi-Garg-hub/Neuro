"use client";

import { useParams, useRouter } from "next/navigation";
import { useComparison } from "@/hooks/use-analysis";
import { Loader2, AlertCircle, ArrowLeft, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import ComparisonDashboard from "@/components/comparison-dashboard";

export default function CompareDetailsPage() {
  const params = useParams();
  const router = useRouter();
  const id = parseInt(params.id as string);

  const { data: comparison, isLoading, error, refetch } = useComparison(id);

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[50vh] space-y-4">
        <Loader2 className="h-8 w-8 text-primary animate-spin" />
        <p className="text-xs text-on-surface-variant">Loading comparison report...</p>
      </div>
    );
  }

  if (error || !comparison) {
    return (
      <div className="max-w-md mx-auto mt-12 p-6 bg-surface-container border border-outline-variant/60 rounded-2xl text-center space-y-4 shadow-sm">
        <AlertCircle className="h-10 w-10 text-destructive mx-auto" />
        <div>
          <h3 className="font-bold text-sm text-on-surface">Failed to load comparison</h3>
          <p className="text-xs text-on-surface-variant mt-1">
            {error instanceof Error ? error.message : "The requested laboratory comparison record could not be found."}
          </p>
        </div>
        <div className="flex justify-center gap-3">
          <Button size="sm" variant="glass" onClick={() => router.push("/")}>
            Back to Dashboard
          </Button>
          <Button size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      </div>
    );
  }

  // Handle Pending / Processing states
  if (comparison.status === "PENDING" || comparison.status === "PROCESSING") {
    const logs = comparison.progress?.logs || ["Comparison scheduled in work queue..."];
    const currentStep = comparison.progress?.neurobrain?.step || "Queued...";

    return (
      <div className="max-w-xl mx-auto mt-12 p-8 bg-surface-container-lowest border border-outline-variant/60 rounded-2xl space-y-6 shadow-sm text-left">
        <div className="flex items-center gap-3">
          <Loader2 className="h-6 w-6 text-primary animate-spin" />
          <div>
            <h3 className="font-bold text-sm text-on-surface">Running Difference Engine Audit</h3>
            <p className="text-[10px] text-on-surface-variant mt-0.5">Report ID: #{id} • Status: {comparison.status}</p>
          </div>
        </div>

        {/* Progress step */}
        <div className="bg-surface-container-low border border-outline-variant/40 rounded-lg p-3 text-xs text-on-surface flex justify-between items-center">
          <span className="font-medium">Current Phase:</span>
          <span className="font-bold text-primary">{currentStep}</span>
        </div>

        {/* Console Log Panel */}
        <div className="space-y-1.5">
          <h4 className="text-[10px] font-bold text-on-surface-variant uppercase tracking-wider">Analysis Logs</h4>
          <div className="bg-neutral-900 text-neutral-300 rounded-lg p-4 font-mono text-[10px] leading-relaxed max-h-60 overflow-y-auto space-y-1 shadow-inner border border-neutral-800">
            {logs.map((log: string, idx: number) => (
              <div key={idx} className={log.includes("[ERROR]") ? "text-destructive" : log.includes("successfully") ? "text-secondary" : ""}>
                {log}
              </div>
            ))}
          </div>
        </div>

        <div className="flex justify-between items-center pt-2">
          <Button size="sm" variant="ghost" className="text-xs" onClick={() => router.push("/")}>
            <ArrowLeft className="h-3.5 w-3.5 mr-1" />
            <span>Cancel & Return</span>
          </Button>
          <span className="text-[9px] text-on-surface-variant/40">SSE Live Stream Active</span>
        </div>
      </div>
    );
  }

  // Handle Failure state
  if (comparison.status === "FAILURE") {
    return (
      <div className="max-w-2xl mx-auto mt-12 p-8 bg-surface-container border border-outline-variant/60 rounded-2xl text-center space-y-4 shadow-sm">
        <AlertCircle className="h-10 w-10 text-destructive mx-auto" />
        <div>
          <h3 className="font-bold text-sm text-on-surface">Pairwise Difference Engine Failed</h3>
          <p className="text-xs text-destructive mt-1 font-semibold">
            {comparison.error_message || "An unexpected error occurred during processing."}
          </p>
        </div>
        <div className="bg-neutral-900 text-neutral-300 rounded-lg p-4 font-mono text-[10px] leading-relaxed max-h-40 overflow-y-auto text-left shadow-inner border border-neutral-800">
          {comparison.progress?.logs?.map((log: string, idx: number) => (
            <div key={idx} className={log.includes("[ERROR]") ? "text-destructive" : ""}>
              {log}
            </div>
          ))}
        </div>
        <div className="flex justify-center gap-3 pt-2">
          <Button size="sm" variant="glass" onClick={() => router.push("/")}>
            Back to Dashboard
          </Button>
          <Button size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3 w-3 mr-1" />
            Retry Comparison
          </Button>
        </div>
      </div>
    );
  }

  // Success state: render the dashboard
  return <ComparisonDashboard comparison={comparison} />;
}
