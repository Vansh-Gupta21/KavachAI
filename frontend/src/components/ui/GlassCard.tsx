import { ReactNode } from "react";
import { cn } from "@/lib/utils";

interface GlassCardProps {
  children: ReactNode;
  className?: string;
}

export function GlassCard({ children, className }: GlassCardProps) {
  return (
    <div
      className={cn(
        "bg-[#111827]/60 backdrop-blur-md rounded-2xl border border-white/10 shadow-[0_4px_24px_-4px_rgba(0,0,0,0.5)]",
        className
      )}
    >
      {children}
    </div>
  );
}
