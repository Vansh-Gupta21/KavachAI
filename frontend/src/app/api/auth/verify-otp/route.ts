import { NextResponse } from "next/server";

export async function POST(req: Request) {
  try {
    const { phone, code } = await req.json();
    
    if (!phone || !code || code.length !== 6) {
      return NextResponse.json({ error: "Invalid input" }, { status: 400 });
    }

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    console.log(`Calling backend: ${apiUrl}/auth/verify-otp with phone: ${phone}, code: ${code}`);

    const backendRes = await fetch(`${apiUrl}/auth/verify-otp`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ phone, otp: code }),
    });

    const data = await backendRes.json();

    if (!backendRes.ok) {
      console.error("Backend error from verify-otp:", data);
      return NextResponse.json(
        { error: data.detail || data.error || "Failed to verify OTP" },
        { status: backendRes.status }
      );
    }

    return NextResponse.json({ 
      success: true, 
      message: "OTP verified successfully",
      access_token: data.access_token,
      worker_id: data.worker_id,
      is_new_user: data.is_new_user,
      worker_data: data.worker_data
    });
  } catch (err) {
    console.error("Failed to verify OTP:", err);
    return NextResponse.json({ error: "Internal server error" }, { status: 500 });
  }
}
