"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";
import { Bell, Shield, CloudRain, Wind, AlertTriangle, ArrowDownLeft, MessageSquare, X, User, LogOut, History, TrendingUp } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";
import { AnimatedCounter } from "@/components/ui/AnimatedCounter";
import { PrimaryButton } from "@/components/ui/PrimaryButton";
import { cn } from "@/lib/utils";
import { useAuth } from "@/contexts/AuthContext";
import { apiClient, Policy, Claim, SignalReading } from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const { user, logout, refreshProfile } = useAuth();
  
  const [payoutReady, setPayoutReady] = useState(false);
  const [showPayoutOverlay, setShowPayoutOverlay] = useState(false);
  const [payoutAmount, setPayoutAmount] = useState(0);
  const [chatOpen, setChatOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [activePolicy, setActivePolicy] = useState<Policy | null>(null);
  const [recentClaims, setRecentClaims] = useState<Claim[]>([]);
  const [recentSignals, setRecentSignals] = useState<SignalReading[]>([]);
  const [showProfile, setShowProfile] = useState(false);

  const bellRef = useRef<SVGSVGElement>(null);
  const shieldRef = useRef<HTMLDivElement>(null);
  const overlayRef = useRef<HTMLDivElement>(null);
  const chatRef = useRef<HTMLDivElement>(null);

  // Load dashboard data
  useEffect(() => {
    const loadDashboardData = async () => {
      if (!user) return;
      
      setLoading(true);
      try {
        // Load policies
        const policiesResponse = await apiClient.getMyPolicies();
        if (policiesResponse.data?.active_policy) {
          setActivePolicy(policiesResponse.data.active_policy);
        }

        // Load recent claims
        const claimsResponse = await apiClient.getMyClaims();
        if (claimsResponse.data?.claims) {
          setRecentClaims(claimsResponse.data.claims.slice(0, 5));
        }

        // Load recent signals
        const signalsResponse = await apiClient.getRecentSignals(10);
        if (signalsResponse.data?.signals) {
          setRecentSignals(signalsResponse.data.signals);
        }
      } catch (error) {
        console.error('Failed to load dashboard data:', error);
        setError('Failed to load dashboard data');
      } finally {
        setLoading(false);
      }
    };

    loadDashboardData();
  }, [user]);

  // Setup real-time simulation
  useEffect(() => {
    const handleSimulatedPayout = (e: any) => {
      setPayoutAmount(e.detail.amount || 2500);
      setShowPayoutOverlay(true);
      setPayoutReady(true);
    };

    window.addEventListener("simulate_payout", handleSimulatedPayout);
    return () => window.removeEventListener("simulate_payout", handleSimulatedPayout);
  }, []);

  // Bell Pulse
  useGSAP(() => {
    if (payoutReady && bellRef.current) {
      gsap.to(bellRef.current, {
        scale: 1.2,
        rotation: 15,
        duration: 0.3,
        ease: "power2.inOut",
        yoyo: true,
        repeat: -1
      });
    }
  }, [payoutReady]);

  // Overlay Slide Up
  useGSAP(() => {
    if (showPayoutOverlay && overlayRef.current) {
      gsap.fromTo(overlayRef.current,
        { y: 400, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.6, ease: "power3.out" }
      );
    }
  }, [showPayoutOverlay]);

  const handleLogout = async () => {
    await logout();
  };

  const getSignalIcon = (signalType: string) => {
    switch (signalType) {
      case 'weather': return <CloudRain className="w-4 h-4" />;
      case 'aqi': return <Wind className="w-4 h-4" />;
      case 'traffic': return <AlertTriangle className="w-4 h-4" />;
      default: return <Shield className="w-4 h-4" />;
    }
  };

  const getSignalSeverityColor = (severity: string) => {
    switch (severity) {
      case 'critical': return 'text-red-400';
      case 'high': return 'text-orange-400';
      case 'medium': return 'text-yellow-400';
      default: return 'text-green-400';
    }
  };

  const getClaimStatusColor = (status: string) => {
    switch (status) {
      case 'auto_approved': return 'text-green-400';
      case 'pending': return 'text-yellow-400';
      case 'manual_review': return 'text-orange-400';
      case 'rejected': return 'text-red-400';
      default: return 'text-gray-400';
    }
  };

  if (!user) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="text-white">Loading...</div>
      </div>
    );
  }

  return (
    <main className="flex-1 flex flex-col relative min-h-screen">
      {/* Header */}
      <header className="bg-[#0B1021]/80 backdrop-blur-lg border-b border-white/10 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Shield className="w-8 h-8 text-[#FACC15]" />
            <div>
              <h1 className="text-xl font-bold">KavachAI</h1>
              <p className="text-xs text-slate-400">Income Protection</p>
            </div>
          </div>
          
          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowProfile(!showProfile)}
              className="w-8 h-8 rounded-full bg-[#FACC15]/20 flex items-center justify-center"
            >
              <User className="w-4 h-4 text-[#FACC15]" />
            </button>
            
            <button
              onClick={() => setChatOpen(!chatOpen)}
              className="w-8 h-8 rounded-full bg-white/10 flex items-center justify-center"
            >
              <MessageSquare className="w-4 h-4 text-white" />
            </button>
            
            <button
              onClick={handleLogout}
              className="w-8 h-8 rounded-full bg-white/10 flex items-center justify-center"
            >
              <LogOut className="w-4 h-4 text-white" />
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <div className="flex-1 p-6">
        <div className="max-w-6xl mx-auto">
          {/* Welcome Section */}
          <div className="mb-8">
            <h2 className="text-2xl font-bold mb-2">Welcome back, {user.name}!</h2>
            <p className="text-slate-400">Your income protection is active and monitoring</p>
          </div>

          {/* Stats Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
            <GlassCard className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="w-10 h-10 rounded-full bg-[#FACC15]/20 flex items-center justify-center">
                  <TrendingUp className="w-5 h-5 text-[#FACC15]" />
                </div>
                <span className="text-sm text-slate-400">This Week</span>
              </div>
              <div className="text-3xl font-bold mb-1">
                ₹<AnimatedCounter value={user.total_payout_received} />
              </div>
              <p className="text-sm text-slate-400">Total Payouts</p>
            </GlassCard>

            <GlassCard className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="w-10 h-10 rounded-full bg-green-500/20 flex items-center justify-center">
                  <Shield className="w-5 h-5 text-green-400" />
                </div>
                <span className="text-sm text-slate-400">Active</span>
              </div>
              <div className="text-3xl font-bold mb-1">
                {activePolicy ? '₹' + activePolicy.remaining_coverage.toFixed(0) : '0'}
              </div>
              <p className="text-sm text-slate-400">Coverage Left</p>
            </GlassCard>

            <GlassCard className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="w-10 h-10 rounded-full bg-blue-500/20 flex items-center justify-center">
                  <History className="w-5 h-5 text-blue-400" />
                </div>
                <span className="text-sm text-slate-400">Total</span>
              </div>
              <div className="text-3xl font-bold mb-1">
                {user.total_claims}
              </div>
              <p className="text-sm text-slate-400">Claims Filed</p>
            </GlassCard>
          </div>

          {/* Active Policy */}
          {activePolicy && (
            <GlassCard className="p-6 mb-8">
              <h3 className="text-lg font-semibold mb-4">Active Policy</h3>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div>
                  <p className="text-sm text-slate-400 mb-1">Policy Number</p>
                  <p className="font-medium">{activePolicy.policy_number}</p>
                </div>
                <div>
                  <p className="text-sm text-slate-400 mb-1">Weekly Premium</p>
                  <p className="font-medium">₹{activePolicy.weekly_premium}</p>
                </div>
                <div>
                  <p className="text-sm text-slate-400 mb-1">Risk Tier</p>
                  <p className="font-medium capitalize">{activePolicy.risk_tier}</p>
                </div>
                <div>
                  <p className="text-sm text-slate-400 mb-1">Expires</p>
                  <p className="font-medium">{new Date(activePolicy.end_date).toLocaleDateString()}</p>
                </div>
              </div>
            </GlassCard>
          )}

          {/* Recent Claims */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <GlassCard className="p-6">
              <h3 className="text-lg font-semibold mb-4">Recent Claims</h3>
              {recentClaims.length > 0 ? (
                <div className="space-y-3">
                  {recentClaims.map((claim) => (
                    <div key={claim.id} className="flex items-center justify-between p-3 bg-white/5 rounded-lg">
                      <div>
                        <p className="font-medium">{claim.claim_number}</p>
                        <p className="text-sm text-slate-400">{claim.trigger_type}</p>
                      </div>
                      <div className="text-right">
                        <p className={cn("text-sm font-medium", getClaimStatusColor(claim.status))}>
                          {claim.status.replace('_', ' ')}
                        </p>
                        <p className="text-sm text-slate-400">₹{claim.payout_amount || 0}</p>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-slate-400 text-center py-8">No claims yet</p>
              )}
            </GlassCard>

            {/* Recent Signals */}
            <GlassCard className="p-6">
              <h3 className="text-lg font-semibold mb-4">Recent Signals</h3>
              {recentSignals.length > 0 ? (
                <div className="space-y-3">
                  {recentSignals.map((signal) => (
                    <div key={signal.id} className="flex items-center justify-between p-3 bg-white/5 rounded-lg">
                      <div className="flex items-center gap-3">
                        <div className={cn("p-2 rounded", getSignalSeverityColor(signal.severity))}>
                          {getSignalIcon(signal.signal_type)}
                        </div>
                        <div>
                          <p className="font-medium capitalize">{signal.signal_type}</p>
                          <p className="text-sm text-slate-400">{new Date(signal.signal_timestamp).toLocaleTimeString()}</p>
                        </div>
                      </div>
                      <div className="text-right">
                        <p className={cn("text-sm font-medium", getSignalSeverityColor(signal.severity))}>
                          {signal.severity}
                        </p>
                        <p className="text-sm text-slate-400">{signal.confidence_score}%</p>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-slate-400 text-center py-8">No recent signals</p>
              )}
            </GlassCard>
          </div>
        </div>
      </div>

      {/* Payout Overlay */}
      {showPayoutOverlay && (
        <div ref={overlayRef} className="fixed inset-0 bg-black/50 flex items-end z-50">
          <div className="bg-[#0B1021] border-t border-white/10 rounded-t-3xl p-6 w-full max-w-md mx-auto">
            <div className="text-center mb-6">
              <div className="w-16 h-16 rounded-full bg-[#FACC15]/20 flex items-center justify-center mx-auto mb-4">
                <ArrowDownLeft className="w-8 h-8 text-[#FACC15]" />
              </div>
              <h3 className="text-xl font-semibold mb-2">Payout Approved!</h3>
              <div className="text-3xl font-bold text-[#FACC15] mb-2">
                ₹<AnimatedCounter value={payoutAmount} />
              </div>
              <p className="text-slate-400">has been credited to your account</p>
            </div>
            
            <PrimaryButton
              onClick={() => {
                setShowPayoutOverlay(false);
                setPayoutReady(false);
                refreshProfile();
              }}
              className="w-full"
            >
              Great!
            </PrimaryButton>
          </div>
        </div>
      )}

      {/* Profile Dropdown */}
      {showProfile && (
        <div className="absolute top-16 right-6 bg-[#0B1021] border border-white/10 rounded-xl p-4 w-64 z-40">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-full bg-[#FACC15]/20 flex items-center justify-center">
              <User className="w-5 h-5 text-[#FACC15]" />
            </div>
            <div>
              <p className="font-medium">{user.name}</p>
              <p className="text-sm text-slate-400">{user.phone}</p>
            </div>
          </div>
          
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-slate-400">Platform</span>
              <span className="capitalize">{user.platform}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Dark Store</span>
              <span>{user.dark_store.name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Earnings/Week</span>
              <span>₹{user.average_weekly_earnings}</span>
            </div>
          </div>
          
          <button
            onClick={() => setShowProfile(false)}
            className="w-full mt-4 px-4 py-2 border border-white/10 rounded-lg hover:border-white/20 transition-colors text-sm"
          >
            Close
          </button>
        </div>
      )}
    </main>
  );
}
