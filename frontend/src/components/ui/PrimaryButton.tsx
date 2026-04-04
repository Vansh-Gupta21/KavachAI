"use client";

import { useRef } from "react";
import { cn } from "@/lib/utils";
import gsap from "gsap";

interface PrimaryButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  children: React.ReactNode;
}

export function PrimaryButton({ children, className, ...props }: PrimaryButtonProps) {
  const buttonRef = useRef<HTMLButtonElement>(null);

  const handleMouseEnter = () => {
    gsap.to(buttonRef.current, { scale: 1.02, duration: 0.2, ease: "power2.out" });
  };

  const handleMouseLeave = () => {
    gsap.to(buttonRef.current, { scale: 1, duration: 0.2, ease: "power2.out" });
  };

  const handleMouseDown = () => {
    gsap.to(buttonRef.current, { scale: 0.98, duration: 0.1, ease: "power2.out" });
  };

  const handleMouseUp = () => {
    gsap.to(buttonRef.current, { scale: 1.02, duration: 0.1, ease: "power2.out" });
  };

  return (
    <button
      ref={buttonRef}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      onMouseDown={handleMouseDown}
      onMouseUp={handleMouseUp}
      className={cn(
        "w-full bg-[#FACC15] text-[#0B1021] font-bold py-4 px-6 rounded-xl transition-colors hover:bg-yellow-400 active:bg-yellow-500 shadow-lg shadow-yellow-500/20",
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}
