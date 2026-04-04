"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";
import { ChevronLeft, Search, Check, AlertTriangle, CloudRain, Wind, ShieldCheck } from "lucide-react";
import { PrimaryButton } from "@/components/ui/PrimaryButton";
import { GlassCard } from "@/components/ui/GlassCard";
import { AnimatedCounter } from "@/components/ui/AnimatedCounter";
import { cn } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient, DarkStore, QuoteResponse, PurchaseResponse } from "@/lib/api";

const PLATFORMS = [
  { id: "blinkit", name: "Blinkit", color: "border-green-500", bg: "bg-green-500/10" },
  { id: "zepto", name: "Zepto", color: "border-purple-500", bg: "bg-purple-500/10" },
  { id: "swiggy", name: "Swiggy", color: "border-orange-500", bg: "bg-orange-500/10" },
];

export default function OnboardingPage() {
  const router = useRouter();
  const { user, register } = useAuth();
  
  const [step, setStep] = useState(1);
  const [direction, setDirection] = useState(1);
  
  const [profile, setProfile] = useState({ 
    name: "", 
    email: "",
    working_hours_per_day: 8,
    working_days_per_week: 6,
    preferred_language: "en"
  });
  const [platform, setPlatform] = useState("");
  const [locationQuery, setLocationQuery] = useState("");
  const [selectedLocation, setSelectedLocation] = useState<DarkStore | null>(null);
  const [earnings, setEarnings] = useState(5000);
  
  const [showCheckout, setShowCheckout] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [darkStores, setDarkStores] = useState<DarkStore[]>([]);
  const [quote, setQuote] = useState<QuoteResponse | null>(null);
  const [purchaseResponse, setPurchaseResponse] = useState<PurchaseResponse | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);
  const progressRef = useRef<HTMLDivElement>(null);
  const stepContainerRef = useRef<HTMLDivElement>(null);
  const checkoutRef = useRef<HTMLDivElement>(null);

  // Load dark stores on mount
  useEffect(() => {
    const loadDarkStores = async () => {
      try {
        const response = await apiClient.getDarkStores();
        if (response.data?.dark_stores) {
          setDarkStores(response.data.dark_stores);
        }
      } catch (error) {
        console.error('Failed to load dark stores:', error);
      }
    };
    
    loadDarkStores();
  }, []);

  // Filter dark stores based on platform and search
  const filteredStores = darkStores.filter(store => {
    const matchesPlatform = !platform || store.platform === platform;
    const matchesSearch = !locationQuery || 
      store.name.toLowerCase().includes(locationQuery.toLowerCase()) ||
      store.city.toLowerCase().includes(locationQuery.toLowerCase()) ||
      store.address.toLowerCase().includes(locationQuery.toLowerCase());
    return matchesPlatform && matchesSearch;
  });

  // Progress Bar
  useGSAP(() => {
    gsap.to(progressRef.current, {
      width: `${((step - 1) / 3) * 100}%`,
      duration: 0.5,
      ease: "power2.out"
    });
  }, [step]);

  // Step Transitions
  useGSAP(() => {
    if (!stepContainerRef.current) return;
    
    gsap.fromTo(stepContainerRef.current, 
      { x: direction > 0 ? 50 : -50, opacity: 0 },
      { x: 0, opacity: 1, duration: 0.4, ease: "power2.out" }
    );
  }, [step]);

  // Checkout Slide Up
  useGSAP(() => {
    if (showCheckout && checkoutRef.current) {
      gsap.fromTo(checkoutRef.current,
        { y: 400, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.6, ease: "power3.out" }
      );
    }
  }, [showCheckout]);

  const nextStep = async () => {
    setError("");
    
    if (step === 4) {
      // Get quote before showing checkout
      if (!selectedLocation) {
        setError("Please select a location");
        return;
      }
      
      setLoading(true);
      try {
        const response = await apiClient.getQuote({
          dark_store_id: selectedLocation.id,
          weekly_earnings: earnings
        });
        
        if (response.data) {
          setQuote(response.data);
          setShowCheckout(true);
        } else {
          setError(response.error || "Failed to get quote");
        }
      } catch (error) {
        setError("Failed to get quote");
      } finally {
        setLoading(false);
      }
      return;
    }
    
    setDirection(1);
    setStep(s => s + 1);
  };

  const prevStep = () => {
    setDirection(-1);
    setShowCheckout(false);
    setStep(s => s - 1);
  };

  const handleActivate = async () => {
    if (!selectedLocation || !user || !quote) {
      setError("Missing required information");
      return;
    }
    
    setLoading(true);
    try {
      // Register worker
      const registerResult = await register({
        phone: user.phone,
        name: profile.name,
        email: profile.email,
        platform: platform,
        dark_store_id: selectedLocation.id,
        average_weekly_earnings: earnings,
        hourly_rate: earnings / (profile.working_hours_per_day * profile.working_days_per_week),
        working_hours_per_day: profile.working_hours_per_day,
        working_days_per_week: profile.working_days_per_week,
        preferred_language: profile.preferred_language
      });

      if (!registerResult.success) {
        setError(registerResult.error || "Registration failed");
        return;
      }

      // Purchase policy
      const purchaseResult = await apiClient.purchasePolicy({
        dark_store_id: selectedLocation.id,
        weekly_earnings: earnings,
        worker_id: user.id
      });

      if (purchaseResult.data) {
        setPurchaseResponse(purchaseResult.data);
        
        // If Razorpay order created, show payment flow
        if (purchaseResult.data.razorpay_order_id) {
          // Integrate Razorpay here
          console.log('Razorpay order ID:', purchaseResult.data.razorpay_order_id);
        }
        
        // Success animation before redirect
        gsap.to(containerRef.current, {
          opacity: 0,
          y: -20,
          duration: 0.5,
          ease: "power2.inOut",
          onComplete: () => {
            router.push("/dashboard");
          }
        });
      } else {
        setError(purchaseResult.error || "Policy purchase failed");
      }
    } catch (error) {
      setError("Activation failed");
    } finally {
      setLoading(false);
    }
  };

  const renderStep = () => {
    switch (step) {
      case 1:
        return (
          <div className="flex flex-col gap-6">
            <div>
              <h3 className="text-xl font-semibold mb-2">Welcome! What's your name?</h3>
              <p className="text-slate-400 text-sm">Let's get to know you better</p>
            </div>
            <input
              type="text"
              value={profile.name}
              onChange={(e) => setProfile({ ...profile, name: e.target.value })}
              placeholder="Enter your full name"
              className="w-full bg-[#0B1021]/50 border border-white/10 rounded-xl px-4 py-3 focus:border-[#FACC15]/50 focus:outline-none transition-colors"
              autoFocus
            />
            <input
              type="email"
              value={profile.email}
              onChange={(e) => setProfile({ ...profile, email: e.target.value })}
              placeholder="Email address (optional)"
              className="w-full bg-[#0B1021]/50 border border-white/10 rounded-xl px-4 py-3 focus:border-[#FACC15]/50 focus:outline-none transition-colors"
            />
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-sm text-slate-300 mb-1 block">Hours/day</label>
                <input
                  type="number"
                  min="1"
                  max="12"
                  value={profile.working_hours_per_day}
                  onChange={(e) => setProfile({ ...profile, working_hours_per_day: parseInt(e.target.value) || 8 })}
                  className="w-full bg-[#0B1021]/50 border border-white/10 rounded-xl px-3 py-2 focus:border-[#FACC15]/50 focus:outline-none transition-colors"
                />
              </div>
              <div>
                <label className="text-sm text-slate-300 mb-1 block">Days/week</label>
                <input
                  type="number"
                  min="1"
                  max="7"
                  value={profile.working_days_per_week}
                  onChange={(e) => setProfile({ ...profile, working_days_per_week: parseInt(e.target.value) || 6 })}
                  className="w-full bg-[#0B1021]/50 border border-white/10 rounded-xl px-3 py-2 focus:border-[#FACC15]/50 focus:outline-none transition-colors"
                />
              </div>
            </div>
            {error && <p className="text-red-400 text-sm">{error}</p>}
          </div>
        );

      case 2:
        return (
          <div className="flex flex-col gap-6">
            <div>
              <h3 className="text-xl font-semibold mb-2">Which platform do you work with?</h3>
              <p className="text-slate-400 text-sm">Select your primary delivery platform</p>
            </div>
            <div className="grid grid-cols-1 gap-3">
              {PLATFORMS.map((p) => (
                <button
                  key={p.id}
                  onClick={() => setPlatform(p.id)}
                  className={cn(
                    "p-4 border-2 rounded-xl transition-all",
                    platform === p.id
                      ? `${p.color} ${p.bg} border-current`
                      : "border-white/10 hover:border-white/20"
                  )}
                >
                  <div className="font-medium">{p.name}</div>
                </button>
              ))}
            </div>
            {error && <p className="text-red-400 text-sm">{error}</p>}
          </div>
        );

      case 3:
        return (
          <div className="flex flex-col gap-6">
            <div>
              <h3 className="text-xl font-semibold mb-2">Where do you work?</h3>
              <p className="text-slate-400 text-sm">Select your dark store location</p>
            </div>
            <div className="relative">
              <Search className="absolute left-3 top-3 w-4 h-4 text-slate-400" />
              <input
                type="text"
                value={locationQuery}
                onChange={(e) => setLocationQuery(e.target.value)}
                placeholder="Search by name, city, or area..."
                className="w-full bg-[#0B1021]/50 border border-white/10 rounded-xl pl-10 pr-4 py-3 focus:border-[#FACC15]/50 focus:outline-none transition-colors"
              />
            </div>
            <div className="max-h-60 overflow-y-auto space-y-2">
              {filteredStores.map((store) => (
                <button
                  key={store.id}
                  onClick={() => setSelectedLocation(store)}
                  className={cn(
                    "w-full p-3 border rounded-xl text-left transition-all",
                    selectedLocation?.id === store.id
                      ? "border-[#FACC15] bg-[#FACC15]/10"
                      : "border-white/10 hover:border-white/20"
                  )}
                >
                  <div className="font-medium">{store.name}</div>
                  <div className="text-sm text-slate-400">{store.city} • {store.platform}</div>
                  <div className="text-xs text-slate-500 mt-1">{store.address}</div>
                </button>
              ))}
            </div>
            {error && <p className="text-red-400 text-sm">{error}</p>}
          </div>
        );

      case 4:
        return (
          <div className="flex flex-col gap-6">
            <div>
              <h3 className="text-xl font-semibold mb-2">Weekly Earnings</h3>
              <p className="text-slate-400 text-sm">Your average weekly income from deliveries</p>
            </div>
            <div className="text-center">
              <div className="text-4xl font-bold text-[#FACC15] mb-2">
                ₹<AnimatedCounter value={earnings} />
              </div>
              <p className="text-slate-400">per week</p>
            </div>
            <input
              type="range"
              min="1000"
              max="15000"
              step="500"
              value={earnings}
              onChange={(e) => setEarnings(parseInt(e.target.value))}
              className="w-full"
            />
            <div className="flex justify-between text-xs text-slate-400">
              <span>₹1,000</span>
              <span>₹15,000</span>
            </div>
            {error && <p className="text-red-400 text-sm">{error}</p>}
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <main ref={containerRef} className="flex-1 flex flex-col p-6 relative min-h-screen">
      <div className="w-full max-w-md mx-auto">
        {/* Progress Bar */}
        <div className="mb-8">
          <div className="h-1 bg-white/10 rounded-full overflow-hidden">
            <div ref={progressRef} className="h-full bg-[#FACC15] transition-all duration-500" style={{ width: "0%" }} />
          </div>
          <div className="flex justify-between mt-2 text-xs text-slate-400">
            <span>Profile</span>
            <span>Platform</span>
            <span>Location</span>
            <span>Earnings</span>
          </div>
        </div>

        {/* Step Content */}
        <div ref={stepContainerRef} className="mb-8">
          {renderStep()}
        </div>

        {/* Navigation */}
        <div className="flex gap-3">
          {step > 1 && (
            <button
              onClick={prevStep}
              className="flex items-center gap-2 px-4 py-2 border border-white/10 rounded-xl hover:border-white/20 transition-colors"
            >
              <ChevronLeft className="w-4 h-4" />
              Back
            </button>
          )}
          <PrimaryButton
            onClick={nextStep}
            disabled={loading || (step === 1 && !profile.name) || (step === 2 && !platform) || (step === 3 && !selectedLocation)}
            className="flex-1 disabled:opacity-50"
          >
            {loading ? "Loading..." : step === 4 ? "Get Quote" : "Continue"}
          </PrimaryButton>
        </div>
      </div>

      {/* Checkout Slide Up */}
      {showCheckout && quote && (
        <div ref={checkoutRef} className="fixed inset-0 bg-black/50 flex items-end z-50">
          <div className="bg-[#0B1021] border-t border-white/10 rounded-t-3xl p-6 w-full max-w-md mx-auto">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-xl font-semibold">Policy Quote</h3>
              <button onClick={() => setShowCheckout(false)} className="text-slate-400 hover:text-white">
                ×
              </button>
            </div>

            <div className="space-y-4 mb-6">
              <div className="flex justify-between">
                <span className="text-slate-400">Risk Tier</span>
                <span className="font-medium capitalize">{quote.risk_tier}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Weekly Premium</span>
                <span className="font-medium text-[#FACC15]">₹{quote.weekly_premium}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Coverage Cap</span>
                <span className="font-medium">₹{quote.coverage_cap}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Location</span>
                <span className="font-medium">{quote.dark_store_name}</span>
              </div>
            </div>

            <div className="border-t border-white/10 pt-4">
              <h4 className="font-medium mb-2">Covered Triggers:</h4>
              <div className="flex flex-wrap gap-2">
                {quote.covered_triggers.map((trigger) => (
                  <span key={trigger} className="px-2 py-1 bg-[#FACC15]/20 text-[#FACC15] rounded-full text-xs">
                    {trigger.replace('_', ' ')}
                  </span>
                ))}
              </div>
            </div>

            <div className="mt-6 space-y-3">
              <PrimaryButton
                onClick={handleActivate}
                disabled={loading}
                className="w-full disabled:opacity-50"
              >
                {loading ? "Activating..." : "Activate Protection"}
              </PrimaryButton>
              <button
                onClick={() => setShowCheckout(false)}
                className="w-full px-4 py-2 border border-white/10 rounded-xl hover:border-white/20 transition-colors"
              >
                Back
              </button>
            </div>

            {error && <p className="text-red-400 text-sm mt-2">{error}</p>}
          </div>
        </div>
      )}
    </main>
  );
}
