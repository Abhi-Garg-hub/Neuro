"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { UploadCloud, FileImage, FolderOpen, ArrowRight, Loader2, AlertCircle, Play, Video, Target, Smartphone } from "lucide-react";
import { useProjects, useUploadCreative, useTriggerComparison } from "@/hooks/use-analysis";
import { Button } from "@/components/ui/button";

export default function CompareUploadZone() {
  const router = useRouter();
  
  const userFileInputRef = useRef<HTMLInputElement>(null);
  const benchFileInputRef = useRef<HTMLInputElement>(null);

  const [userFile, setUserFile] = useState<File | null>(null);
  const [userPreviewUrl, setUserPreviewUrl] = useState<string | null>(null);
  const [isUserVideo, setIsUserVideo] = useState<boolean>(false);

  const [benchFile, setBenchFile] = useState<File | null>(null);
  const [benchPreviewUrl, setBenchPreviewUrl] = useState<string | null>(null);
  const [isBenchVideo, setIsBenchVideo] = useState<boolean>(false);

  const [selectedProjectId, setSelectedProjectId] = useState<number | undefined>(undefined);
  const [campaignObjective, setCampaignObjective] = useState<string>("");
  const [targetPlatform, setTargetPlatform] = useState<string>("");

  const [isUserDragActive, setIsUserDragActive] = useState<boolean>(false);
  const [isBenchDragActive, setIsBenchDragActive] = useState<boolean>(false);

  const [pipelineStep, setPipelineStep] = useState<"idle" | "uploading_user" | "uploading_bench" | "initializing" | "success" | "error">("idle");
  const [errorMsg, setErrorMsg] = useState<string>("");

  useEffect(() => {
    if (!userFile) {
      setUserPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(userFile);
    setUserPreviewUrl(url);
    setIsUserVideo(userFile.type.startsWith("video/"));
    return () => URL.revokeObjectURL(url);
  }, [userFile]);

  useEffect(() => {
    if (!benchFile) {
      setBenchPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(benchFile);
    setBenchPreviewUrl(url);
    setIsBenchVideo(benchFile.type.startsWith("video/"));
    return () => URL.revokeObjectURL(url);
  }, [benchFile]);

  const { data: projects } = useProjects();
  const uploadMutation = useUploadCreative();
  const triggerCompareMutation = useTriggerComparison();

  const validateFile = (selectedFile: File): boolean => {
    const ext = selectedFile.name.split(".").pop()?.toLowerCase();
    if (!ext || !["jpg", "jpeg", "png", "webp", "mp4", "mov", "avi", "webm"].includes(ext)) {
      setErrorMsg("Unsupported format. Supported: JPG, PNG, WEBP, MP4, MOV, AVI, WEBM.");
      setPipelineStep("error");
      return false;
    }
    setErrorMsg("");
    return true;
  };

  const handleUserDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsUserDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      if (validateFile(e.dataTransfer.files[0])) {
        setUserFile(e.dataTransfer.files[0]);
      }
    }
  };

  const handleBenchDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsBenchDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      if (validateFile(e.dataTransfer.files[0])) {
        setBenchFile(e.dataTransfer.files[0]);
      }
    }
  };

  const handleUserFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      if (validateFile(e.target.files[0])) {
        setUserFile(e.target.files[0]);
      }
    }
  };

  const handleBenchFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      if (validateFile(e.target.files[0])) {
        setBenchFile(e.target.files[0]);
      }
    }
  };

  const handleCompareSubmit = async () => {
    if (!userFile || !benchFile) return;

    try {
      setPipelineStep("uploading_user");
      // Upload User File
      const userUploadRes = await uploadMutation.mutateAsync(userFile);

      setPipelineStep("uploading_bench");
      // Upload Benchmark File
      const benchUploadRes = await uploadMutation.mutateAsync(benchFile);

      setPipelineStep("initializing");
      // Trigger Pairwise Comparison
      const compareRes = await triggerCompareMutation.mutateAsync({
        user_original_filename: userFile.name,
        user_original_path: userUploadRes.file_path,
        user_original_url: userUploadRes.file_url,
        benchmark_original_filename: benchFile.name,
        benchmark_original_path: benchUploadRes.file_path,
        benchmark_original_url: benchUploadRes.file_url,
        project_id: selectedProjectId,
        campaign_objective: campaignObjective || undefined,
        target_platform: targetPlatform || undefined,
      });

      setPipelineStep("success");
      router.push(`/compare/${compareRes.id}`);

    } catch (err: any) {
      console.error(err);
      setErrorMsg(err.message || "An unexpected error occurred during creative comparison.");
      setPipelineStep("error");
    }
  };

  return (
    <div className="w-full max-w-4xl mx-auto space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        
        {/* Left: User Dropzone */}
        <div
          onDragEnter={(e) => { e.preventDefault(); setIsUserDragActive(true); }}
          onDragOver={(e) => { e.preventDefault(); setIsUserDragActive(true); }}
          onDragLeave={() => setIsUserDragActive(false)}
          onDrop={handleUserDrop}
          onClick={() => pipelineStep === "idle" && !userFile && userFileInputRef.current?.click()}
          className={`relative border-2 border-dashed rounded-2xl p-8 text-center transition-all duration-300 ${
            isUserDragActive 
              ? "border-primary bg-primary/5 shadow-md" 
              : "border-outline-variant/80 hover:border-primary bg-surface-container-low/20"
          } ${pipelineStep !== "idle" ? "pointer-events-none" : ""} ${!userFile ? "cursor-pointer" : "cursor-default"}`}
        >
          <input
            ref={userFileInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.webp,.mp4,.mov,.avi,.webm"
            onChange={handleUserFileChange}
            className="hidden"
          />

          <h4 className="text-xs font-bold text-primary uppercase tracking-wider mb-3">User Creative (Candidate)</h4>
          
          <AnimatePresence mode="wait">
            {userFile && userPreviewUrl ? (
              <div className="space-y-4 flex flex-col items-center">
                <div className="relative w-40 h-40 rounded-xl overflow-hidden border border-outline-variant bg-surface-container flex items-center justify-center">
                  {isUserVideo ? (
                    <div className="flex flex-col items-center gap-2 text-on-surface-variant">
                      <Video className="h-10 w-10 text-primary" />
                      <span className="text-[10px] font-semibold">Video preview loaded</span>
                    </div>
                  ) : (
                    <img src={userPreviewUrl} alt="User Asset" className="w-full h-full object-contain pointer-events-none" />
                  )}
                </div>
                <div>
                  <p className="text-xs font-bold text-on-surface truncate max-w-[200px]">{userFile.name}</p>
                  <p className="text-[9px] text-on-surface-variant/60">{(userFile.size / 1024 / 1024).toFixed(2)} MB</p>
                </div>
                <Button size="sm" variant="glass" className="text-xs h-7 py-1 px-3" onClick={(e) => { e.stopPropagation(); setUserFile(null); }}>
                  Change
                </Button>
              </div>
            ) : (
              <div className="py-6 flex flex-col items-center space-y-3">
                <div className="w-10 h-10 rounded-full bg-primary/5 border border-outline-variant/40 flex items-center justify-center shadow-inner">
                  <UploadCloud className="h-5 w-5 text-on-surface-variant" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-on-surface">Upload User Creative</p>
                  <p className="text-[10px] text-on-surface-variant/80 mt-1">JPG, PNG, WEBP, MP4, MOV, WEBM</p>
                </div>
              </div>
            )}
          </AnimatePresence>
        </div>

        {/* Right: Benchmark Dropzone */}
        <div
          onDragEnter={(e) => { e.preventDefault(); setIsBenchDragActive(true); }}
          onDragOver={(e) => { e.preventDefault(); setIsBenchDragActive(true); }}
          onDragLeave={() => setIsBenchDragActive(false)}
          onDrop={handleBenchDrop}
          onClick={() => pipelineStep === "idle" && !benchFile && benchFileInputRef.current?.click()}
          className={`relative border-2 border-dashed rounded-2xl p-8 text-center transition-all duration-300 ${
            isBenchDragActive 
              ? "border-primary bg-primary/5 shadow-md" 
              : "border-outline-variant/80 hover:border-primary bg-surface-container-low/20"
          } ${pipelineStep !== "idle" ? "pointer-events-none" : ""} ${!benchFile ? "cursor-pointer" : "cursor-default"}`}
        >
          <input
            ref={benchFileInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.webp,.mp4,.mov,.avi,.webm"
            onChange={handleBenchFileChange}
            className="hidden"
          />

          <h4 className="text-xs font-bold text-primary uppercase tracking-wider mb-3">Benchmark Creative (Control)</h4>
          
          <AnimatePresence mode="wait">
            {benchFile && benchPreviewUrl ? (
              <div className="space-y-4 flex flex-col items-center">
                <div className="relative w-40 h-40 rounded-xl overflow-hidden border border-outline-variant bg-surface-container flex items-center justify-center">
                  {isBenchVideo ? (
                    <div className="flex flex-col items-center gap-2 text-on-surface-variant">
                      <Video className="h-10 w-10 text-primary" />
                      <span className="text-[10px] font-semibold">Video preview loaded</span>
                    </div>
                  ) : (
                    <img src={benchPreviewUrl} alt="Benchmark Asset" className="w-full h-full object-contain pointer-events-none" />
                  )}
                </div>
                <div>
                  <p className="text-xs font-bold text-on-surface truncate max-w-[200px]">{benchFile.name}</p>
                  <p className="text-[9px] text-on-surface-variant/60">{(benchFile.size / 1024 / 1024).toFixed(2)} MB</p>
                </div>
                <Button size="sm" variant="glass" className="text-xs h-7 py-1 px-3" onClick={(e) => { e.stopPropagation(); setBenchFile(null); }}>
                  Change
                </Button>
              </div>
            ) : (
              <div className="py-6 flex flex-col items-center space-y-3">
                <div className="w-10 h-10 rounded-full bg-primary/5 border border-outline-variant/40 flex items-center justify-center shadow-inner">
                  <UploadCloud className="h-5 w-5 text-on-surface-variant" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-on-surface">Upload Benchmark Creative</p>
                  <p className="text-[10px] text-on-surface-variant/80 mt-1">JPG, PNG, WEBP, MP4, MOV, WEBM</p>
                </div>
              </div>
            )}
          </AnimatePresence>
        </div>

      </div>

      {/* Loading & Status States */}
      <AnimatePresence>
        {pipelineStep !== "idle" && (
          <motion.div 
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="p-6 bg-surface-container border border-outline-variant/60 rounded-2xl flex flex-col items-center space-y-4"
          >
            {pipelineStep.startsWith("uploading") && (
              <>
                <Loader2 className="h-8 w-8 text-primary animate-spin" />
                <p className="text-xs font-bold text-on-surface">
                  {pipelineStep === "uploading_user" ? "Uploading User Creative..." : "Uploading Benchmark Creative..."}
                </p>
              </>
            )}
            {pipelineStep === "initializing" && (
              <>
                <Loader2 className="h-8 w-8 text-secondary animate-spin" />
                <p className="text-xs font-bold text-on-surface">
                  Initializing Pairwise Difference Engine...
                </p>
                <p className="text-[10px] text-on-surface-variant/60">
                  Aligning campaign metrics and spawning keyframe saliency models.
                </p>
              </>
            )}
            {pipelineStep === "success" && (
              <p className="text-xs font-bold text-secondary">Creative Comparison Complete! Redirecting...</p>
            )}
            {pipelineStep === "error" && (
              <div className="flex flex-col items-center space-y-2">
                <AlertCircle className="h-8 w-8 text-destructive" />
                <p className="text-xs font-bold text-destructive">Comparison Failed</p>
                <p className="text-[10px] text-on-surface-variant">{errorMsg}</p>
                <Button size="sm" variant="secondary" onClick={() => setPipelineStep("idle")}>Try Again</Button>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Form Fields: Objective & Target Platform */}
      {pipelineStep === "idle" && userFile && benchFile && (
        <motion.div
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-surface-container-low/40 border border-outline-variant/60 rounded-xl p-6 space-y-5 shadow-sm text-left"
        >
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {/* Project Select */}
            <div className="space-y-2">
              <label className="text-[10px] font-bold text-on-surface flex items-center space-x-1.5 uppercase tracking-wider">
                <FolderOpen className="h-3.5 w-3.5 text-primary" />
                <span>Campaign Project</span>
              </label>
              <select
                value={selectedProjectId || ""}
                onChange={(e) => setSelectedProjectId(e.target.value ? parseInt(e.target.value) : undefined)}
                className="w-full bg-white border border-outline-variant rounded-md text-xs py-2 px-3 focus:outline-none focus:border-primary text-on-surface"
              >
                <option value="">No Project Mapping</option>
                {projects?.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>

            {/* Campaign Objective */}
            <div className="space-y-2">
              <label className="text-[10px] font-bold text-on-surface flex items-center space-x-1.5 uppercase tracking-wider">
                <Target className="h-3.5 w-3.5 text-primary" />
                <span>Campaign Objective</span>
              </label>
              <select
                value={campaignObjective}
                onChange={(e) => setCampaignObjective(e.target.value)}
                className="w-full bg-white border border-outline-variant rounded-md text-xs py-2 px-3 focus:outline-none focus:border-primary text-on-surface"
              >
                <option value="">Choose Strategy Group</option>
                <option value="conversion">Conversion / Lead Generation / Sales</option>
                <option value="awareness">Brand Awareness / Engagement / Reach</option>
                <option value="consideration">Consideration / Product Education</option>
              </select>
            </div>

            {/* Target Platform */}
            <div className="space-y-2">
              <label className="text-[10px] font-bold text-on-surface flex items-center space-x-1.5 uppercase tracking-wider">
                <Smartphone className="h-3.5 w-3.5 text-primary" />
                <span>Target Platform</span>
              </label>
              <select
                value={targetPlatform}
                onChange={(e) => setTargetPlatform(e.target.value)}
                className="w-full bg-white border border-outline-variant rounded-md text-xs py-2 px-3 focus:outline-none focus:border-primary text-on-surface"
              >
                <option value="">No Platform Enforcement</option>
                <option value="facebook">Facebook Ads</option>
                <option value="instagram">Instagram Feed / Stories</option>
                <option value="youtube">YouTube Video / Shorts</option>
                <option value="tiktok">TikTok Reels</option>
              </select>
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <Button
              type="button"
              onClick={handleCompareSubmit}
              disabled={uploadMutation.isPending}
              className="flex items-center gap-1.5 text-xs font-semibold"
            >
              <span>Run Difference Engine</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </motion.div>
      )}
    </div>
  );
}
