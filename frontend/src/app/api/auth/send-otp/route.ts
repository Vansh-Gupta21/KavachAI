import { NextResponse } from "next/server";

export async function POST(req: Request) {
  try {
    const { phone } = await req.json();
    
    if (!phone || phone.length !== 10) {
      return NextResponse.json({ error: "Invalid phone number" }, { status: 400 });
    }

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    console.log(`Calling backend: ${apiUrl}/auth/send-otp with phone: ${phone}`);

    const backendRes = await fetch(`${apiUrl}/auth/send-otp`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ phone }),
    });

    const data = await backendRes.json();

    if (!backendRes.ok) {
      console.error("Backend error from send-otp:", data);
      return NextResponse.json({ error: data.detail || data.error || "Failed to send OTP" }, { status: backendRes.status });
    }

    return NextResponse.json({ success: true, message: "OTP sent successfully" });
  } catch (err) {
    console.error("Failed to send OTP:", err);
    return NextResponse.json({ error: "Internal server error" }, { status: 500 });
  }
}
