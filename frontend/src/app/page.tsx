"use client";

import Link from "next/link";
import { useAllAnalyses, useDeleteAnalysis, useAllComparisons, useDeleteComparison } from "@/hooks/use-analysis";
import UploadZone from "@/components/upload-zone";
import CompareUploadZone from "@/components/compare-upload-zone";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";

export default function Home() {
  const { data: analyses, isLoading: isSingleLoading, refetch: refetchSingle, isRefetching: isSingleRefetching } = useAllAnalyses(15);
  const { data: comparisons, isLoading: isCompareLoading, refetch: refetchCompare, isRefetching: isCompareRefetching } = useAllComparisons(15);

  const deleteSingleMutation = useDeleteAnalysis();
  const deleteCompareMutation = useDeleteComparison();

  const handleDeleteSingle = async (e: React.MouseEvent, id: number) => {
    e.preventDefault();
    e.stopPropagation();
    if (confirm("Are you sure you want to delete this single creative report?")) {
      await deleteSingleMutation.mutateAsync(id);
      refetchSingle();
    }
  };

  const handleDeleteCompare = async (e: React.MouseEvent, id: number) => {
    e.preventDefault();
    e.stopPropagation();
    if (confirm("Are you sure you want to delete this pairwise comparison report?")) {
      await deleteCompareMutation.mutateAsync(id);
      refetchCompare();
    }
  };

  return (
    <div className="space-y-8 animate-fade-in pb-16 max-w-5xl mx-auto">
      {/* Page Header */}
      <div className="text-center py-6 space-y-2">
        <h1 className="font-headline-lg text-4xl font-black text-on-surface tracking-tight">
          NeuroBrain AI
        </h1>
        <p className="font-body-md text-base text-on-surface-variant max-w-xl mx-auto">
          Compare marketing creative reviews powered by cognitive attention engines.
        </p>
      </div>

      {/* Laboratory Work Modes Tab Selector */}
      <Tabs defaultValue="compare" className="w-full">
        <div className="flex justify-center mb-6">
          <TabsList className="w-full max-w-md">
            <TabsTrigger value="compare">Pairwise Creative Comparison</TabsTrigger>
            <TabsTrigger value="single">Single Asset Audit</TabsTrigger>
          </TabsList>
        </div>

        {/* Tab 1: Pairwise comparison */}
        <TabsContent value="compare" className="space-y-8">
          <div className="bg-surface-container-lowest border border-outline-variant/60 rounded-xl p-8 shadow-sm">
            <h3 className="font-headline-sm text-lg font-bold text-on-surface mb-2 flex items-center gap-2 justify-center">
              <span className="material-symbols-outlined text-primary">compare_arrows</span>
              Pairwise Creative Difference Engine
            </h3>
            <p className="text-xs text-on-surface-variant text-center mb-6 max-w-xl mx-auto">
              Compare a candidate creative directly against a benchmark control asset (Images and Videos). Evaluates objectives, maps visual deltas, and produces comparative strategic recommendations.
            </p>
            <CompareUploadZone />
          </div>

          {/* Comparison History List */}
          <div className="bg-surface-container-lowest border border-outline-variant/60 rounded-xl shadow-sm overflow-hidden">
            <div className="p-4 border-b border-outline-variant flex justify-between items-center bg-surface-container-low/30 px-6">
              <h3 className="font-headline-sm text-sm font-bold text-on-surface flex items-center gap-2">
                <span className="material-symbols-outlined text-primary">history</span>
                Pairwise Lab Reports
              </h3>
              <button 
                onClick={() => refetchCompare()} 
                disabled={isCompareLoading || isCompareRefetching}
                className="flex items-center gap-1.5 text-xs text-primary hover:underline disabled:opacity-50"
              >
                <span className={cn("material-symbols-outlined text-sm", isCompareRefetching && "animate-spin")}>sync</span>
                <span>Refresh</span>
              </button>
            </div>

            {isCompareLoading ? (
              <div className="p-6 space-y-3">
                <div className="h-10 bg-surface-container rounded animate-pulse" />
                <div className="h-10 bg-surface-container rounded animate-pulse" />
              </div>
            ) : comparisons && comparisons.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-surface-container-low/20 border-b border-outline-variant/60 font-label-md text-xs text-on-surface-variant/80">
                      <th className="p-4 pl-6 font-medium">Candidate Asset</th>
                      <th className="p-4 font-medium">Control Benchmark</th>
                      <th className="p-4 font-medium text-center">Objective</th>
                      <th className="p-4 font-medium text-center">Alignment</th>
                      <th className="p-4 font-medium text-right">Status</th>
                      <th className="p-4 pr-6 font-medium text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="font-body-sm text-xs text-on-surface divide-y divide-outline-variant/20">
                    {comparisons.map((comp) => {
                      const dateStr = new Date(comp.created_at).toLocaleDateString("en-US", {
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit"
                      });

                      return (
                        <tr key={comp.id} className="hover:bg-surface-container-low/20 transition-colors group">
                          <td className="p-4 pl-6 font-semibold">
                            <Link href={`/compare/${comp.id}`} className="hover:text-primary transition-colors block max-w-[150px] truncate" title={comp.user_original_filename}>
                              {comp.user_original_filename}
                            </Link>
                            <span className="text-[10px] text-on-surface-variant/60 block font-normal">{dateStr}</span>
                          </td>
                          <td className="p-4 max-w-[150px] truncate" title={comp.benchmark_original_filename}>
                            {comp.benchmark_original_filename}
                          </td>
                          <td className="p-4 text-center font-bold capitalize">
                            {comp.campaign_objective || "—"}
                          </td>
                          <td className="p-4 text-center">
                            {comp.status === "SUCCESS" ? (
                              <span className={cn(
                                "inline-flex items-center text-[10px] px-2 py-0.5 rounded-full border font-semibold",
                                {
                                  "text-secondary bg-secondary-container/20 border-secondary-container": comp.compatibility_status === "COMPATIBLE",
                                  "text-destructive bg-destructive/10 border-destructive/20": comp.compatibility_status === "INCOMPATIBLE"
                                }
                              )}>
                                {comp.compatibility_status}
                              </span>
                            ) : (
                              <span>—</span>
                            )}
                          </td>
                          <td className="p-4 text-right">
                            <span className={cn(
                              "inline-flex items-center gap-1 font-semibold text-[10px] px-2 py-0.5 rounded-full border",
                              {
                                "text-secondary bg-secondary-container/20 border-secondary-container": comp.status === "SUCCESS",
                                "text-primary bg-primary-container/20 border-primary-container animate-pulse": comp.status === "PENDING" || comp.status === "PROCESSING",
                                "text-destructive bg-destructive/10 border-destructive/20": comp.status === "FAILURE",
                              }
                            )}>
                              {comp.status}
                            </span>
                          </td>
                          <td className="p-4 pr-6 text-right">
                            <div className="flex justify-end gap-2 opacity-60 group-hover:opacity-100 transition-opacity">
                              <Link href={`/compare/${comp.id}`}>
                                <button className="p-1 text-on-surface-variant hover:text-primary transition-colors hover:bg-surface-container rounded">
                                  <span className="material-symbols-outlined text-sm">open_in_new</span>
                                </button>
                              </Link>
                              <button 
                                onClick={(e) => handleDeleteCompare(e, comp.id)} 
                                className="p-1 text-on-surface-variant hover:text-destructive transition-colors hover:bg-surface-container rounded"
                              >
                                <span className="material-symbols-outlined text-sm">delete</span>
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="text-center py-12 space-y-2">
                <span className="material-symbols-outlined text-3xl text-on-surface-variant/30">compare_arrows</span>
                <p className="text-xs font-semibold text-on-surface">No Pairwise Comparisons Found</p>
                <p className="text-[11px] text-on-surface-variant max-w-xs mx-auto">
                  Upload both user and benchmark creatives above to run the Difference Engine.
                </p>
              </div>
            )}
          </div>
        </TabsContent>

        {/* Tab 2: Single Asset Audit */}
        <TabsContent value="single" className="space-y-8">
          <div className="bg-surface-container-lowest border border-outline-variant/60 rounded-xl p-8 shadow-sm">
            <h3 className="font-headline-sm text-lg font-bold text-on-surface mb-2 flex items-center gap-2 justify-center">
              <span className="material-symbols-outlined text-primary">cloud_upload</span>
              Single Asset Gaze Priority Engine
            </h3>
            <p className="text-xs text-on-surface-variant text-center mb-6 max-w-xl mx-auto">
              Run standalone attention prediction, text categorization, and layout checks on single banners or screenshot creatives.
            </p>
            <UploadZone />
          </div>

          {/* Recent Analyses List */}
          <div className="bg-surface-container-lowest border border-outline-variant/60 rounded-xl shadow-sm overflow-hidden">
            <div className="p-4 border-b border-outline-variant flex justify-between items-center bg-surface-container-low/30 px-6">
              <h3 className="font-headline-sm text-sm font-bold text-on-surface flex items-center gap-2">
                <span className="material-symbols-outlined text-primary">history</span>
                Recent Laboratory Reports
              </h3>
              <button 
                onClick={() => refetchSingle()} 
                disabled={isSingleLoading || isSingleRefetching}
                className="flex items-center gap-1.5 text-xs text-primary hover:underline disabled:opacity-50"
              >
                <span className={cn("material-symbols-outlined text-sm", isSingleRefetching && "animate-spin")}>sync</span>
                <span>Refresh</span>
              </button>
            </div>

            {isSingleLoading ? (
              <div className="p-6 space-y-3">
                <div className="h-10 bg-surface-container rounded animate-pulse" />
                <div className="h-10 bg-surface-container rounded animate-pulse" />
              </div>
            ) : analyses && analyses.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-surface-container-low/20 border-b border-outline-variant/60 font-label-md text-xs text-on-surface-variant/80">
                      <th className="p-4 pl-6 font-medium">Asset Name</th>
                      <th className="p-4 font-medium text-center">Attention Score</th>
                      <th className="p-4 font-medium text-center">CTA Score</th>
                      <th className="p-4 font-medium text-right">Status</th>
                      <th className="p-4 pr-6 font-medium text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="font-body-sm text-xs text-on-surface divide-y divide-outline-variant/20">
                    {analyses.map((analysis) => {
                      const dateStr = new Date(analysis.created_at).toLocaleDateString("en-US", {
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit"
                      });

                      return (
                        <tr key={analysis.id} className="hover:bg-surface-container-low/20 transition-colors group">
                          <td className="p-4 pl-6">
                            <Link href={`/analysis/${analysis.id}`} className="block group">
                              <div className="flex items-center gap-2">
                                <span className="material-symbols-outlined text-on-surface-variant/60 group-hover:text-primary transition-colors text-sm">image</span>
                                <div className="truncate max-w-[250px]">
                                  <span className="font-semibold text-on-surface hover:text-primary transition-colors block truncate" title={analysis.original_filename}>
                                    {analysis.original_filename}
                                  </span>
                                  <span className="text-[10px] text-on-surface-variant/60 block font-normal">{dateStr}</span>
                                </div>
                              </div>
                            </Link>
                          </td>
                          <td className="p-4 text-center font-bold">
                            {analysis.status === "SUCCESS" ? (
                              <span>{analysis.attention_score ?? (analysis.layout_metrics?.attention_score ?? "—")}/100</span>
                            ) : (
                              <span className="text-on-surface-variant/40">—</span>
                            )}
                          </td>
                          <td className="p-4 text-center font-bold">
                            {analysis.status === "SUCCESS" ? (
                              <span>
                                {(() => {
                                  const score = analysis.cta_score ?? (analysis.layout_metrics?.cta_score ?? "—");
                                  if (score && typeof score === 'object' && (score as any).metric_status === 'not_applicable') {
                                    return "N/A";
                                  }
                                  if (score === "—") return "—";
                                  return `${score}/100`;
                                })()}
                              </span>
                            ) : (
                              <span className="text-on-surface-variant/40">—</span>
                            )}
                          </td>
                          <td className="p-4 text-right">
                            <span className={cn(
                              "inline-flex items-center gap-1 font-semibold text-[10px] px-2 py-0.5 rounded-full border",
                              {
                                "text-secondary bg-secondary-container/20 border-secondary-container": analysis.status === "SUCCESS",
                                "text-primary bg-primary-container/20 border-primary-container animate-pulse": analysis.status === "PENDING" || analysis.status === "PROCESSING",
                                "text-destructive bg-destructive/10 border-destructive/20": analysis.status === "FAILURE",
                              }
                            )}>
                              {analysis.status}
                            </span>
                          </td>
                          <td className="p-4 pr-6 text-right">
                            <div className="flex justify-end gap-2 opacity-60 group-hover:opacity-100 transition-opacity">
                              <Link href={`/analysis/${analysis.id}`}>
                                <button className="p-1 text-on-surface-variant hover:text-primary transition-colors hover:bg-surface-container rounded">
                                  <span className="material-symbols-outlined text-sm">open_in_new</span>
                                </button>
                              </Link>
                              <button 
                                onClick={(e) => handleDeleteSingle(e, analysis.id)} 
                                className="p-1 text-on-surface-variant hover:text-destructive transition-colors hover:bg-surface-container rounded"
                              >
                                <span className="material-symbols-outlined text-sm">delete</span>
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="text-center py-12 space-y-2">
                <span className="material-symbols-outlined text-3xl text-on-surface-variant/30">biotech</span>
                <p className="text-xs font-semibold text-on-surface">No Creative Analyses Found</p>
                <p className="text-[11px] text-on-surface-variant max-w-xs mx-auto">
                  Upload your first marketing creative above to begin the evidence-backed audit.
                </p>
              </div>
            )}
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
