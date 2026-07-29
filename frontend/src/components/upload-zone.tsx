"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { UploadCloud, FileImage, FolderOpen, ArrowRight, Loader2, AlertCircle, Target, Smartphone } from "lucide-react";
import { useProjects, useUploadCreative, useTriggerAnalysis } from "@/hooks/use-analysis";
import { Button } from "@/components/ui/button";

export default function UploadZone() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [selectedProjectId, setSelectedProjectId] = useState<number | undefined>(undefined);
  const [campaignObjective, setCampaignObjective] = useState<string>("");
  const [targetPlatform, setTargetPlatform] = useState<string>("");
  const [isDragActive, setIsDragActive] = useState<boolean>(false);
  const [pipelineStep, setPipelineStep] = useState<"idle" | "uploading" | "initializing" | "success" | "error">("idle");
  const [errorMsg, setErrorMsg] = useState<string>("");

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const { data: projects } = useProjects();
  const uploadMutation = useUploadCreative();
  const triggerMutation = useTriggerAnalysis();

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setIsDragActive(true);
    } else if (e.type === "dragleave") {
      setIsDragActive(false);
    }
  };

  const validateAndSetFile = (selectedFile: File) => {
    const ext = selectedFile.name.split(".").pop()?.toLowerCase();
    if (!ext || !["jpg", "jpeg", "png", "webp"].includes(ext)) {
      setErrorMsg("Unsupported format. Please upload a JPG, PNG, or WEBP image.");
      setPipelineStep("error");
      return;
    }
    setErrorMsg("");
    setFile(selectedFile);
    setPipelineStep("idle");
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndSetFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const handleUploadSubmit = async () => {
    if (!file) return;

    try {
      setPipelineStep("uploading");
      
      // Step 1: Upload raw image asset to FastAPI storage folder
      const uploadRes = await uploadMutation.mutateAsync(file);
      
      setPipelineStep("initializing");
      
      // Step 2: Register analysis pipeline task in Celery worker queue
      const analysisRes = await triggerMutation.mutateAsync({
        filename: uploadRes.filename,
        filePath: uploadRes.file_path,
        fileUrl: uploadRes.file_url,
        projectId: selectedProjectId,
        campaignObjective: campaignObjective || undefined,
        targetPlatform: targetPlatform || undefined,
      });

      setPipelineStep("success");
      router.push(`/analysis/${analysisRes.id}`);
      
    } catch (err: any) {
      console.error(err);
      setErrorMsg(err.message || "An unexpected error occurred during creative evaluation.");
      setPipelineStep("error");
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto space-y-6">
      <div
        onDragEnter={handleDrag}
        onDragOver={handleDrag}
        onDragLeave={handleDrag}
        onDrop={handleDrop}
        onClick={() => pipelineStep === "idle" && !file && fileInputRef.current?.click()}
        className={`relative border-2 border-dashed rounded-2xl p-12 text-center transition-all duration-300 ${
          isDragActive 
            ? "border-primary bg-primary/5 shadow-[0_0_20px_rgba(0,74,198,0.08)]" 
            : "border-outline-variant/80 hover:border-primary bg-surface-container-low/20"
        } ${pipelineStep !== "idle" ? "pointer-events-none" : ""} ${!file ? "cursor-pointer" : "cursor-default"}`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".jpg,.jpeg,.png,.webp"
          onChange={handleFileChange}
          className="hidden"
        />

        <AnimatePresence mode="wait">
          {pipelineStep === "idle" && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="space-y-4 flex flex-col items-center"
            >
              {file && previewUrl ? (
                <div className="space-y-4 w-full flex flex-col items-center">
                  <div className="relative w-40 h-40 rounded-xl overflow-hidden border border-outline-variant/80 shadow-md bg-surface-container">
                    <img 
                      src={previewUrl} 
                      alt="Upload Preview" 
                      className="w-full h-full object-contain pointer-events-none"
                    />
                  </div>
                  <div>
                    <p className="text-sm font-bold text-on-surface truncate max-w-md">
                      {file.name}
                    </p>
                    <p className="text-[10px] text-on-surface-variant/60 mt-0.5">
                      {(file.size / 1024 / 1024).toFixed(2)} MB • Image format verified
                    </p>
                  </div>
                  <div className="flex gap-2.5">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setFile(null);
                      }}
                      className="bg-white border border-outline-variant hover:bg-surface-container-low text-on-surface-variant hover:text-on-surface font-semibold text-xs py-2 px-4 rounded-md transition-all active:scale-[0.98] shadow-sm pointer-events-auto"
                    >
                      Change File
                    </button>
                  </div>
                </div>
              ) : (
                <>
                  <div className="mx-auto w-12 h-12 rounded-full bg-primary/5 flex items-center justify-center border border-outline-variant/40 shadow-inner">
                    <UploadCloud className="h-6 w-6 text-on-surface-variant" />
                  </div>
                  <div>
                    <p className="text-base font-semibold text-on-surface">
                      Drag & drop creative file here
                    </p>
                    <p className="text-xs text-on-surface-variant/80 mt-1">
                      Supports JPG, PNG, or WEBP formats (max 10MB)
                    </p>
                  </div>
                </>
              )}
            </motion.div>
          )}

          {(pipelineStep === "uploading" || pipelineStep === "initializing") && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="space-y-4 py-4"
            >
              <Loader2 className="h-10 w-10 text-primary animate-spin mx-auto" />
              <div>
                <p className="text-sm font-semibold text-on-surface">
                  {pipelineStep === "uploading" ? "Uploading asset to storage..." : "Initializing AI attention engine..."}
                </p>
                <p className="text-xs text-on-surface-variant/80 mt-1">
                  Computing layout contours and gaze priors.
                </p>
              </div>
            </motion.div>
          )}

          {pipelineStep === "success" && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="space-y-3 py-4 text-secondary"
            >
              <div className="mx-auto w-12 h-12 rounded-full bg-secondary-container/20 border border-secondary-container flex items-center justify-center">
                <ArrowRight className="h-6 w-6" />
              </div>
              <p className="text-sm font-semibold">Creative Initialized! Redirecting to report...</p>
            </motion.div>
          )}

          {pipelineStep === "error" && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="space-y-3 py-4"
            >
              <AlertCircle className="h-10 w-10 text-destructive mx-auto" />
              <div>
                <p className="text-sm font-semibold text-destructive">Processing Failed</p>
                <p className="text-xs text-on-surface-variant mt-1">{errorMsg}</p>
              </div>
              <Button size="sm" variant="secondary" onClick={() => setPipelineStep("idle")}>
                Try Again
              </Button>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Campaign Parameters & Project mapping Form */}
      {pipelineStep === "idle" && file && (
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
                onChange={(e) => setSelectedProjectId(e.target.value ? Number(e.target.value) : undefined)}
                className="w-full bg-surface-container-lowest border border-outline-variant rounded-lg text-xs text-on-surface px-3 py-2.5 outline-none focus:ring-1 focus:ring-primary"
              >
                <option value="">Standalone Analysis</option>
                {projects?.map((proj) => (
                  <option key={proj.id} value={proj.id}>
                    {proj.name}
                  </option>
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
                className="w-full bg-surface-container-lowest border border-outline-variant rounded-lg text-xs text-on-surface px-3 py-2.5 outline-none focus:ring-1 focus:ring-primary"
              >
                <option value="">General (Auto-detect)</option>
                <option value="Awareness">Awareness</option>
                <option value="Consideration">Consideration</option>
                <option value="Conversion">Conversion</option>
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
                className="w-full bg-surface-container-lowest border border-outline-variant rounded-lg text-xs text-on-surface px-3 py-2.5 outline-none focus:ring-1 focus:ring-primary"
              >
                <option value="">General Compliance</option>
                <option value="instagram_story">Instagram Story</option>
                <option value="facebook_feed">Facebook Feed</option>
                <option value="google_display">Google Display</option>
                <option value="linkedin_feed">LinkedIn Feed</option>
                <option value="tiktok_ad">TikTok Ad</option>
              </select>
            </div>
          </div>

          <div className="pt-3 border-t border-outline-variant/30 flex justify-end">
            <Button onClick={handleUploadSubmit} variant="primary" className="px-6 py-2.5 text-[10px] font-bold uppercase tracking-wider">
              Analyze Creative
            </Button>
          </div>
        </motion.div>
      )}
    </div>
  );
}
