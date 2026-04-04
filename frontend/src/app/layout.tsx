import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/contexts/AuthContext";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "KavachAI - Your income, protected.",
  description: "AI-powered parametric income insurance for Indian Q-Commerce gig delivery workers.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${inter.className} antialiased h-full`}>
      <body className="min-h-full flex flex-col bg-[#0B1021] text-white">
        <div className="fixed inset-0 z-[-1] bg-space-grid opacity-20 pointer-events-none" />
        <AuthProvider>
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}
