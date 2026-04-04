"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";
import { Shield } from "lucide-react";
import { PrimaryButton } from "@/components/ui/PrimaryButton";
import { GlassCard } from "@/components/ui/GlassCard";
import { cn } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";

const LANGS = ["EN", "हिंदी", "தமிழ்", "ಕನ್ನಡ"];

export default function LandingPage() {
  const router = useRouter();
  const { sendOtp, login, loading } = useAuth();
  
  const [step, setStep] = useState<"phone" | "otp">("phone");
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState(["", "", "", "", "", ""]);
  const [error, setError] = useState("");
  const [activeLang, setActiveLang] = useState("EN");
  
  const container = useRef<HTMLDivElement>(null);
  const shieldRef = useRef<SVGSVGElement>(null);
  const taglineRef = useRef<HTMLHeadingElement>(null);
  const otpRefs = useRef<(HTMLInputElement | null)[]>([]);

  useGSAP(() => {
    // Shield auto-draw animation
    if (shieldRef.current) {
      gsap.fromTo(
        shieldRef.current.querySelectorAll("path"),
        { strokeDasharray: 1000, strokeDashoffset: 1000 },
        { strokeDashoffset: 0, duration: 2, ease: "power2.inOut" }
      );
      gsap.fromTo(shieldRef.current, { scale: 0.8 }, { scale: 1, duration: 1.5, ease: "elastic.out(1, 0.3)" });
    }

    // Tagline letter-by-letter
    if (taglineRef.current) {
      const text = taglineRef.current.innerText;
      taglineRef.current.innerHTML = "";
      text.split("").forEach((char) => {
        const span = document.createElement("span");
        span.innerText = char === " " ? "\u00A0" : char;
        span.style.opacity = "0";
        taglineRef.current?.appendChild(span);
      });

      gsap.to(taglineRef.current.children, {
        opacity: 1,
        stagger: 0.05,
        duration: 0.1,
        ease: "power1.inOut",
        delay: 1,
      });
    }
  }, { scope: container });

  // OTP page load animation
  useGSAP(() => {
    if (step === "otp") {
      gsap.from(".otp-element", {
        y: 40,
        opacity: 0,
        stagger: 0.1,
        ease: "power3.out",
        duration: 0.6,
      });
      otpRefs.current[0]?.focus();
    }
  }, [step]);

  // Handlers
  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    
    if (phone.length !== 10) {
      setError("Please enter a valid 10-digit phone number");
      return;
    }
    
    const result = await sendOtp(phone);
    
    if (result.success) {
      setStep("otp");
    } else {
      setError(result.error || "Failed to send OTP");
    }
  };

  const handleOtpChange = (index: number, value: string) => {
    if (!/^[0-9]?$/.test(value)) return;
    
    const newOtp = [...otp];
    newOtp[index] = value;
    setOtp(newOtp);

    // Auto focus next
    if (value && index < 5) {
      otpRefs.current[index + 1]?.focus();
    }

    // Auto submit on 6th
    if (value && index === 5 && newOtp.every(v => v !== "")) {
      verifyOtp(newOtp.join(""));
    }
  };

  const handleOtpKeyDown = (index: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Backspace" && !otp[index] && index > 0) {
        otpRefs.current[index - 1]?.focus();
    }
  };

  const verifyOtp = async (code: string) => {
    setError("");
    
    const result = await login(phone, code);
    
    if (result.success) {
      // Success animation before redirect
      gsap.to(container.current, {
        opacity: 0,
        y: -20,
        duration: 0.5,
        ease: "power2.inOut",
        onComplete: () => {
          if (result.isNewUser) {
            router.push("/onboarding");
          } else {
            router.push("/dashboard");
          }
        }
      });
    } else {
      setError(result.error || "Invalid OTP. Please try again.");
    }
  };

  return (
    <main ref={container} className="flex-1 flex flex-col items-center justify-center p-6 relative min-h-screen">
      <div className="w-full max-w-sm mx-auto flex flex-col items-center gap-8">
        
        {/* Logo Area */}
        <div className="flex flex-col items-center gap-4 mt-8">
          <Shield 
            ref={shieldRef} 
            className="w-24 h-24 text-[#FACC15] drop-shadow-[0_0_15px_rgba(250,204,21,0.5)]" 
            strokeWidth={1.5}
            style={{ strokeDasharray: 1000, strokeDashoffset: 1000 }}
          />
          <h1 className="text-3xl font-extrabold tracking-tight">KavachAI</h1>
          <h2 ref={taglineRef} className="text-slate-400 font-medium h-6">Your income, protected.</h2>
        </div>

        {/* Input Area */}
        <GlassCard className="w-full p-6 mt-4">
          {step === "phone" ? (
            <form onSubmit={handleSendOtp} className="flex flex-col gap-6">
              <div className="flex flex-col gap-2">
                <label className="text-sm text-slate-300 font-medium ml-1">Mobile Number</label>
                <div className="flex bg-[#0B1021]/50 border border-white/10 rounded-xl overflow-hidden focus-within:border-[#FACC15]/50 transition-colors">
                  <div className="flex items-center justify-center px-4 bg-white/5 text-slate-300 border-r border-white/10">
                    +91
                  </div>
                  <input
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value.replace(/\D/g, "").slice(0, 10))}
                    placeholder="Enter your number"
                    className="flex-1 bg-transparent border-none text-white px-4 py-3 focus:outline-none placeholder:text-slate-500"
                    autoFocus
                  />
                </div>
                {error && (
                  <p className="text-red-400 text-xs mt-1">{error}</p>
                )}
              </div>
              <PrimaryButton type="submit" disabled={loading || phone.length !== 10} className="disabled:opacity-50">
                {loading ? "Sending..." : "Get OTP"}
              </PrimaryButton>
            </form>
          ) : (
            <div className="flex flex-col gap-6">
              <div className="flex flex-col gap-2 otp-element">
                <label className="text-sm text-slate-300 font-medium ml-1">Enter Verification Code</label>
                <div className="flex justify-between gap-2">
                  {otp.map((digit, i) => (
                    <input
                      key={i}
                      ref={(el) => { otpRefs.current[i] = el; }}
                      type="text"
                      inputMode="numeric"
                      value={digit}
                      onChange={(e) => handleOtpChange(i, e.target.value)}
                      onKeyDown={(e) => handleOtpKeyDown(i, e)}
                      className="w-12 h-14 bg-[#0B1021]/50 border border-white/10 rounded-xl text-center text-xl font-bold text-white focus:border-[#FACC15]/50 focus:outline-none transition-colors"
                    />
                  ))}
                </div>
                {error && (
                  <p className="text-red-400 text-xs mt-1">{error}</p>
                )}
              </div>
              <PrimaryButton 
                onClick={() => verifyOtp(otp.join(""))} 
                disabled={loading || otp.join("").length !== 6} 
                className="otp-element disabled:opacity-50"
              >
                {loading ? "Verifying..." : "Verify & Continue"}
              </PrimaryButton>
              <button 
                onClick={() => {
                  setStep("phone");
                  setError("");
                }} 
                className="otp-element text-sm text-slate-400 hover:text-white transition-colors"
              >
                Incorrect number? Change
              </button>
            </div>
          )}
        </GlassCard>

        {/* Footer Langs */}
        <div className="mt-8 flex items-center justify-center gap-3">
          {LANGS.map(lang => (
            <button 
              key={lang}
              onClick={() => setActiveLang(lang)}
              className={cn(
                "px-3 py-1 text-xs rounded-full border transition-colors",
                activeLang === lang 
                  ? "bg-white/10 border-white/20 text-white" 
                  : "border-transparent text-slate-500 hover:text-slate-300"
              )}
            >
              {lang}
            </button>
          ))}
        </div>

      </div>
    </main>
  );
}
