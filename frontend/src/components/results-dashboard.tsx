"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Analysis, getFullMediaUrl } from "@/lib/api";
import { useDeleteAnalysis } from "@/hooks/use-analysis";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface ResultsDashboardProps {
  analysis: Analysis;
  sseConnected?: boolean;
}

// Function to play sound alert using native HTML5 Web Audio API
const playChime = () => {
  try {
    const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext;
    if (!AudioContextClass) return;
    
    const ctx = new AudioContextClass();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    
    osc.type = "sine";
    osc.frequency.setValueAtTime(587.33, ctx.currentTime);
    osc.frequency.setValueAtTime(880.00, ctx.currentTime + 0.12);
    
    gain.gain.setValueAtTime(0.12, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.55);
    
    osc.connect(gain);
    gain.connect(ctx.destination);
    
    osc.start();
    osc.stop(ctx.currentTime + 0.55);
  } catch (err) {
    console.warn("Chime failed:", err);
  }
};

interface RichRecommendation {
  priority: string;
  recommendation: string | null;
  rationale: string;
  evidence: string[];
  observation?: string | null;
  reason_for_no_change?: string | null;
  expected_impact?: string;
  severity?: string;
  confidence_rating?: string;
  implementation_difficulty?: string;
}

interface ParsedReview {
  score?: string;
  problems: string[];
  findings: string[];
  fixes: string[];
  richFixes?: RichRecommendation[];
  preservedStrengths?: RichRecommendation[];
  impacts: string[];
}

// Custom parser to format raw bulleted text reviews into structured cards
function parseReview(text: any): ParsedReview | null {
  if (!text) return null;

  let data: any = null;
  if (typeof text === 'object') {
    data = text;
  } else if (typeof text === 'string') {
    const trimmed = text.trim();
    if (trimmed.startsWith("{") && trimmed.endsWith("}")) {
      try {
        data = JSON.parse(trimmed);
      } catch (e) {
        console.warn("Failed to parse review as JSON, falling back to regex: ", e);
      }
    }
  }

  if (data && typeof data === 'object') {
    const rawRecommendations: any[] = data.recommendations || [];
    const richFixes = rawRecommendations.filter(r => r && r.priority !== 'none');
    const preservedStrengths = rawRecommendations.filter(r => r && r.priority === 'none');

    const findings: string[] = [];
    const pData = data.perception;
    if (pData && typeof pData === 'object') {
      if (Array.isArray(pData.noticed_first)) {
        pData.noticed_first.forEach((item: string) => findings.push(`First Noticed: ${item}`));
      }
      if (Array.isArray(pData.remembered)) {
        pData.remembered.forEach((item: string) => findings.push(`Most Memorable: ${item}`));
      }
      if (Array.isArray(pData.missed)) {
        pData.missed.forEach((item: string) => findings.push(`Ignored: ${item}`));
      }
    } else {
      if (Array.isArray(data.first_notice)) data.first_notice.forEach((item: string) => findings.push(`First Noticed: ${item}`));
      if (Array.isArray(data.remembered)) data.remembered.forEach((item: string) => findings.push(`Most Memorable: ${item}`));
      if (Array.isArray(data.ignored)) data.ignored.forEach((item: string) => findings.push(`Ignored: ${item}`));
    }

    const problems: string[] = [];
    if (pData && Array.isArray(pData.confusion_risks)) {
      pData.confusion_risks.forEach((item: string) => problems.push(item));
    } else if (data.friction_analysis && Array.isArray(data.friction_analysis.unintentional_friction)) {
      data.friction_analysis.unintentional_friction.forEach((item: string) => problems.push(item));
    } else if (Array.isArray(data.confusion_points)) {
      data.confusion_points.forEach((item: string) => problems.push(item));
    }

    const sections: ParsedReview = {
      problems,
      findings,
      fixes: richFixes.map(rec => {
        const evidenceStr = rec.evidence && rec.evidence.length > 0 ? ` (Evidence: ${rec.evidence.join(", ")})` : "";
        const confStr = rec.confidence_rating ? ` [Conf: ${rec.confidence_rating}]` : "";
        return `${rec.recommendation}${evidenceStr}${confStr}`;
      }),
      richFixes,
      preservedStrengths,
      impacts: data.why_this_works || []
    };
    return sections;
  }

  
  if (typeof text !== 'string') {
    return null;
  }
  
  const sections: ParsedReview = {
    problems: [],
    findings: [],
    fixes: [],
    impacts: []
  };
  
  // Extract Creative Score
  const scoreMatch = text.match(/Creative Score:\s*([\d]+(?:\/[\d]+)?)/i);
  if (scoreMatch) {
    sections.score = scoreMatch[1];
  }
  
  // Helper to extract bullet points under a header
  const getBullets = (headerName: string): string[] => {
    const regex = new RegExp(`${headerName}[:\\s]*\\n+((?:\\s*[*•\\-\\d\\.\\)].*\\n*)+)`, "i");
    const match = text.match(regex);
    if (!match) return [];
    
    return match[1]
      .split("\n")
      .map(line => line.replace(/^\s*[*•\-\d\.\)]\s*/, "").trim())
      .filter(line => line.length > 0);
  };
  
  sections.problems = getBullets("Top Problems");
  sections.findings = getBullets("Attention Findings");
  sections.fixes = getBullets("Recommended Fixes");
  sections.impacts = getBullets("Expected Impact");
  
  // Verify if we actually successfully extracted structured sections
  if (sections.problems.length === 0 && sections.findings.length === 0 && sections.fixes.length === 0) {
    return null; // Fallback to raw text
  }
  
  return sections;
}

export default function ResultsDashboard({ analysis }: ResultsDashboardProps) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [opacity, setOpacity] = useState<number>(65); // Heatmap opacity
  const [showHeatmap, setShowHeatmap] = useState<boolean>(true);
  const [showOcr, setShowOcr] = useState<boolean>(true);
  const [naturalDimensions, setNaturalDimensions] = useState<{ width: number; height: number } | null>(null);
  
  const deleteMutation = useDeleteAnalysis(analysis.project_id);
  const chimeTriggeredRef = useRef(false);
  const terminalEndRef = useRef<HTMLDivElement>(null);

  // Trigger audio chime on SUCCESS status transition
  useEffect(() => {
    if (analysis.status === "SUCCESS" && !chimeTriggeredRef.current) {
      chimeTriggeredRef.current = true;
      playChime();
    }
  }, [analysis.status]);

  // Scroll to bottom of terminal whenever logs change
  const logs = analysis.progress?.logs || [];
  useEffect(() => {
    if (terminalEndRef.current) {
      terminalEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [logs]);

  const handleDelete = async () => {
    if (confirm("Are you sure you want to delete this analysis report?")) {
      await deleteMutation.mutateAsync(analysis.id);
      router.push("/");
    }
  };

  // ----------------------------------------------------
  // LOADING / PROCESSING SCREEN
  // ----------------------------------------------------
  if (analysis.status === "PENDING" || analysis.status === "PROCESSING") {
    const step = analysis.progress?.neurobrain?.step || "";
    
    // Estimate progress percent based on logs and active steps
    let progressPercent = 10;
    if (step.includes("Resize") || step.includes("dimensions")) progressPercent = 20;
    else if (step.includes("cache") || step.includes("pre-analyzed")) progressPercent = 30;
    else if (step.includes("Gemini Vision") || step.includes("Pipeline A")) progressPercent = 45;
    else if (step.includes("Saliency") || step.includes("PaddleOCR") || step.includes("extraction")) progressPercent = 60;
    else if (step.includes("Perception") || step.includes("classification")) progressPercent = 75;
    else if (step.includes("Layout") || step.includes("KPIs")) progressPercent = 85;
    else if (step.includes("Enhanced") || step.includes("Audit")) progressPercent = 95;

    return (
      <div className="space-y-6 max-w-5xl mx-auto py-8 animate-fade-in">
        {/* Loading header */}
        <div className="text-center space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 bg-primary/10 border border-primary/20 text-primary text-xs font-semibold rounded-full animate-pulse">
            <span className="material-symbols-outlined text-sm font-fill">biotech</span>
            <span>Creative Analysis Lab Processing</span>
          </div>
          <h2 className="text-2xl font-black text-on-surface tracking-tight">Running Gaze Emulation & Copy Mining</h2>
          <p className="text-xs text-on-surface-variant max-w-md mx-auto">
            Parallel processing tracks are running. Watch the developer console stream active step logs.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 mt-6">
          {/* Left Column: Asset Preview & Status */}
          <div className="lg:col-span-5 space-y-4">
            <div className="bg-surface-container-lowest border border-outline-variant/60 rounded-xl p-6 flex flex-col items-center justify-center space-y-4 shadow-sm">
              <span className="text-xs font-bold text-on-surface-variant/80 uppercase tracking-wider">Asset Preview</span>
              <div className="relative w-48 h-48 rounded-lg overflow-hidden bg-zinc-900 border border-outline-variant/30 flex items-center justify-center shadow-inner">
                <img
                  src={getFullMediaUrl(analysis.original_url)}
                  alt="Uploading Creative"
                  className="max-w-full max-h-full object-contain opacity-55"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-zinc-950/70 via-transparent to-transparent flex items-end justify-center p-3">
                  <span className="text-[10px] text-zinc-300 font-semibold truncate max-w-full font-mono">
                    {analysis.original_filename}
                  </span>
                </div>
              </div>
              
              {/* Step checklist */}
              <div className="w-full space-y-2.5 pt-2 border-t border-outline-variant/30">
                <div className="flex items-center justify-between text-xs text-on-surface-variant/60 font-semibold pb-1">
                  <span>Pipeline Phase</span>
                  <span>Status</span>
                </div>
                
                <div className="flex items-center justify-between text-xs">
                  <span className="text-on-surface-variant/80">Dimension Optimization</span>
                  <span className={cn(
                    "font-semibold flex items-center gap-1",
                    progressPercent >= 20 ? "text-secondary" : "text-on-surface-variant/40"
                  )}>
                    {progressPercent >= 20 && <span className="material-symbols-outlined text-xs">check_circle</span>}
                    {progressPercent >= 20 ? "Completed" : "Pending"}
                  </span>
                </div>
                
                <div className="flex items-center justify-between text-xs">
                  <span className="text-on-surface-variant/80">NeuroBrain Saliency</span>
                  <span className={cn(
                    "font-semibold flex items-center gap-1",
                    progressPercent >= 60 ? "text-secondary" : progressPercent >= 30 ? "text-primary animate-pulse" : "text-on-surface-variant/40"
                  )}>
                    {progressPercent >= 60 && <span className="material-symbols-outlined text-xs">check_circle</span>}
                    {progressPercent >= 60 ? "Completed" : progressPercent >= 30 ? "Running" : "Pending"}
                  </span>
                </div>

                <div className="flex items-center justify-between text-xs">
                  <span className="text-on-surface-variant/80">PaddleOCR text extraction</span>
                  <span className={cn(
                    "font-semibold flex items-center gap-1",
                    progressPercent >= 60 ? "text-secondary" : progressPercent >= 30 ? "text-primary animate-pulse" : "text-on-surface-variant/40"
                  )}>
                    {progressPercent >= 60 && <span className="material-symbols-outlined text-xs">check_circle</span>}
                    {progressPercent >= 60 ? "Completed" : progressPercent >= 30 ? "Running" : "Pending"}
                  </span>
                </div>

                <div className="flex items-center justify-between text-xs">
                  <span className="text-on-surface-variant/80">VLM Perception Engine</span>
                  <span className={cn(
                    "font-semibold flex items-center gap-1",
                    progressPercent >= 75 ? "text-secondary" : progressPercent >= 60 ? "text-primary animate-pulse" : "text-on-surface-variant/40"
                  )}>
                    {progressPercent >= 75 && <span className="material-symbols-outlined text-xs">check_circle</span>}
                    {progressPercent >= 75 ? "Completed" : progressPercent >= 60 ? "Running" : "Pending"}
                  </span>
                </div>

                <div className="flex items-center justify-between text-xs">
                  <span className="text-on-surface-variant/80">Gemini Dual Critiques</span>
                  <span className={cn(
                    "font-semibold flex items-center gap-1",
                    progressPercent >= 95 ? "text-secondary" : progressPercent >= 75 ? "text-primary animate-pulse" : "text-on-surface-variant/40"
                  )}>
                    {progressPercent >= 95 ? "Completed" : progressPercent >= 75 ? "Running" : "Pending"}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Right Column: Console Terminal Logs */}
          <div className="lg:col-span-7 space-y-4">
            <div className="space-y-2">
              <div className="flex justify-between items-center text-xs font-mono text-on-surface-variant/70">
                <span>Active Pipeline Progress</span>
                <span>{progressPercent}%</span>
              </div>
              <div className="w-full bg-surface-container-high h-2.5 rounded-full overflow-hidden border border-outline-variant/40 shadow-inner">
                <div 
                  className="bg-gradient-to-r from-primary via-indigo-500 to-secondary h-full rounded-full transition-all duration-500 ease-out shadow-[0_0_8px_rgba(0,74,198,0.3)]"
                  style={{ width: `${progressPercent}%` }}
                />
              </div>
            </div>

            {/* Developer Console */}
            <div className="bg-slate-950 border border-zinc-800 rounded-xl overflow-hidden shadow-2xl flex flex-col h-[340px]">
              {/* Console Window Header */}
              <div className="bg-slate-900 border-b border-zinc-800 px-4 py-2.5 flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  <div className="w-3 h-3 rounded-full bg-red-500/80" />
                  <div className="w-3 h-3 rounded-full bg-yellow-500/80" />
                  <div className="w-3 h-3 rounded-full bg-green-500/80" />
                  <span className="text-[11px] font-mono text-zinc-400 ml-2">neurobrain-lab-worker</span>
                </div>
                <span className="text-[10px] font-mono text-zinc-500">Session ID: #{analysis.id}</span>
              </div>
              
              {/* Terminal Logs */}
              <div className="p-4 flex-1 overflow-y-auto font-mono text-[11px] space-y-1.5 scrollbar-thin scrollbar-thumb-zinc-800 scrollbar-track-transparent">
                {logs.length === 0 ? (
                  <div className="text-zinc-500 animate-pulse">[SYSTEM] Spawning Celery pipeline worker...</div>
                ) : (
                  logs.map((log: string, idx: number) => {
                    const match = log.match(/^\[(.*?)\]\s*(.*)$/);
                    if (match) {
                      const [, time, text] = match;
                      return (
                        <div key={idx} className="flex items-start gap-2 leading-relaxed">
                          <span className="text-emerald-500/90 select-none">[{time}]</span>
                          <span className="text-zinc-400 select-none font-bold">$</span>
                          <span className={cn(
                            "text-zinc-300",
                            (text.toLowerCase().includes("complete") || text.toLowerCase().includes("success")) && "text-emerald-400 font-semibold",
                            text.toLowerCase().includes("bypass") && "text-amber-400 font-semibold",
                            text.toLowerCase().includes("failed") && "text-rose-400"
                          )}>
                            {text}
                          </span>
                        </div>
                      );
                    }
                    return (
                      <div key={idx} className="text-zinc-400 leading-relaxed">
                        {log}
                      </div>
                    );
                  })
                )}
                <div ref={terminalEndRef} />
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ----------------------------------------------------
  // ERROR / FAILURE SCREEN
  // ----------------------------------------------------
  if (analysis.status === "FAILURE") {
    return (
      <Card className="max-w-xl mx-auto border-destructive/20 bg-destructive/5 shadow-md">
        <CardHeader className="border-b border-destructive/10 pb-4">
          <CardTitle className="text-destructive flex items-center gap-2">
            <span className="material-symbols-outlined">report</span>
            <span>Creative Analysis Failed</span>
          </CardTitle>
          <CardDescription>
            An exception interrupted the pipeline processing queue.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 pt-4">
          <div className="bg-surface-container-lowest border border-outline-variant/60 rounded-lg p-4 text-xs font-mono text-on-surface-variant/90 overflow-x-auto max-h-48 whitespace-pre-wrap">
            {analysis.error_message || "No stack trace provided by task queue."}
          </div>
          <div className="flex gap-3 justify-end">
            <button 
              onClick={() => router.push("/")}
              className="bg-surface-container border border-outline-variant hover:bg-surface-container-high text-on-surface font-label-md text-xs py-1.5 px-3 rounded transition-all"
            >
              Back to Lab
            </button>
            <button 
              onClick={handleDelete}
              className="bg-destructive hover:bg-destructive/90 text-white font-label-md text-xs py-1.5 px-3 rounded transition-all"
            >
              Delete Log
            </button>
          </div>
        </CardContent>
      </Card>
    );
  }

  // ----------------------------------------------------
  // SUCCESS / REPORT SCREEN
  // ----------------------------------------------------
  const attScore = analysis.attention_score ?? (analysis.layout_metrics?.attention_score ?? 50);
  const rawCtaScore = analysis.cta_score ?? (analysis.layout_metrics?.cta_score ?? 50);
  const hierScore = analysis.hierarchy_score ?? (analysis.layout_metrics?.hierarchy_score ?? 50);
  const clutScore = analysis.clutter_score ?? (analysis.layout_metrics?.clutter_score ?? 50);

  // v3 specific metrics
  const focusScore = analysis.layout_metrics?.focus_score ?? 50;
  const cogDemand = analysis.layout_metrics?.cognitive_demand ?? 50;
  const memScore = analysis.memorability_score ? Math.round(analysis.memorability_score * 100) : 50;
  const aesScore = analysis.aesthetic_score || "Acceptable";
  const isMemHeuristic = analysis.fallbacks?.includes("ResMem->Heuristic") || false;

  // Handle CTA visibility not applicable (Task 5)
  let ctaScore: string | number = 50;
  let isCtaNotApplicable = false;
  if (rawCtaScore && typeof rawCtaScore === 'object' && ((rawCtaScore as any).metric_status === 'not_applicable' || (rawCtaScore as any).status === 'not_applicable')) {
    ctaScore = "N/A";
    isCtaNotApplicable = true;
  } else if (rawCtaScore === null || rawCtaScore === undefined) {
    ctaScore = "—";
  } else {
    ctaScore = Number(rawCtaScore);
  }

  // Parse review strings
  const parsedNeuro = parseReview(analysis.neurobrain_review);

  // Category to Color mapping for perception boxes
  const getCategoryColor = (cat: string) => {
    switch (cat?.toLowerCase()) {
      case 'headline': return 'border-primary bg-primary/10 text-primary';
      case 'cta': return 'border-secondary bg-secondary/10 text-secondary';
      case 'brand': return 'border-pink-500 bg-pink-500/10 text-pink-500';
      case 'offer': return 'border-amber-500 bg-amber-500/10 text-amber-500';
      case 'price': return 'border-emerald-500 bg-emerald-500/10 text-emerald-500';
      case 'tagline': return 'border-indigo-500 bg-indigo-500/10 text-indigo-500';
      case 'promotion': return 'border-purple-500 bg-purple-500/10 text-purple-500';
      case 'contact': return 'border-cyan-500 bg-cyan-500/10 text-cyan-500';
      default: return 'border-zinc-400 bg-zinc-400/10 text-zinc-400';
    }
  };

  return (
    <div className="space-y-8 animate-fade-in pb-16">
      {/* Top Header Controls ... same as before */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 border-b border-outline-variant/30 pb-4">
        <div>
          <span className="text-[10px] uppercase font-bold tracking-wider text-primary font-mono">Creative Analysis Lab Report #{analysis.id}</span>
          <h2 className="font-headline-lg text-2xl font-black text-on-surface tracking-tight">{analysis.original_filename}</h2>
          <p className="font-body-md text-xs text-on-surface-variant/80 mt-1 flex items-center gap-1.5 flex-wrap">
            <span className="material-symbols-outlined text-secondary text-sm">check_circle</span>
            <span>Creative audit complete (NeuroBrain v3 Pipeline)</span>
          </p>
        </div>
        
        <div className="flex items-center gap-4">
          {analysis.timing_breakdown && (
            <div className="text-[10px] font-mono text-on-surface-variant/50 hover:text-on-surface-variant/80 transition-colors flex items-center gap-1 cursor-help" title={
              Object.entries(analysis.timing_breakdown)
                .map(([k, v]) => `${k}: ${v}s`)
                .join("\n")
            }>
              <span className="material-symbols-outlined text-xs">timer</span>
              <span>Visual calculation complete in {analysis.timing_breakdown.total ?? "—"}s</span>
            </div>
          )}
          
          <button 
            onClick={handleDelete}
            className="flex items-center gap-1.5 bg-white border border-outline-variant/65 hover:bg-destructive/10 hover:border-destructive/20 hover:text-destructive text-on-surface-variant font-label-md text-xs py-1.5 px-3 rounded transition-all shadow-sm active:scale-[0.98]"
          >
            <span className="material-symbols-outlined text-base">delete</span>
            <span>Delete Analysis</span>
          </button>
        </div>
      </div>

      {/* CORE METRICS SCORE ROW */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 animate-fade-in">
        {/* Focus Score */}
        <Card className="relative overflow-hidden border-outline-variant/60 shadow-sm">
          <div className="absolute top-0 left-0 right-0 h-1 bg-primary" />
          <CardContent className="p-5 flex flex-col justify-between h-[115px]">
            <div className="flex items-center justify-between w-full">
              <span className="text-[10px] font-bold text-on-surface-variant/80 uppercase tracking-wider block">Focus Score</span>
              <span className="material-symbols-outlined text-on-surface-variant/40 text-sm">center_focus_strong</span>
            </div>
            <div className="space-y-1">
              <span className="text-3xl font-black text-on-surface tracking-tight">{focusScore}/100</span>
              <div className="w-full bg-zinc-200 dark:bg-zinc-800 h-1 rounded-full overflow-hidden">
                <div className="bg-primary h-full rounded-full" style={{ width: `${focusScore}%` }} />
              </div>
            </div>
            <span className="text-[9px] text-on-surface-variant/60 block leading-tight">Saliency concentration</span>
          </CardContent>
        </Card>

        {/* Cognitive Demand */}
        <Card className="relative overflow-hidden border-outline-variant/60 shadow-sm">
          <div className="absolute top-0 left-0 right-0 h-1 bg-rose-500" />
          <CardContent className="p-5 flex flex-col justify-between h-[115px]">
            <div className="flex items-center justify-between w-full">
              <span className="text-[10px] font-bold text-on-surface-variant/80 uppercase tracking-wider block">Cognitive Demand</span>
              <span className="material-symbols-outlined text-on-surface-variant/40 text-sm">psychology</span>
            </div>
            <div className="space-y-1">
              <span className="text-3xl font-black text-on-surface tracking-tight">{cogDemand}/100</span>
              <div className="w-full bg-zinc-200 dark:bg-zinc-800 h-1 rounded-full overflow-hidden">
                <div className="bg-rose-500 h-full rounded-full" style={{ width: `${cogDemand}%` }} />
              </div>
            </div>
            <span className="text-[9px] text-on-surface-variant/60 block leading-tight">Processing difficulty</span>
          </CardContent>
        </Card>

        {/* Memorability */}
        <Card className="relative overflow-hidden border-outline-variant/60 shadow-sm">
          <div className="absolute top-0 left-0 right-0 h-1 bg-indigo-600" />
          <CardContent className="p-5 flex flex-col justify-between h-[115px]">
            <div className="flex items-center justify-between w-full">
              <span className="text-[10px] font-bold text-on-surface-variant/80 uppercase tracking-wider block">Memorability</span>
              <span className="material-symbols-outlined text-on-surface-variant/40 text-sm">memory</span>
            </div>
            <div className="flex flex-col justify-center">
              {isMemHeuristic ? (
                <div className="group relative flex flex-col items-start cursor-help">
                  <span className="text-sm font-black text-amber-500 tracking-tight flex items-center gap-1 bg-amber-500/10 border border-amber-500/25 px-2 py-0.5 rounded">
                    Estimated ({memScore}%)
                    <span className="material-symbols-outlined text-xs text-amber-500 select-none">warning</span>
                  </span>
                  <div className="absolute bottom-full left-0 mb-1.5 hidden group-hover:block bg-zinc-950 text-white border border-zinc-800 text-[9px] py-1.5 px-2.5 rounded shadow-xl w-52 z-50">
                    Local PyTorch container offline. Score calculated via visual complexity heuristic.
                  </div>
                </div>
              ) : (
                <span className="text-3xl font-black text-on-surface tracking-tight">{memScore}%</span>
              )}
            </div>
            <span className="text-[9px] text-on-surface-variant/60 block leading-tight">Likelihood of recall</span>
          </CardContent>
        </Card>

        {/* Aesthetics */}
        <Card className="relative overflow-hidden border-outline-variant/60 shadow-sm">
          <div className="absolute top-0 left-0 right-0 h-1 bg-amber-500" />
          <CardContent className="p-5 flex flex-col justify-between h-[115px]">
            <div className="flex items-center justify-between w-full">
              <span className="text-[10px] font-bold text-on-surface-variant/80 uppercase tracking-wider block">Aesthetics</span>
              <span className="material-symbols-outlined text-on-surface-variant/40 text-sm">palette</span>
            </div>
            <div className="flex items-center">
              {(() => {
                const val = (aesScore || "").toLowerCase();
                let colorClass = "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20";
                if (val.includes("prof")) colorClass = "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20";
                else if (val.includes("good")) colorClass = "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20";
                else if (val.includes("accept")) colorClass = "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20";
                else if (val.includes("refine") || val.includes("needs")) colorClass = "bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20";
                return (
                  <span className={`px-2.5 py-1 text-xs font-bold rounded border ${colorClass}`}>
                    {aesScore}
                  </span>
                );
              })()}
            </div>
            <span className="text-[9px] text-on-surface-variant/60 block leading-tight">Visual quality ranking</span>
          </CardContent>
        </Card>
      </div>

      {/* WORKSPACE GRID */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        
        {/* Left Column: Evidence Visualizer (Image Overlays) */}
        <Card className="lg:col-span-6 flex flex-col border-outline-variant/60 shadow-sm h-fit">
          <CardHeader className="px-5 py-4 border-b border-outline-variant/40 bg-surface-container-low/20">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <CardTitle className="text-xs font-bold uppercase tracking-wider text-on-surface-variant">Evidence Visualizer</CardTitle>
                <CardDescription className="text-[10px] mt-0.5">Toggle predicted gaze heatmaps and copy segments</CardDescription>
              </div>
              
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setShowHeatmap(!showHeatmap)}
                  className={cn(
                    "px-2.5 py-1 text-[10px] font-bold rounded border transition-all active:scale-[0.98] cursor-pointer",
                    showHeatmap
                      ? "bg-primary/10 border-primary/30 text-primary"
                      : "bg-surface-container border-outline-variant text-on-surface-variant hover:bg-surface-container-high"
                  )}
                >
                  Heatmap
                </button>
                <button
                  onClick={() => setShowOcr(!showOcr)}
                  className={cn(
                    "px-2.5 py-1 text-[10px] font-bold rounded border transition-all active:scale-[0.98] cursor-pointer",
                    showOcr
                      ? "bg-secondary/10 border-secondary/30 text-secondary"
                      : "bg-surface-container border-outline-variant text-on-surface-variant hover:bg-surface-container-high"
                  )}
                >
                  VLM Segments
                </button>
              </div>
            </div>
          </CardHeader>
          
          <CardContent className="p-4 bg-zinc-950 flex flex-col justify-between items-center min-h-[440px]">
            <div className="relative flex-1 w-full flex items-center justify-center overflow-hidden">
              {/* Relativized container that shrink-wraps around the contained image */}
              <div className="relative inline-block max-w-full select-none">
                <img
                  src={getFullMediaUrl(analysis.original_url)}
                  alt="Original creative asset"
                  onLoad={(e) => {
                    setNaturalDimensions({
                      width: e.currentTarget.naturalWidth,
                      height: e.currentTarget.naturalHeight,
                    });
                  }}
                  className="max-h-[380px] max-w-full object-contain rounded shadow-sm block mx-auto"
                />
                
                {/* 1. Gaze Map Overlay */}
                {analysis.heatmap_url && showHeatmap && (
                  <img
                    src={getFullMediaUrl(analysis.heatmap_url)}
                    alt="Saliency Heatmap Overlay"
                    className="absolute inset-0 w-full h-full object-contain rounded pointer-events-none transition-opacity duration-150"
                    style={{ opacity: opacity / 100 }}
                  />
                )}

                {/* 2. Interactive VLM Coordinate Bounding Boxes */}
                {showOcr && naturalDimensions && (
                  <div className="absolute inset-0 w-full h-full pointer-events-auto">
                    {/* Render VLM Elements (Fallback to raw OCR if perception missing) */}
                    {(analysis.perception_data?.elements || analysis.ocr_content?.elements || []).map((el: any, i: number) => {
                      const box = el.bbox || el.box;
                      if (!box) return null;
                      
                      let x, y, w, h;
                      if (Array.isArray(box)) {
                        [x, y, w, h] = [box[0], box[1], box[2] - box[0], box[3] - box[1]];
                      } else {
                        ({ x, y, w, h } = box);
                      }

                      const left = (x / naturalDimensions.width) * 100;
                      const top = (y / naturalDimensions.height) * 100;
                      const width = (w / naturalDimensions.width) * 100;
                      const height = (h / naturalDimensions.height) * 100;
                      
                      const categoryStyles = getCategoryColor(el.category);
                      
                      return (
                        <div
                          key={`vlm-${i}`}
                          className={cn("absolute border group cursor-pointer transition-all shadow-sm", categoryStyles.split(' ')[0], categoryStyles.split(' ')[1])}
                          style={{
                            left: `${left}%`,
                            top: `${top}%`,
                            width: `${width}%`,
                            height: `${height}%`,
                          }}
                        >
                          {/* Rich tooltips on hover */}
                          <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 hidden group-hover:block bg-zinc-950 text-white border border-zinc-800 text-[10px] font-mono py-1 px-2.5 rounded shadow-xl whitespace-nowrap z-50">
                            <span className={cn("font-bold mr-1", categoryStyles.split(' ')[2] || "text-zinc-400")}>{(el.category || "unknown").toUpperCase()}:</span> "{el.text}"
                            <div className="text-[8px] opacity-60">Attention: {el.attention_level} | Prominence: {el.visual_prominence}</div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
            
            {/* Opacity slider */}
            {showHeatmap && (
              <div className="w-full mt-4 bg-zinc-900 border border-zinc-800 rounded-lg p-2.5 flex items-center gap-3 animate-slide-up select-none">
                <span className="material-symbols-outlined text-zinc-400 text-xs">visibility_off</span>
                <input 
                  type="range"
                  min="0"
                  max="100"
                  value={opacity}
                  onChange={(e) => setOpacity(Number(e.target.value))}
                  className="flex-1 h-1 bg-zinc-800 rounded-lg appearance-none cursor-pointer accent-primary"
                />
                <span className="material-symbols-outlined text-primary text-xs">visibility</span>
                <span className="text-[10px] font-mono text-zinc-400 w-8 text-right">{opacity}%</span>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Right Column: NeuroBrain CRO Audit */}
        <div className="lg:col-span-6 space-y-6">
          {analysis.fallbacks && analysis.fallbacks.length > 0 && (
            <div className="bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20 p-3.5 rounded-lg flex items-start gap-2.5 mb-2 animate-slide-up text-xs">
              <span className="material-symbols-outlined text-base">warning</span>
              <div className="flex-1">
                <span className="font-bold">Warning: Analysis generated in degraded mode. </span>
                {analysis.fallbacks.includes("ResMem->Heuristic") && "Memorability values are estimated via complexity heuristic."}
                {analysis.fallbacks.includes("PaddleOCR->VLM") && " Text detection falls back to VLM vision emulation."}
                {analysis.fallbacks.includes("Saliency->OpenCV") && " Saliency maps fall back to static image processing."}
              </div>
            </div>
          )}

          {/* Column B: NeuroBrain Enhanced */}
          <Card className="border-primary/20 border-2 shadow-md flex flex-col h-full bg-surface-container-low/10">
            <CardHeader className="bg-primary/5 border-b border-primary/10 p-4">
              <div className="flex justify-between items-center">
                <span className="text-[10px] font-bold text-primary uppercase tracking-wider flex items-center gap-1.5 font-mono">
                  <span className="material-symbols-outlined text-sm font-fill">biotech</span>
                  Pipeline B: NeuroBrain CRO Audit
                </span>
                <span className="text-[9px] font-bold text-primary bg-primary/10 border border-primary/20 px-1.5 py-0.5 rounded animate-pulse">
                  Gaze + OCR + Metrics + VLM
                </span>
              </div>
            </CardHeader>
            <CardContent className="p-4 flex-1 overflow-y-auto">
              {parsedNeuro ? (
                <div className="space-y-4">
                  {/* Creative Score */}
                  {parsedNeuro.score && (
                    <div className="flex items-center gap-2 border-b border-outline-variant/20 pb-2.5">
                      <span className="text-xs text-primary font-bold">Creative Score:</span>
                      <span className="text-sm font-black text-primary bg-primary/10 border border-primary/20 px-2 py-0.5 rounded font-mono">
                        {parsedNeuro.score}
                      </span>
                    </div>
                  )}
                  
                  {/* Problems */}
                  {parsedNeuro.problems && parsedNeuro.problems.length > 0 && (
                    <div className="space-y-1.5">
                      <h4 className="text-[10px] font-bold uppercase tracking-wider text-rose-600 dark:text-rose-400 flex items-center gap-1">
                        <span className="material-symbols-outlined text-xs">report_problem</span>
                        Top Problems & Proof
                      </h4>
                      <ul className="space-y-1.5 text-[11px] text-on-surface-variant">
                        {parsedNeuro.problems.map((prob, i) => (
                          <li key={i} className="flex items-start gap-1.5 bg-rose-500/5 border border-rose-500/10 p-1.5 rounded">
                            <span className="text-rose-500 font-bold select-none">•</span>
                            <span>{prob}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  
                  {/* Attention Findings */}
                  {parsedNeuro.findings && parsedNeuro.findings.length > 0 && (
                    <div className="space-y-1.5">
                      <h4 className="text-[10px] font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400 flex items-center gap-1">
                        <span className="material-symbols-outlined text-xs">visibility</span>
                        Attention Findings
                      </h4>
                      <ul className="space-y-1.5 text-[11px] text-on-surface-variant">
                        {parsedNeuro.findings.map((find, i) => (
                          <li key={i} className="flex items-start gap-1.5 bg-indigo-500/5 border border-indigo-500/10 p-1.5 rounded">
                            <span className="text-indigo-500 font-bold select-none">•</span>
                            <span>{find}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  
                  {/* Recommended Fixes & Proof */}
                  {parsedNeuro.richFixes && parsedNeuro.richFixes.length > 0 && (
                    <div className="space-y-2">
                      <h4 className="text-[10px] font-bold uppercase tracking-wider text-rose-600 dark:text-rose-400 flex items-center gap-1.5">
                        <span className="material-symbols-outlined text-xs">build</span>
                        Recommended Fixes & Proof
                      </h4>
                      <div className="space-y-3">
                        {parsedNeuro.richFixes.map((rec, i) => (
                          <div key={i} className="border border-outline-variant/50 hover:border-outline-variant rounded-xl p-4 space-y-3 bg-surface-container-low transition-all shadow-sm">
                            <div className="flex items-start justify-between gap-3">
                              <span className="text-[12px] font-bold text-on-surface leading-tight">
                                {rec.recommendation}
                              </span>
                              {(() => {
                                const p = (rec.priority || "").toLowerCase();
                                let badgeColor = "bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20";
                                if (p === "medium") badgeColor = "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20";
                                if (p === "low") badgeColor = "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20";
                                return (
                                  <span className={`px-2 py-0.5 text-[9px] uppercase font-black tracking-wider rounded border whitespace-nowrap ${badgeColor}`}>
                                    {rec.priority}
                                  </span>
                                );
                              })()}
                            </div>

                            <p className="text-[11px] text-on-surface-variant leading-relaxed">
                              <span className="font-bold text-on-surface">Why it matters: </span>
                              {rec.rationale}
                            </p>

                            {/* Evidence list */}
                            {rec.evidence && rec.evidence.length > 0 && (
                              <div className="bg-zinc-100 dark:bg-zinc-900/60 p-2 rounded-lg space-y-1">
                                <span className="text-[9px] font-bold text-zinc-500 block uppercase tracking-wider">Evidence Base:</span>
                                {rec.evidence.map((ev, evIdx) => (
                                  <div key={evIdx} className="flex items-center gap-1.5 text-[10px] font-mono text-on-surface-variant">
                                    <span className="text-zinc-400 select-none">→</span>
                                    <span>{ev}</span>
                                  </div>
                                ))}
                              </div>
                            )}

                            {/* Details/Metadata Row */}
                            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 pt-1 border-t border-outline-variant/30 text-[10px] text-on-surface-variant/70">
                              {rec.expected_impact && (
                                <div className="flex items-center gap-1">
                                  <span className="material-symbols-outlined text-xs text-emerald-500">trending_up</span>
                                  <span>Impact: <strong className="text-on-surface">{rec.expected_impact}</strong></span>
                                </div>
                              )}
                              {rec.implementation_difficulty && (
                                <div className="flex items-center gap-1">
                                  <span className="material-symbols-outlined text-xs text-indigo-500">construction</span>
                                  <span>Difficulty: <strong className="text-on-surface">{rec.implementation_difficulty}</strong></span>
                                </div>
                              )}
                              {rec.severity && (
                                <div className="flex items-center gap-1">
                                  <span className="material-symbols-outlined text-xs text-rose-500">report_problem</span>
                                  <span>Severity: <strong className="text-on-surface">{rec.severity}</strong></span>
                                </div>
                              )}
                              {rec.confidence_rating && (
                                <div className="flex items-center gap-1">
                                  <span className="material-symbols-outlined text-xs text-blue-500">check_circle</span>
                                  <span>Confidence: <strong className="text-on-surface">{rec.confidence_rating}</strong></span>
                                </div>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  
                  {/* Preserved Strategic Elements */}
                  {parsedNeuro.preservedStrengths && parsedNeuro.preservedStrengths.length > 0 && (
                    <div className="space-y-2 border-t border-outline-variant/20 pt-4">
                      <h4 className="text-[10px] font-bold uppercase tracking-wider text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5 font-mono">
                        <span className="material-symbols-outlined text-xs">verified</span>
                        Preserved Strategic Elements (Keep)
                      </h4>
                      <div className="space-y-3">
                        {parsedNeuro.preservedStrengths.map((strItem, i) => (
                          <div key={i} className="border border-emerald-500/20 rounded-xl p-4 space-y-2 bg-emerald-500/5 transition-all shadow-sm">
                            <div className="flex items-start gap-2">
                              <span className="material-symbols-outlined text-emerald-500 text-sm mt-0.5">check_circle</span>
                              <div className="space-y-1">
                                <span className="text-[11px] font-bold text-on-surface block leading-tight">
                                  {strItem.observation || "Strategic Observation"}
                                </span>
                                {strItem.reason_for_no_change && (
                                  <p className="text-[10px] text-on-surface-variant leading-relaxed">
                                    <span className="font-bold text-emerald-700 dark:text-emerald-400">Why retain: </span>
                                    {strItem.reason_for_no_change}
                                  </p>
                                )}
                                {strItem.rationale && (
                                  <p className="text-[10px] text-on-surface-variant/80 italic leading-relaxed font-sans">
                                    {strItem.rationale}
                                  </p>
                                )}
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  
                  {/* Expected Impact */}
                  {parsedNeuro.impacts && parsedNeuro.impacts.length > 0 && (
                    <div className="space-y-1.5 border-t border-outline-variant/20 pt-2.5">
                      <h4 className="text-[10px] font-bold uppercase tracking-wider text-emerald-600 flex items-center gap-1">
                        <span className="material-symbols-outlined text-xs">trending_up</span>
                        Expected Impact Deltas
                      </h4>
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {parsedNeuro.impacts.map((imp, i) => (
                          <span key={i} className="bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-[9px] font-bold px-2 py-0.5 rounded-full font-mono">
                            {imp}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="text-xs text-on-surface-variant leading-relaxed font-sans whitespace-pre-wrap max-h-[350px] overflow-y-auto border-l-2 border-primary/20 pl-3 font-mono">
                  {typeof analysis.neurobrain_review === 'object'
                    ? JSON.stringify(analysis.neurobrain_review, null, 2)
                    : (analysis.neurobrain_review || "No enhanced review available.")}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

      </div>
    </div>
  );
}

