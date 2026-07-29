"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { ComparisonResponse, getFullMediaUrl } from "@/lib/api";
import { useDeleteComparison } from "@/hooks/use-analysis";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { 
  ResponsiveContainer, 
  RadarChart, 
  PolarGrid, 
  PolarAngleAxis, 
  PolarRadiusAxis, 
  Radar, 
  Legend 
} from "recharts";
import { 
  ArrowLeft, 
  Eye, 
  EyeOff, 
  AlertCircle, 
  CheckCircle, 
  Sparkles, 
  HelpCircle, 
  TrendingUp, 
  TrendingDown, 
  Shuffle, 
  Settings, 
  Flame, 
  Target, 
  Smartphone,
  BookOpen,
  Zap,
  Bookmark
} from "lucide-react";

interface ComparisonDashboardProps {
  comparison: ComparisonResponse;
}

export default function ComparisonDashboard({ comparison }: ComparisonDashboardProps) {
  const router = useRouter();
  const deleteMutation = useDeleteComparison();
  const [isMounted, setIsMounted] = useState(false);
  const [showUserHeatmap, setShowUserHeatmap] = useState(true);
  const [showBenchHeatmap, setShowBenchHeatmap] = useState(true);
  const [expandedDimension, setExpandedDimension] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"technical" | "executive" | "evidence">("technical");

  useEffect(() => {
    setIsMounted(true);
  }, []);

  const handleDelete = async () => {
    if (confirm("Are you sure you want to delete this comparison report?")) {
      await deleteMutation.mutateAsync(comparison.id);
      router.push("/");
    }
  };

  const isVideo = (url: string | undefined): boolean => {
    if (!url) return false;
    const ext = url.split(".").pop()?.toLowerCase();
    return ["mp4", "mov", "avi", "webm"].includes(ext || "");
  };

  const userIsVideo = isVideo(comparison.user_original_url);
  const benchIsVideo = isVideo(comparison.benchmark_original_url);

  // Prepare radar chart data
  const userDims = comparison.user_signature?.dimensions || {};
  const benchDims = comparison.benchmark_signature?.dimensions || {};

  const dimensionsList = [
    { key: "curiosity", label: "Curiosity" },
    { key: "brand_salience", label: "Brand Salience" },
    { key: "value_clarity", label: "Value Clarity" },
    { key: "attention_stability", label: "Attention Stability" },
    { key: "memory_reinforcement", label: "Memory Reinforcement" },
    { key: "visual_complexity", label: "Visual Complexity" },
    { key: "cognitive_load", label: "Cognitive Load" },
    { key: "cta_strength", label: "CTA Strength" },
    { key: "emotional_resonance", label: "Emotional Resonance" }
  ];

  const radarData = dimensionsList.map(dim => ({
    subject: dim.label,
    User: userDims[dim.key] || 0.0,
    Benchmark: benchDims[dim.key] || 0.0,
    fullMark: 1.0
  }));

  // Gaps & deltas
  const deltas = comparison.dimension_deltas || {};
  const gaps = comparison.detected_gaps || [];

  const userFallbacks = comparison.user_pipeline_signals?.fallbacks || [];
  const benchFallbacks = comparison.benchmark_pipeline_signals?.fallbacks || [];

  return (
    <div className="space-y-8 animate-fade-in pb-16 max-w-6xl mx-auto text-left">
      
      {/* Header bar */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 border-b border-outline-variant/60 pb-6">
        <div className="space-y-1">
          <Button 
            variant="ghost" 
            size="sm" 
            onClick={() => router.push("/")}
            className="text-xs -ml-2 text-on-surface-variant hover:text-on-surface"
          >
            <ArrowLeft className="h-3.5 w-3.5 mr-1" />
            Back to Laboratory
          </Button>
          <div className="flex items-center gap-3">
            <h1 className="font-headline-lg text-2xl font-black text-on-surface tracking-tight">
              Pairwise Creative Difference Report
            </h1>
            <span className="text-[10px] bg-primary/10 text-primary border border-primary/20 px-2 py-0.5 rounded-full font-bold">
              ID #{comparison.id}
            </span>
          </div>
          <p className="text-xs text-on-surface-variant/80">
            Comparing candidate asset <strong className="text-on-surface">{comparison.user_original_filename}</strong> vs. control <strong className="text-on-surface">{comparison.benchmark_original_filename}</strong>
          </p>
        </div>
        <div className="flex gap-2">
          <Button 
            variant="glass" 
            size="sm" 
            onClick={handleDelete}
            disabled={deleteMutation.isPending}
            className="text-xs font-semibold text-destructive hover:bg-destructive/5 hover:text-destructive border-outline-variant"
          >
            Delete Report
          </Button>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="flex border-b border-outline-variant/60 gap-4">
        <Button 
          variant="ghost" 
          className={cn(
            "text-xs font-bold uppercase tracking-wider pb-3 pt-2 px-4 rounded-none border-b-2 transition-all",
            activeTab === "executive" ? "border-primary text-primary" : "border-transparent text-on-surface-variant hover:text-on-surface"
          )}
          onClick={() => setActiveTab("executive")}
        >
          Executive Report
        </Button>
        <Button 
          variant="ghost" 
          className={cn(
            "text-xs font-bold uppercase tracking-wider pb-3 pt-2 px-4 rounded-none border-b-2 transition-all",
            activeTab === "evidence" ? "border-primary text-primary" : "border-transparent text-on-surface-variant hover:text-on-surface"
          )}
          onClick={() => setActiveTab("evidence")}
        >
          Evidence Ledger
        </Button>
        <Button 
          variant="ghost" 
          className={cn(
            "text-xs font-bold uppercase tracking-wider pb-3 pt-2 px-4 rounded-none border-b-2 transition-all",
            activeTab === "technical" ? "border-primary text-primary" : "border-transparent text-on-surface-variant hover:text-on-surface"
          )}
          onClick={() => setActiveTab("technical")}
        >
          Technical Metrics
        </Button>
      </div>

      {/* EXECUTIVE REPORT TAB */}
      {activeTab === "executive" && (
        <div className="space-y-6 animate-fade-in">
          {/* Degraded mode warnings */}
          {(userFallbacks.length > 0 || benchFallbacks.length > 0) && (
            <div className="bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20 p-3.5 rounded-lg flex items-start gap-2.5 text-xs">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600" />
              <div className="flex-1">
                <span className="font-bold">Warning: Analysis generated in degraded mode. </span>
                {userFallbacks.includes("ResMem->Heuristic") && "Candidate creative memorability estimated via complexity heuristic. "}
                {benchFallbacks.includes("ResMem->Heuristic") && "Control creative memorability estimated via complexity heuristic. "}
                {(userFallbacks.includes("PaddleOCR->VLM") || benchFallbacks.includes("PaddleOCR->VLM")) && "Text detection falls back to VLM vision emulation. "}
                {(userFallbacks.includes("Saliency->OpenCV") || benchFallbacks.includes("Saliency->OpenCV")) && "Saliency maps fall back to static image processing. "}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            
            {/* Left 2 columns: Decision, Score, and Verdict */}
            <div className="col-span-1 md:col-span-2 space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {/* Score Card */}
                <Card className="border-outline-variant/60 shadow-sm bg-surface-container-low/20">
                  <CardContent className="p-6 flex items-center justify-between">
                    <div className="space-y-1">
                      <p className="text-[10px] font-bold text-on-surface-variant uppercase tracking-wider">Overall Effectiveness</p>
                      <p className="text-3xl font-black text-on-surface">
                        {comparison.comparative_reasoning?.overall_score !== undefined ? comparison.comparative_reasoning.overall_score : "—"}
                        {comparison.comparative_reasoning?.overall_score !== undefined && <span className="text-xs text-on-surface-variant font-normal"> / 100</span>}
                      </p>
                    </div>
                    {comparison.comparative_reasoning?.overall_score !== undefined && (
                      <div className="relative h-16 w-16 flex items-center justify-center">
                        {/* Circular progress gauge */}
                        <svg className="w-full h-full transform -rotate-90">
                          <circle cx="32" cy="32" r="28" className="stroke-outline-variant/40 fill-none" strokeWidth="6" />
                          <circle 
                            cx="32" 
                            cy="32" 
                            r="28" 
                            className="stroke-primary fill-none transition-all duration-500" 
                            strokeWidth="6" 
                            strokeDasharray={175}
                            strokeDashoffset={175 - (175 * comparison.comparative_reasoning.overall_score) / 100}
                          />
                        </svg>
                        <span className="absolute text-[10px] font-bold text-primary font-mono">
                          {comparison.comparative_reasoning.overall_score}%
                        </span>
                      </div>
                    )}
                  </CardContent>
                </Card>

                {/* Launch Recommendation Card */}
                <Card className={cn(
                  "border shadow-sm",
                  (() => {
                    const rec = comparison.comparative_reasoning?.launch_recommendation;
                    if (!rec) return "bg-surface-container border-outline-variant/60 text-on-surface-variant";
                    if (rec === "Launch Immediately") return "bg-green-500/10 border-green-500/30 text-green-700 dark:text-green-400";
                    if (rec === "Launch with Minor Improvements") return "bg-emerald-500/5 border-emerald-500/25 text-emerald-700 dark:text-emerald-400";
                    if (rec === "Revise Before Launch") return "bg-amber-500/10 border-amber-500/30 text-amber-700 dark:text-amber-400";
                    if (rec === "Major Redesign Recommended") return "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-400";
                    return "bg-surface-container border-outline-variant/60 text-on-surface-variant";
                  })()
                )}>
                  <CardContent className="p-6 flex items-center gap-4">
                    <div className={cn(
                      "p-2.5 rounded-full",
                      (() => {
                        const rec = comparison.comparative_reasoning?.launch_recommendation;
                        if (!rec) return "bg-surface-container-high text-on-surface-variant";
                        if (rec === "Launch Immediately" || rec === "Launch with Minor Improvements") return "bg-green-500/15 text-green-600";
                        if (rec === "Revise Before Launch") return "bg-amber-500/15 text-amber-600";
                        return "bg-red-500/15 text-red-600";
                      })()
                    )}>
                      <Sparkles className="h-5 w-5 shrink-0" />
                    </div>
                    <div className="space-y-0.5">
                      <p className="text-[9px] font-bold uppercase tracking-wider text-on-surface-variant">Launch?</p>
                      <p className="text-xs font-black text-on-surface">
                        {comparison.comparative_reasoning?.launch_recommendation ?? "—"}
                      </p>
                    </div>
                  </CardContent>
                </Card>
              </div>

              {/* Verdict Card */}
              <Card className="border-outline-variant/60 shadow-sm">
                <CardHeader className="px-6 py-4 border-b border-outline-variant/40 bg-surface-container-low/20">
                  <CardTitle className="text-xs font-bold text-on-surface flex items-center gap-1.5 uppercase tracking-wider">
                     <BookOpen className="h-3.5 w-3.5 text-primary" />
                     NeuroBrain Executive Verdict
                  </CardTitle>
                </CardHeader>
                <CardContent className="p-6 text-xs text-on-surface-variant leading-relaxed space-y-4 max-h-[350px] overflow-y-auto">
                  {comparison.comparative_reasoning?.executive_verdict ? (
                    comparison.comparative_reasoning.executive_verdict.split("\n\n").map((para: string, i: number) => (
                      <p key={i}>{para}</p>
                    ))
                  ) : (
                    <p className="italic">
                      "{comparison.comparative_reasoning?.overall_assessment || "No verdict compiled."}"
                    </p>
                  )}
                </CardContent>
              </Card>

              {/* Cross-Funnel Section (if applicable) */}
              {(comparison.compatibility_status === "CROSS_FUNNEL" || comparison.comparative_reasoning?.is_cross_funnel) && (
                <Card className="border-warning/30 bg-warning/5 shadow-sm">
                  <CardHeader className="px-6 py-4 border-b border-warning/20 bg-warning/10">
                    <CardTitle className="text-xs font-bold text-amber-700 dark:text-amber-500 flex items-center gap-1.5 uppercase tracking-wider">
                      <AlertCircle className="h-3.5 w-3.5 text-amber-600" />
                      Cross-Funnel Alignment Insights
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="p-6 text-xs leading-relaxed space-y-4">
                    <p className="font-semibold text-on-surface">
                      {comparison.comparative_reasoning?.cross_funnel_explanation || comparison.compatibility_reason}
                    </p>
                    <div className="space-y-2 border-t border-warning/20 pt-3">
                      <p className="font-bold text-[10px] uppercase text-amber-700 tracking-wider">Strategy Trade-offs & Funnel Mechanics:</p>
                      <ul className="list-disc pl-4 space-y-1.5 text-on-surface-variant">
                        {comparison.comparative_reasoning?.cross_funnel_insights && comparison.comparative_reasoning.cross_funnel_insights.length > 0 ? (
                          comparison.comparative_reasoning.cross_funnel_insights.map((insight: string, idx: number) => (
                            <li key={idx}>{insight}</li>
                          ))
                        ) : (
                          <li>Different stages of the funnel require different visual hierarchies. Brand awareness campaigns prioritize memory and emotional anchors, while conversion creatives prioritize CTA contrast, clarity, and button placement.</li>
                         )}
                      </ul>
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>

            {/* Right 1 column: Actions and Preserves */}
            <div className="space-y-6">
              
              {/* Top 3 changes to make (only if NOT cross-funnel) */}
              {!(comparison.compatibility_status === "CROSS_FUNNEL" || comparison.comparative_reasoning?.is_cross_funnel) && (
                <Card className="border-outline-variant/60 shadow-sm">
                  <CardHeader className="px-6 py-4 border-b border-outline-variant/40 bg-surface-container-low/20">
                    <CardTitle className="text-xs font-bold text-on-surface flex items-center gap-1.5 uppercase tracking-wider">
                      <Zap className="h-3.5 w-3.5 text-primary" />
                      Top 3 changes to make
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="p-6 space-y-4">
                    {comparison.comparative_reasoning?.top_3_actions && comparison.comparative_reasoning.top_3_actions.length > 0 ? (
                      comparison.comparative_reasoning.top_3_actions.map((act: any, i: number) => (
                        <div key={i} className="space-y-2 border-b border-outline-variant/40 pb-3 last:border-0 last:pb-0">
                          <div className="flex justify-between items-start">
                            <span className="text-[10px] font-bold text-primary font-mono">Action #{i+1}</span>
                            <span className="text-[9px] bg-secondary-container/10 text-secondary font-black border border-secondary-container/20 px-1.5 py-0.5 rounded capitalize">
                              {act.confidence || "AI Opinion"}
                            </span>
                          </div>
                          <p className="text-xs font-bold text-on-surface leading-snug">{act.action}</p>
                          <div className="flex gap-2">
                            <span className={cn(
                              "text-[8px] px-1.5 py-0.5 rounded font-semibold border uppercase",
                              {
                                "text-destructive bg-destructive/10 border-destructive/20": act.expected_impact?.toLowerCase() === "high",
                                "text-warning bg-warning/10 border-warning/20": act.expected_impact?.toLowerCase() === "medium",
                                "text-primary bg-primary/10 border-primary/20": act.expected_impact?.toLowerCase() === "low"
                              }
                            )}>
                              {act.expected_impact} Impact
                            </span>
                            <span className="text-[8px] bg-surface-container border border-outline-variant px-1.5 py-0.5 rounded text-on-surface-variant font-medium capitalize">
                              {act.difficulty}
                            </span>
                          </div>
                        </div>
                      ))
                    ) : (
                      // Fallback to legacy recommendations if present
                      comparison.comparative_reasoning?.recommendations && comparison.comparative_reasoning.recommendations.length > 0 ? (
                        comparison.comparative_reasoning.recommendations.slice(0, 3).map((rec: any, i: number) => (
                          <div key={i} className="space-y-2 border-b border-outline-variant/40 pb-3 last:border-0 last:pb-0">
                            <div className="flex justify-between items-start">
                              <span className="text-[10px] font-bold text-primary font-mono">Action #{i+1}</span>
                              <span className="text-[9px] bg-primary/10 text-primary border border-primary/20 px-1.5 py-0.5 rounded font-black capitalize">
                                {rec.priority}
                              </span>
                            </div>
                            <p className="text-xs font-bold text-on-surface leading-snug">{rec.recommendation}</p>
                          </div>
                        ))
                      ) : (
                        <p className="text-xs text-on-surface-variant/40 text-center py-4">No actions recommended. Candidate creative matches benchmark.</p>
                      )
                    )}
                  </CardContent>
                </Card>
              )}

              {/* Keep these strengths */}
              <Card className="border-outline-variant/60 shadow-sm">
                <CardHeader className="px-6 py-4 border-b border-outline-variant/40 bg-surface-container-low/20">
                  <CardTitle className="text-xs font-bold text-on-surface flex items-center gap-1.5 uppercase tracking-wider">
                    <Bookmark className="h-3.5 w-3.5 text-secondary" />
                    Keep these strengths
                  </CardTitle>
                </CardHeader>
                <CardContent className="p-6 space-y-4">
                  {comparison.comparative_reasoning?.what_to_preserve && comparison.comparative_reasoning.what_to_preserve.length > 0 ? (
                    comparison.comparative_reasoning.what_to_preserve.map((pres: any, i: number) => (
                      <div key={i} className="space-y-1 border-b border-outline-variant/40 pb-3 last:border-0 last:pb-0">
                        <p className="text-xs font-bold text-on-surface flex items-center gap-1.5">
                          <span className="h-1.5 w-1.5 rounded-full bg-secondary shrink-0" />
                          {pres.strength}
                        </p>
                        <p className="text-[10px] text-on-surface-variant leading-relaxed pl-3">{pres.rationale}</p>
                      </div>
                    ))
                  ) : (
                    // Fallback to legacy strengths
                    comparison.comparative_reasoning?.user_strengths && comparison.comparative_reasoning.user_strengths.length > 0 ? (
                      comparison.comparative_reasoning.user_strengths.slice(0, 3).map((str: string, i: number) => (
                        <div key={i} className="text-xs flex items-center gap-1.5 py-1 text-on-surface-variant font-medium">
                          <span className="h-1.5 w-1.5 rounded-full bg-secondary shrink-0" />
                          {str}
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-on-surface-variant/40 text-center py-4">No strengths flagged for preservation.</p>
                    )
                  )}
                </CardContent>
              </Card>

            </div>

          </div>
        </div>
      )}

      {/* EVIDENCE LEDGER TAB */}
      {activeTab === "evidence" && (
        <div className="space-y-8 animate-fade-in">
          
          {/* Side-by-Side Visual inspection layout */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            
            {/* User Creative Card */}
            <Card className="overflow-hidden border-outline-variant/60 shadow-sm flex flex-col">
              <CardHeader className="bg-surface-container-low/30 border-b border-outline-variant/40 px-6 py-4 flex flex-row justify-between items-center space-y-0">
                <div>
                  <span className="text-[9px] font-bold uppercase tracking-wider text-primary">Candidate (User Creative)</span>
                  <CardTitle className="text-sm font-black text-on-surface truncate max-w-[200px] mt-0.5" title={comparison.user_original_filename}>
                    {comparison.user_original_filename}
                  </CardTitle>
                </div>
                <Button 
                  size="sm" 
                  variant="glass" 
                  className="text-[10px] h-7 px-2.5 flex items-center gap-1 border-outline-variant"
                  onClick={() => setShowUserHeatmap(!showUserHeatmap)}
                >
                  {showUserHeatmap ? <EyeOff className="h-3 w-3" /> : <Eye className="h-3 w-3" />}
                  <span>Heatmap Overlay</span>
                </Button>
              </CardHeader>
              <CardContent className="p-6 flex-1 flex flex-col justify-center items-center bg-surface-container-lowest min-h-[300px] relative">
                {userIsVideo ? (
                  <div className="w-full relative flex flex-col items-center">
                    <video 
                      controls 
                      src={getFullMediaUrl(comparison.user_original_url)} 
                      className="max-h-[350px] max-w-full rounded-lg border border-outline-variant/40 bg-black"
                    />
                    {showUserHeatmap && comparison.user_heatmap_url && (
                      <div className="absolute inset-0 pointer-events-none flex justify-center items-center">
                        <img 
                          src={getFullMediaUrl(comparison.user_heatmap_url)} 
                          alt="User Saliency Heatmap" 
                          className="max-h-[350px] object-contain opacity-55 mix-blend-screen"
                        />
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="relative w-full max-h-[350px] flex justify-center items-center border border-outline-variant/40 rounded-lg overflow-hidden bg-surface-container">
                    <img 
                      src={getFullMediaUrl(comparison.user_original_url)} 
                      alt="User Creative Original" 
                      className="max-h-[350px] object-contain"
                    />
                    {showUserHeatmap && comparison.user_heatmap_url && (
                      <img 
                        src={getFullMediaUrl(comparison.user_heatmap_url)} 
                        alt="User Saliency Heatmap" 
                        className="absolute inset-0 w-full h-full object-contain opacity-60 mix-blend-screen pointer-events-none"
                      />
                    )}
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Benchmark Creative Card */}
            <Card className="overflow-hidden border-outline-variant/60 shadow-sm flex flex-col">
              <CardHeader className="bg-surface-container-low/30 border-b border-outline-variant/40 px-6 py-4 flex flex-row justify-between items-center space-y-0">
                <div>
                  <span className="text-[9px] font-bold uppercase tracking-wider text-primary">Control (Benchmark)</span>
                  <CardTitle className="text-sm font-black text-on-surface truncate max-w-[200px] mt-0.5" title={comparison.benchmark_original_filename}>
                    {comparison.benchmark_original_filename}
                  </CardTitle>
                </div>
                <Button 
                  size="sm" 
                  variant="glass" 
                  className="text-[10px] h-7 px-2.5 flex items-center gap-1 border-outline-variant"
                  onClick={() => setShowBenchHeatmap(!showBenchHeatmap)}
                >
                  {showBenchHeatmap ? <EyeOff className="h-3 w-3" /> : <Eye className="h-3 w-3" />}
                  <span>Heatmap Overlay</span>
                </Button>
              </CardHeader>
              <CardContent className="p-6 flex-1 flex flex-col justify-center items-center bg-surface-container-lowest min-h-[300px] relative">
                {benchIsVideo ? (
                  <div className="w-full relative flex flex-col items-center">
                    <video 
                      controls 
                      src={getFullMediaUrl(comparison.benchmark_original_url)} 
                      className="max-h-[350px] max-w-full rounded-lg border border-outline-variant/40 bg-black"
                    />
                    {showBenchHeatmap && comparison.benchmark_heatmap_url && (
                      <div className="absolute inset-0 pointer-events-none flex justify-center items-center">
                        <img 
                          src={getFullMediaUrl(comparison.benchmark_heatmap_url)} 
                          alt="Benchmark Saliency Heatmap" 
                          className="max-h-[350px] object-contain opacity-55 mix-blend-screen"
                        />
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="relative w-full max-h-[350px] flex justify-center items-center border border-outline-variant/40 rounded-lg overflow-hidden bg-surface-container">
                    <img 
                      src={getFullMediaUrl(comparison.benchmark_original_url)} 
                      alt="Benchmark Creative Original" 
                      className="max-h-[350px] object-contain"
                    />
                    {showBenchHeatmap && comparison.benchmark_heatmap_url && (
                      <img 
                        src={getFullMediaUrl(comparison.benchmark_heatmap_url)} 
                        alt="Benchmark Saliency Heatmap" 
                        className="absolute inset-0 w-full h-full object-contain opacity-60 mix-blend-screen pointer-events-none"
                      />
                    )}
                  </div>
                )}
              </CardContent>
            </Card>

          </div>

          {/* Deficit Gaps */}
          <Card className="border-outline-variant/60 shadow-sm flex flex-col">
            <CardHeader className="px-6 py-4 border-b border-outline-variant/40 bg-surface-container-low/20">
              <CardTitle className="text-sm font-bold text-on-surface">Significant Deficit Gaps</CardTitle>
              <CardDescription className="text-[10px]">Differences in performance exceeding 0.15 threshold</CardDescription>
            </CardHeader>
            <CardContent className="p-6 flex-1 overflow-y-auto max-h-[340px] space-y-4">
              {gaps.length > 0 ? (
                gaps.map((gap: any, idx: number) => (
                  <div key={idx} className="bg-surface-container p-3 border border-outline-variant/50 rounded-lg flex justify-between items-start">
                    <div className="space-y-1">
                      <span className="text-[8px] font-bold uppercase tracking-wider text-on-surface-variant">
                        {gap.dimension.replace("_", " ")}
                      </span>
                      <p className="text-xs font-black text-on-surface capitalize">
                        {gap.direction === "user_underperforms" ? "Performance Lag" : "Excessive Load"}
                      </p>
                      <span className={cn(
                        "inline-flex items-center text-[9px] px-1.5 py-0.5 rounded-full font-semibold border",
                        {
                          "text-destructive bg-destructive/10 border-destructive/20": gap.severity === "high",
                          "text-warning bg-warning/10 border-warning/20": gap.severity === "medium",
                          "text-on-surface-variant bg-on-surface-variant/5 border-outline-variant/60": gap.severity === "low"
                        }
                      )}>
                        {gap.severity} severity
                      </span>
                    </div>
                    <div className="text-right">
                      <span className="font-mono text-xs font-bold text-destructive">
                        {gap.delta > 0 ? `+${gap.delta}` : gap.delta}
                      </span>
                    </div>
                  </div>
                ))
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-center py-6 space-y-2">
                  <CheckCircle className="h-8 w-8 text-secondary" />
                  <p className="text-xs font-bold text-on-surface">No Significant Deficits</p>
                  <p className="text-[10px] text-on-surface-variant max-w-[200px]">
                    The candidate creative matches or beats the control on all evaluated dimensions.
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

        </div>
      )}

      {/* TECHNICAL METRICS TAB */}
      {activeTab === "technical" && (
        <div className="space-y-8 animate-fade-in">
          
          {/* Radar Chart Overlay */}
          <Card className="border-outline-variant/60 shadow-sm">
            <CardHeader className="px-6 py-4 border-b border-outline-variant/40 bg-surface-container-low/20">
              <CardTitle className="text-sm font-bold text-on-surface">9-Dimension Cognitive Overlay</CardTitle>
              <CardDescription className="text-[10px]">Comparative creative signature overlay</CardDescription>
            </CardHeader>
            <CardContent className="p-6 flex justify-center items-center">
              {isMounted ? (
                <div className="w-full h-[320px] font-mono text-[9px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <RadarChart cx="50%" cy="50%" outerRadius="75%" data={radarData}>
                      <PolarGrid stroke="#e2e8f0" />
                      <PolarAngleAxis dataKey="subject" tick={{ fill: "#64748b", fontSize: 9 }} />
                      <PolarRadiusAxis angle={30} domain={[0, 1.0]} tick={{ fill: "#64748b" }} />
                      <Radar 
                        name="Candidate" 
                        dataKey="User" 
                        stroke="#004ac6" 
                        fill="#004ac6" 
                        fillOpacity={0.25} 
                      />
                      <Radar 
                        name="Benchmark" 
                        dataKey="Benchmark" 
                        stroke="#22c55e" 
                        fill="#22c55e" 
                        fillOpacity={0.25} 
                      />
                      <Legend wrapperStyle={{ fontSize: 10, paddingTop: 10 }} />
                    </RadarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="h-[320px] flex items-center justify-center text-xs text-on-surface-variant/40">
                  Initializing chart component...
                </div>
              )}
            </CardContent>
          </Card>

          {/* Grid of Dimension Deltas */}
          <Card className="border-outline-variant/60 shadow-sm">
            <CardHeader className="px-6 py-4 border-b border-outline-variant/40 bg-surface-container-low/20">
              <CardTitle className="text-sm font-bold text-on-surface">Dimensional Delta Ledger</CardTitle>
              <CardDescription className="text-[10px]">Metric-by-metric comparison showing scores and verdict rules</CardDescription>
            </CardHeader>
            <CardContent className="p-6">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {dimensionsList.map(dim => {
                  const deltaInfo = deltas[dim.key] || {};
                  const userVal = deltaInfo.user !== undefined ? deltaInfo.user : (userDims[dim.key] || 0.0);
                  const benchVal = deltaInfo.benchmark !== undefined ? deltaInfo.benchmark : (benchDims[dim.key] || 0.0);
                  const deltaVal = deltaInfo.delta !== undefined ? deltaInfo.delta : 0.0;
                  const verdict = deltaInfo.verdict || "aligned";
                  const isExpanded = expandedDimension === dim.key;

                  // Extract evidence explanation
                  const userEv = comparison.user_signature?.evidence?.[dim.key] || "";
                  const benchEv = comparison.benchmark_signature?.evidence?.[dim.key] || "";

                  // Extract confidence ratings
                  const userConfDict = comparison.user_signature?.confidence || {};
                  const benchConfDict = comparison.benchmark_signature?.confidence || {};
                  const userDimConf = userConfDict[dim.key] !== undefined ? userConfDict[dim.key] : null;
                  const benchDimConf = benchConfDict[dim.key] !== undefined ? benchConfDict[dim.key] : null;

                  return (
                    <div 
                      key={dim.key} 
                      className={cn(
                        "border border-outline-variant/40 rounded-xl p-4 transition-all hover:bg-surface-container/20 flex flex-col justify-between space-y-3 relative overflow-hidden",
                        isExpanded && "col-span-1 md:col-span-3 bg-surface-container-low/30 border-primary/30"
                      )}
                    >
                      <div className="flex justify-between items-start">
                        <div className="space-y-1">
                          <span className="text-[8px] font-bold uppercase tracking-wider text-on-surface-variant">Dimension</span>
                          <h4 className="text-xs font-bold text-on-surface flex items-center gap-1.5">
                            {dim.label}
                            <span className={cn(
                              "text-[9px] px-1.5 py-0.5 rounded-full font-semibold border capitalize",
                              {
                                "text-destructive bg-destructive/10 border-destructive/20": verdict === "lags" || verdict === "excessive",
                                "text-secondary bg-secondary-container/20 border-secondary-container": verdict === "surpasses",
                                "text-on-surface-variant bg-on-surface-variant/5 border-outline-variant/60": verdict === "aligned",
                                "text-primary bg-primary/10 border-primary/20": verdict === "diverges"
                              }
                            )}>
                              {verdict}
                            </span>
                          </h4>
                        </div>
                        
                        {/* Score deltas */}
                        <div className="text-right font-mono">
                          <span className={cn(
                            "text-xs font-black",
                            deltaVal > 0 && verdict === "surpasses" ? "text-secondary" :
                            deltaVal < 0 && verdict === "lags" ? "text-destructive" :
                            verdict === "excessive" ? "text-destructive" : "text-on-surface-variant"
                          )}>
                            {deltaVal > 0 ? `+${deltaVal}` : deltaVal}
                          </span>
                        </div>
                      </div>

                      {/* Progress bars showing scores */}
                      <div className="space-y-1.5">
                        <div className="flex justify-between items-center text-[9px] text-on-surface-variant/80">
                          <div className="flex items-center gap-1.5">
                            <span>Candidate (User): {userVal}</span>
                            {userDimConf && (
                              <span className={cn(
                                "px-1 py-0.5 rounded-[4px] text-[7px] font-bold tracking-wider uppercase border",
                                userDimConf.toLowerCase() === "measured" ? "bg-green-500/10 text-green-700 border-green-500/20 dark:text-green-400" :
                                userDimConf.toLowerCase() === "estimated" ? "bg-blue-500/10 text-blue-700 border-blue-500/20 dark:text-blue-400" :
                                "bg-orange-500/10 text-orange-700 border-orange-500/20 dark:text-orange-400"
                              )}>
                                {userDimConf}
                              </span>
                            )}
                          </div>
                          <div className="flex items-center gap-1.5">
                            {benchDimConf && (
                              <span className={cn(
                                "px-1 py-0.5 rounded-[4px] text-[7px] font-bold tracking-wider uppercase border",
                                benchDimConf.toLowerCase() === "measured" ? "bg-green-500/10 text-green-700 border-green-500/20 dark:text-green-400" :
                                benchDimConf.toLowerCase() === "estimated" ? "bg-blue-500/10 text-blue-700 border-blue-500/20 dark:text-blue-400" :
                                "bg-orange-500/10 text-orange-700 border-orange-500/20 dark:text-orange-400"
                              )}>
                                {benchDimConf}
                              </span>
                            )}
                            <span>Benchmark: {benchVal}</span>
                          </div>
                        </div>
                        <div className="h-1.5 w-full bg-surface-container rounded-full overflow-hidden flex gap-1 p-0.5">
                          <div 
                            className="bg-primary rounded-full transition-all duration-300"
                            style={{ width: `${userVal * 100}%` }}
                          />
                          <div 
                            className="bg-secondary rounded-full transition-all duration-300"
                            style={{ width: `${benchVal * 100}%` }}
                          />
                        </div>
                      </div>

                      {/* Expand / Details */}
                      {isExpanded ? (
                        <motion.div 
                          initial={{ opacity: 0, height: 0 }}
                          animate={{ opacity: 1, height: "auto" }}
                          className="border-t border-outline-variant/60 pt-3 space-y-2.5 text-xs text-on-surface"
                        >
                          <div>
                            <p className="font-bold text-[10px] text-primary mb-1">Candidate Evidence & Confidence:</p>
                            <p className="text-on-surface-variant leading-relaxed">
                              {userEv || "No physical cues extracted."} 
                              {userDimConf && (
                                <span className={cn(
                                  "ml-2 inline-block px-1.5 py-0.5 rounded-[4px] text-[7px] font-bold tracking-wider uppercase border",
                                  userDimConf.toLowerCase() === "measured" ? "bg-green-500/10 text-green-700 border-green-500/20 dark:text-green-400" :
                                  userDimConf.toLowerCase() === "estimated" ? "bg-blue-500/10 text-blue-700 border-blue-500/20 dark:text-blue-400" :
                                  "bg-orange-500/10 text-orange-700 border-orange-500/20 dark:text-orange-400"
                                )}>
                                  {userDimConf}
                                </span>
                              )}
                            </p>
                          </div>
                          <div>
                            <p className="font-bold text-[10px] text-secondary mb-1">Control Benchmark Evidence & Confidence:</p>
                            <p className="text-on-surface-variant leading-relaxed">
                              {benchEv || "No physical cues extracted."}
                              {benchDimConf && (
                                <span className={cn(
                                  "ml-2 inline-block px-1.5 py-0.5 rounded-[4px] text-[7px] font-bold tracking-wider uppercase border",
                                  benchDimConf.toLowerCase() === "measured" ? "bg-green-500/10 text-green-700 border-green-500/20 dark:text-green-400" :
                                  benchDimConf.toLowerCase() === "estimated" ? "bg-blue-500/10 text-blue-700 border-blue-500/20 dark:text-blue-400" :
                                  "bg-orange-500/10 text-orange-700 border-orange-500/20 dark:text-orange-400"
                                )}>
                                  {benchDimConf}
                                </span>
                              )}
                            </p>
                          </div>
                          <Button 
                            size="sm" 
                            variant="ghost" 
                            className="text-[10px] h-6 px-2 text-primary mt-2" 
                            onClick={() => setExpandedDimension(null)}
                          >
                            Collapse Details
                          </Button>
                        </motion.div>
                      ) : (
                        <Button 
                          size="sm" 
                          variant="ghost" 
                          className="text-[9px] h-6 px-0 text-primary w-fit justify-start" 
                          onClick={() => setExpandedDimension(dim.key)}
                        >
                          Examine physical cues
                        </Button>
                      )}
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>
          
        </div>
      )}

    </div>
  );
}
