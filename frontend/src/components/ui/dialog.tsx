import React from "react";
import { cn } from "@/lib/utils";
import { X } from "lucide-react";

interface DialogProps {
  isOpen: boolean;
  onClose: () => void;
  children: React.ReactNode;
}

export const Dialog: React.FC<DialogProps> = ({ isOpen, onClose, children }) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop backdrop blur */}
      <div 
        className="fixed inset-0 bg-black/85 backdrop-blur-sm transition-opacity duration-300" 
        onClick={onClose}
      />
      
      {/* Modal Box */}
      <div className="relative w-full max-w-md bg-card rounded-xl border border-border p-6 shadow-2xl z-10 animate-slide-up">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-on-surface-variant/70 hover:text-on-surface transition-colors p-1 rounded-md hover:bg-surface-container-low"
        >
          <X className="h-5 w-5" />
        </button>
        {children}
      </div>
    </div>
  );
};
