import { NextResponse } from "next/server";

// Mock event cache across requests (In Vercel serverless this is not guaranteed to persist)
// but for demo MVP polling it's fine.
let idCounter = 1;

export async function GET() {
  const types = ["RAIN", "AQI", "TRAFFIC"];
  const severities = ["LOW", "HIGH", "CRITICAL"];
  
  // Randomly generate a new event some of the time
  const newEvents = [];
  if (Math.random() > 0.5) {
      const type = types[Math.floor(Math.random() * types.length)];
      const severity = severities[Math.floor(Math.random() * severities.length)] as "LOW" | "HIGH" | "CRITICAL";
      const val = type === "RAIN" ? Math.floor(Math.random() * 20) : type === "AQI" ? Math.floor(Math.random() * 400) : Math.floor(Math.random() * 100);
      
      let message = `Sensor reading updated for ${type}. Current value: ${val}${type === "RAIN" ? "mm/h" : type === "TRAFFIC" ? "%" : ""}`;
      if (severity === "CRITICAL") message = `Threshold breach detected! Policy trigger evaluating for ${type} at level ${val}.`;
      
      newEvents.push({
          id: `evt_${Date.now()}_${idCounter++}`,
          timestamp: new Date().toISOString(),
          type,
          severity,
          message
      });
  }

  return NextResponse.json({ events: newEvents });
}
