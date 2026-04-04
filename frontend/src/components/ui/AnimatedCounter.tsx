"use client";

import { useRef } from "react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";

interface AnimatedCounterProps {
  value: number;
  prefix?: string;
  suffix?: string;
  duration?: number;
  className?: string;
}

export function AnimatedCounter({ value, prefix = "", suffix = "", duration = 1.5, className }: AnimatedCounterProps) {
  const elRef = useRef<HTMLSpanElement>(null);

  useGSAP(() => {
    if (!elRef.current) return;
    
    // Animate from 0 to target value
    const startValue = 0;
    
    // Store original text or set to 0 initially
    elRef.current.innerText = `${prefix}0${suffix}`;
    
    const obj = { val: startValue };
    
    gsap.to(obj, {
      val: value,
      duration: duration,
      ease: "power3.out",
      onUpdate: () => {
        if (elRef.current) {
          elRef.current.innerText = `${prefix}${Math.round(obj.val).toLocaleString()}${suffix}`;
        }
      }
    });
  }, [value, prefix, suffix, duration]);

  return <span ref={elRef} className={className}>{prefix}{value.toLocaleString()}{suffix}</span>;
}
