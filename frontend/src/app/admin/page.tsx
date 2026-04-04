"use client";

import { useEffect, useState, useRef } from "react";
import { GlassCard } from "@/components/ui/GlassCard";
import { PrimaryButton } from "@/components/ui/PrimaryButton";
import { Activity, ShieldAlert, Cpu, Database, Play } from "lucide-react";
import { cn } from "@/lib/utils";

interface EventLog {
  id: string;
  timestamp: string;
  type: string;
  severity: "LOW" | "HIGH" | "CRITICAL";
  message: string;
}

export default function AdminPage() {
  const [auth, setAuth] = useState(false);
  const [tokenInput, setTokenInput] = useState("");
  const [events, setEvents] = useState<EventLog[]>([]);
  const scrollRef = useRef<HTMLDivElement>(null);

  const [simType, setSimType] = useState("rain");
  const [simVal, setSimVal] = useState("15");

  const login = (e: React.FormEvent) => {
    e.preventDefault();
    const secret = process.env.NEXT_PUBLIC_ADMIN_TOKEN || "admin";
    if (tokenInput === secret) setAuth(true);
    else alert("Invalid token");
  };

  useEffect(() => {
    if (!auth) return;
    
    // Poll the events API
    const fetchEvents = async () => {
      try {
        const res = await fetch("/api/admin/events");
        const data = await res.json();
        setEvents(prev => {
          const newEvents: EventLog[] = [...data.events, ...prev].slice(0, 50); // Keep last 50
          return newEvents;
        });
      } catch (err) {}
    };

    fetchEvents();
    const interval = setInterval(fetchEvents, 3000);
    return () => clearInterval(interval);
  }, [auth]);

  useEffect(() => {
    if (scrollRef.current) {
        scrollRef.current.scrollTop = 0;
    }
  }, [events]);

  const triggerSim = async (e: React.FormEvent) => {
    e.preventDefault();
    // Simulate disruption by calling our mock payout locally in another tab, or sending to backend.
    setEvents(prev => {
      const newEvent: EventLog = {
        id: Date.now().toString(),
        timestamp: new Date().toISOString(),
        type: "MANUAL_OVERRIDE",
        severity: "CRITICAL",
        message: `Triggered global payout for [${simType}] val:${simVal}`
      };
      return [newEvent, ...prev].slice(0, 50);
    });

    // For demo purposes, emit custom event on window so dashboard can pick it up
    try {
        const amt = simType === "rain" ? 1500 : (simType === "traffic" ? 500 : 2500);
        window.dispatchEvent(new CustomEvent('simulate_payout', { detail: { amount: amt } }));
        alert("Disruption Triggered! Open dashboard in another tab (or this window) to see effect if running.");
    } catch(e) {}
  };

  if (!auth) {
    return (
      <main className="flex-1 flex flex-col items-center justify-center p-6 bg-[#0B1021]">
        <GlassCard className="w-full max-w-sm p-6 flex flex-col gap-6 font-mono">
          <div className="flex items-center gap-2 text-red-500 mb-4">
            <Cpu className="w-6 h-6" />
            <h2 className="text-xl font-bold">KavachAI Root_</h2>
          </div>
          <form onSubmit={login} className="flex flex-col gap-4">
            <input 
              type="password" 
              value={tokenInput}
              onChange={e => setTokenInput(e.target.value)}
              placeholder="Enter Admin Token"
              className="bg-black/50 border border-white/10 p-3 text-green-400 font-mono rounded focus:border-red-500 focus:outline-none"
            />
            <PrimaryButton className="bg-red-500 hover:bg-red-600 text-white rounded font-mono shadow-none py-3">
              [ ACCESS ]
            </PrimaryButton>
          </form>
          <div className="text-xs text-slate-500 mt-2">
            Try "admin" if no NEXT_PUBLIC_ADMIN_TOKEN is setup.
          </div>
        </GlassCard>
      </main>
    );
  }

  return (
    <main className="flex-1 flex flex-col min-h-screen p-6 font-mono text-sm gap-6">
      <div className="flex justify-between items-center pb-4 border-b border-white/10">
        <h1 className="text-2xl font-bold text-red-500 flex items-center gap-2"><Database className="w-6 h-6"/> SYSTEM_DASHBOARD</h1>
        <div className="flex items-center gap-2 bg-green-500/10 text-green-400 px-3 py-1 rounded border border-green-500/20">
          <Activity className="w-4 h-4 animate-pulse" /> LIVE
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: "ACTIVE_POLICIES", val: "14,024", col: "text-blue-400" },
          { label: "TOTAL_PAYOUTS", val: "₹1.4M", col: "text-green-400" },
          { label: "LOSS_RATIO", val: "42.8%", col: "text-orange-400" },
          { label: "FRAUD_FLAGS", val: "12", col: "text-red-400" },
        ].map(k => (
          <GlassCard key={k.label} className="p-4 rounded-lg bg-black/40 border-white/5">
            <div className="text-slate-500 text-xs mb-1">{k.label}</div>
            <div className={cn("text-2xl font-bold", k.col)}>{k.val}</div>
          </GlassCard>
        ))}
      </div>

      <div className="flex flex-col md:flex-row gap-6 flex-1">
        
        {/* Terminal Feed */}
        <GlassCard className="flex-1 flex flex-col rounded-lg bg-black/60 border-white/5 overflow-hidden">
          <div className="bg-white/5 px-4 py-2 text-xs text-slate-500 border-b border-white/5 font-semibold">
            &gt; TAIL -F /VAR/LOG/EVENTS
          </div>
          <div ref={scrollRef} className="flex-1 p-4 overflow-y-auto flex flex-col gap-1 font-mono text-xs max-h-[400px]">
             {events.length === 0 ? <div className="text-slate-600">Waiting for payload...</div> : null}
             {events.map((e, i) => (
                <div key={e.id + i} className="flex gap-4">
                  <span className="text-slate-500 shrink-0">{new Date(e.timestamp).toLocaleTimeString()}</span>
                  <span className={cn(
                    "w-16 shrink-0",
                    e.severity === "CRITICAL" ? "text-red-500 font-bold" : e.severity === "HIGH" ? "text-orange-400" : "text-blue-400"
                  )}>[{e.severity}]</span>
                  <span className="text-slate-300">{e.type}:</span>
                  <span className="text-green-300 break-all">{e.message}</span>
                </div>
             ))}
          </div>
        </GlassCard>

        {/* Action Panel */}
        <GlassCard className="w-full md:w-[350px] flex flex-col rounded-lg bg-[#110B0B] border-red-500/20">
          <div className="bg-red-500/10 px-4 py-2 text-xs text-red-500 border-b border-red-500/20 font-bold flex items-center gap-2">
            <ShieldAlert className="w-4 h-4" /> ROOT_OVERRIDE_SHELL
          </div>
          <form onSubmit={triggerSim} className="p-4 flex flex-col gap-4">
            <div className="flex flex-col gap-1">
              <label className="text-xs text-slate-400">TARGET_VECTOR</label>
              <select 
                value={simType} 
                onChange={e => setSimType(e.target.value)}
                className="bg-black border border-white/10 rounded p-2 text-white focus:outline-none focus:border-red-500"
              >
                <option value="rain">METEOROLOGICAL_RAIN</option>
                <option value="aqi">ATMOSPHERIC_AQI</option>
                <option value="traffic">CIVIC_GRIDLOCK</option>
              </select>
            </div>
            
            <div className="flex flex-col gap-1">
              <label className="text-xs text-slate-400">INTENSITY_VALUE</label>
              <input 
                type="number" 
                value={simVal}
                onChange={e => setSimVal(e.target.value)}
                className="bg-black border border-white/10 rounded p-2 text-white focus:outline-none focus:border-red-500"
              />
            </div>

            <button type="submit" className="mt-4 bg-red-500 hover:bg-red-600 text-white font-bold py-3 rounded flex justify-center items-center gap-2 transition-colors">
              <Play className="w-4 h-4 fill-white" /> EXECUTE_PAYLOAD
            </button>
          </form>
        </GlassCard>

      </div>
    </main>
  );
}
