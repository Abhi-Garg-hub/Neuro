"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { 
  useProjects, 
  useCreateProject, 
  useDeleteProject, 
  useDeleteAnalysis 
} from "@/hooks/use-analysis";
import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import * as api from "@/lib/api";
import { cn } from "@/lib/utils";

export default function ProjectsPage() {
  const { data: projects, isLoading, refetch } = useProjects();
  const createMutation = useCreateProject();
  const deleteProjectMutation = useDeleteProject();
  const deleteAnalysisMutation = useDeleteAnalysis();

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  
  // Track expanded projects to show their analyses list
  const [expandedProjects, setExpandedProjects] = useState<Record<number, boolean>>({});
  const [projectAnalyses, setProjectAnalyses] = useState<Record<number, api.Analysis[]>>({});
  const [loadingAnalyses, setLoadingAnalyses] = useState<Record<number, boolean>>({});

  // Fetch analyses for a project when expanded
  const toggleProjectExpand = async (projectId: number) => {
    const isExpanded = !expandedProjects[projectId];
    setExpandedProjects(prev => ({ ...prev, [projectId]: isExpanded }));

    if (isExpanded && !projectAnalyses[projectId]) {
      setLoadingAnalyses(prev => ({ ...prev, [projectId]: true }));
      try {
        const analyses = await api.fetchProjectAnalyses(projectId);
        setProjectAnalyses(prev => ({ ...prev, [projectId]: analyses }));
      } catch (err) {
        console.error("Failed to load project analyses:", err);
      } finally {
        setLoadingAnalyses(prev => ({ ...prev, [projectId]: false }));
      }
    }
  };

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;

    await createMutation.mutateAsync({ name, description });
    setName("");
    setDescription("");
    setIsModalOpen(false);
    refetch();
  };

  const handleDeleteProject = async (e: React.MouseEvent, id: number) => {
    e.preventDefault();
    e.stopPropagation();
    if (confirm("Are you sure you want to delete this campaign folder? ALL associated creative analysis records will be permanently deleted.")) {
      await deleteProjectMutation.mutateAsync(id);
      refetch();
    }
  };

  const handleDeleteAnalysis = async (e: React.MouseEvent, analysisId: number, projectId: number) => {
    e.preventDefault();
    e.stopPropagation();
    if (confirm("Delete this analysis report?")) {
      await deleteAnalysisMutation.mutateAsync(analysisId);
      // Reload analyses list for this expanded folder
      const analyses = await api.fetchProjectAnalyses(projectId);
      setProjectAnalyses(prev => ({ ...prev, [projectId]: analyses }));
    }
  };

  return (
    <div className="space-y-stack-lg animate-fade-in pb-16">
      {/* Page Header */}
      <div className="flex justify-between items-end border-b border-outline-variant/30 pb-4">
        <div>
          <h2 className="font-headline-lg text-3xl font-black text-on-surface tracking-tight">Campaign Projects</h2>
          <p className="font-body-md text-sm text-on-surface-variant mt-1">
            Manage and analyze your creative intelligence workspaces.
          </p>
        </div>
        <button 
          onClick={() => setIsModalOpen(true)} 
          className="flex items-center gap-2 bg-primary hover:bg-surface-tint text-on-primary font-label-md text-sm py-2 px-4 rounded-md transition-all active:scale-[0.98] shadow-sm"
        >
          <span className="material-symbols-outlined text-lg">create_new_folder</span>
          <span>New Project</span>
        </button>
      </div>

      {/* Toolbar / Filters mock */}
      <div className="flex items-center justify-between bg-surface-container-lowest p-stack-sm rounded-xl border border-outline-variant/60 shadow-[0_1px_3px_0_rgba(0,0,0,0.02)] px-4 py-2">
        <div className="flex items-center gap-2">
          <button className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-label-md text-xs text-on-surface bg-surface-container-high/60 hover:bg-surface-container-high transition-colors">
            <span>All Projects</span>
            <span className="material-symbols-outlined text-sm">expand_more</span>
          </button>
          <div className="h-5 w-[1px] bg-outline-variant/60 mx-1"></div>
          <button className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-label-md text-xs text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high/40 transition-colors">
            <span className="material-symbols-outlined text-sm">filter_list</span>
            <span>Filter</span>
          </button>
        </div>
        <div className="flex items-center gap-2">
          <span className="font-body-sm text-xs text-on-surface-variant/80">Sort by:</span>
          <button className="flex items-center gap-0.5 px-2 py-1 rounded font-label-md text-xs text-on-surface hover:bg-surface-container-high/40 transition-colors">
            <span>Last Modified</span>
            <span className="material-symbols-outlined text-sm">arrow_downward</span>
          </button>
        </div>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-gutter">
          {[1, 2, 3].map(n => (
            <div key={n} className="h-44 bg-surface-container-lowest border border-outline-variant/40 rounded-xl animate-pulse" />
          ))}
        </div>
      ) : projects && projects.length > 0 ? (
        <div className="space-y-6">
          {/* Campaign Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-gutter">
            {projects.map((project) => {
              const isExpanded = !!expandedProjects[project.id];
              const analysesList = projectAnalyses[project.id] || [];
              const assetCount = analysesList.length;

              return (
                <div key={project.id} id={`project-${project.id}`} className="flex flex-col">
                  {/* Project Card */}
                  <article 
                    onClick={() => toggleProjectExpand(project.id)}
                    className={cn(
                      "group bg-surface-container-lowest border rounded-xl overflow-hidden flex flex-col hover:shadow-md transition-all duration-300 cursor-pointer select-none",
                      isExpanded ? "border-primary ring-1 ring-primary/30" : "border-outline-variant/60 shadow-[0_1px_3px_0_rgba(0,0,0,0.03)]"
                    )}
                  >
                    {/* Visual header block */}
                    <div className="h-28 w-full relative overflow-hidden bg-gradient-to-br from-primary-fixed/40 to-surface-container-high/70 flex items-center justify-center">
                      <span className="material-symbols-outlined text-primary/40 text-5xl group-hover:scale-110 transition-transform duration-300">folder_open</span>
                      <div className="absolute top-3 right-3 bg-surface-container-lowest/90 backdrop-blur-sm px-2 py-0.5 rounded font-label-md text-[10px] text-on-surface flex items-center gap-1 border border-outline-variant/40">
                        <span className="w-1.5 h-1.5 rounded-full bg-secondary"></span>
                        Active
                      </div>
                    </div>

                    {/* Description Block */}
                    <div className="p-stack-md flex-1 flex flex-col space-y-3">
                      <div>
                        <h3 className="font-headline-sm text-base font-bold text-on-surface group-hover:text-primary transition-colors line-clamp-1">{project.name}</h3>
                        <p className="font-body-sm text-xs text-on-surface-variant/80 mt-1 line-clamp-2 min-h-[32px]">
                          {project.description || "No description provided."}
                        </p>
                      </div>

                      {/* Footer border stats */}
                      <div className="pt-stack-sm border-t border-outline-variant/40 flex items-center justify-between text-on-surface-variant/80 text-xs">
                        <div className="flex items-center gap-1.5 font-label-md font-semibold text-primary">
                          <span className="material-symbols-outlined text-[16px]">collections</span>
                          <span>Details / Assets</span>
                        </div>
                        <button 
                          onClick={(e) => handleDeleteProject(e, project.id)}
                          className="p-1 hover:text-destructive hover:bg-surface-container rounded transition-colors"
                          title="Delete Campaign Folder"
                        >
                          <span className="material-symbols-outlined text-base">delete</span>
                        </button>
                      </div>
                    </div>
                  </article>
                </div>
              );
            })}
          </div>

          {/* Dynamic Expanded Section View beneath the grid */}
          {projects.map((project) => {
            const isExpanded = !!expandedProjects[project.id];
            if (!isExpanded) return null;

            const analyses = projectAnalyses[project.id] || [];
            const isLoadingAnalyses = !!loadingAnalyses[project.id];

            return (
              <div 
                key={`expand-${project.id}`} 
                className="bg-surface-container-lowest border border-primary/20 rounded-xl p-6 shadow-md animate-slide-up space-y-4"
              >
                <div className="flex justify-between items-center border-b border-outline-variant/40 pb-2">
                  <div className="flex items-center gap-2">
                    <span className="material-symbols-outlined text-primary text-xl">folder_open</span>
                    <h3 className="font-headline-sm text-base font-bold text-on-surface">{project.name} — Folder Contents</h3>
                  </div>
                  <button 
                    onClick={() => setExpandedProjects(prev => ({ ...prev, [project.id]: false }))} 
                    className="p-1 text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high/40 rounded transition-colors"
                  >
                    <span className="material-symbols-outlined text-lg">close</span>
                  </button>
                </div>

                {isLoadingAnalyses ? (
                  <div className="space-y-2 py-4">
                    <div className="h-4 bg-surface-container rounded animate-pulse" />
                    <div className="h-4 bg-surface-container rounded animate-pulse" />
                  </div>
                ) : analyses && analyses.length > 0 ? (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse text-xs">
                      <thead>
                        <tr className="bg-surface-container-low/20 border-b border-outline-variant/60 text-on-surface-variant font-bold uppercase tracking-wider text-[10px]">
                          <th className="py-3 px-4">Creative Asset</th>
                          <th className="py-3 px-4">Status</th>
                          <th className="py-3 px-4 text-center">Gaze Score</th>
                          <th className="py-3 px-4 text-center">CTA Score</th>
                          <th className="py-3 px-4">Analyzed At</th>
                          <th className="py-3 px-4 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-outline-variant/30 text-sm text-on-surface">
                        {analyses.map((analysis) => (
                          <tr key={analysis.id} className="hover:bg-surface-container-low/25 transition-colors">
                            <td className="py-3 px-4 font-semibold text-on-surface truncate max-w-[200px]" title={analysis.original_filename}>
                              {analysis.original_filename}
                            </td>
                            <td className="py-3 px-4">
                              <span className={cn(
                                "inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border",
                                {
                                  "text-secondary bg-secondary-container/20 border-secondary-container": analysis.status === "SUCCESS",
                                  "text-primary bg-primary-container/20 border-primary-container animate-pulse": analysis.status === "PENDING" || analysis.status === "PROCESSING",
                                  "text-destructive bg-destructive/10 border-destructive/20": analysis.status === "FAILURE",
                                }
                              )}>
                                {analysis.status}
                              </span>
                            </td>
                            <td className="py-3 px-4 text-center font-extrabold text-primary">
                              {analysis.layout_metrics?.attention_score ?? "—"}
                            </td>
                            <td className="py-3 px-4 text-center font-extrabold text-secondary">
                              {(() => {
                                const score = analysis.layout_metrics?.cta_score ?? "—";
                                if (score && typeof score === 'object' && (score as any).metric_status === 'not_applicable') {
                                  return "N/A";
                                }
                                return score;
                              })()}
                            </td>
                            <td className="py-3 px-4 text-xs text-on-surface-variant/80">
                              {new Date(analysis.created_at).toLocaleDateString()}
                            </td>
                            <td className="py-3 px-4 text-right">
                              <div className="flex justify-end gap-1.5">
                                <Link href={`/analysis/${analysis.id}`}>
                                  <button className="flex items-center gap-1 bg-surface-container border border-outline-variant hover:bg-surface-container-high text-on-surface font-label-md text-xs py-1 px-2.5 rounded transition-all">
                                    <span className="material-symbols-outlined text-xs">open_in_new</span>
                                    <span>Open</span>
                                  </button>
                                </Link>
                                <button 
                                  onClick={(e) => handleDeleteAnalysis(e, analysis.id, project.id)}
                                  className="p-1 hover:text-destructive hover:bg-surface-container rounded transition-colors"
                                >
                                  <span className="material-symbols-outlined text-sm">delete</span>
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="text-center py-8 space-y-2 select-none">
                    <span className="material-symbols-outlined text-3xl text-on-surface-variant/40">folder_open</span>
                    <p className="text-xs text-on-surface-variant/80">No creative audits are mapped to this campaign folder.</p>
                    <p className="text-[10px] text-on-surface-variant/50">Upload creatives on the dashboard page and select this project to group them.</p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <Card className="border-outline-variant/60 bg-surface-container-lowest select-none">
          <CardContent className="p-16 text-center space-y-4">
            <span className="material-symbols-outlined text-5xl text-on-surface-variant/30">create_new_folder</span>
            <div className="space-y-1">
              <h3 className="text-base font-bold text-on-surface">No Campaign Projects Created</h3>
              <p className="text-xs text-on-surface-variant max-w-sm mx-auto leading-relaxed">
                Organize your advertising folders by campaign name. Click the button to initialize your first campaign workspace.
              </p>
            </div>
            <button 
              onClick={() => setIsModalOpen(true)} 
              className="inline-flex items-center gap-2 bg-primary hover:bg-surface-tint text-on-primary font-label-md text-sm py-2 px-4 rounded-md transition-all active:scale-[0.98]"
            >
              <span className="material-symbols-outlined text-lg">add</span>
              <span>Create Campaign Workspace</span>
            </button>
          </CardContent>
        </Card>
      )}

      {/* Modal Dialog container */}
      <Dialog isOpen={isModalOpen} onClose={() => setIsModalOpen(false)}>
        <h2 className="text-lg font-bold text-on-surface mb-4 flex items-center space-x-2 border-b border-outline-variant/40 pb-2">
          <span className="material-symbols-outlined text-primary">create_new_folder</span>
          <span>New Campaign Project</span>
        </h2>
        <form onSubmit={handleCreateProject} className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-on-surface-variant">Project Name *</label>
            <input
              type="text"
              required
              placeholder="e.g. Q4 Holiday Campaign"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full bg-surface-container-lowest border border-outline-variant rounded-md text-sm text-on-surface px-3 py-2 outline-none focus:ring-1 focus:ring-primary focus:border-primary transition-all"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-on-surface-variant">Description</label>
            <textarea
              placeholder="e.g. Creatives for banner ads, landing pages, and promotional social graphics."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={3}
              className="w-full bg-surface-container-lowest border border-outline-variant rounded-md text-sm text-on-surface px-3 py-2 outline-none focus:ring-1 focus:ring-primary focus:border-primary transition-all"
            />
          </div>
          <div className="flex space-x-3 justify-end pt-2 border-t border-outline-variant/40">
            <button 
              type="button" 
              onClick={() => setIsModalOpen(false)}
              className="bg-surface-container border border-outline-variant hover:bg-surface-container-high text-on-surface font-label-md text-xs py-1.5 px-3 rounded transition-all"
            >
              Cancel
            </button>
            <button 
              type="submit" 
              className="bg-primary hover:bg-surface-tint text-on-primary font-label-md text-xs py-1.5 px-4 rounded transition-all active:scale-[0.98]"
              disabled={createMutation.isPending}
            >
              {createMutation.isPending ? "Creating..." : "Create Project"}
            </button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
