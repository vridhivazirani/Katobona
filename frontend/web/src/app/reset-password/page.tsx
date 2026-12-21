"use client";

import React, { useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { ErrorBanner, SuccessBanner } from "@/components/StateViews";

export default function ResetPasswordPage() {
  const [step, setStep] = useState<"request" | "confirm">("request");
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      const res = await apiFetch<any>("/auth/password-reset/request", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ email }),
      });
      setMsg(res.message);
      if (res.dev_reset_token) setToken(res.dev_reset_token);
      setStep("confirm");
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      const res = await apiFetch<any>("/auth/password-reset/confirm", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setMsg(res.message);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  return (
    <div className="min-h-screen bg-[#FAF7F2] flex items-center justify-center p-4">
      <div className="w-full max-w-md paper-card p-7 space-y-5">
        <h1 className="font-editorial text-2xl text-[#1C1B19]">Reset Password</h1>
        {err && <ErrorBanner message={err} />}
        {msg && <SuccessBanner message={msg} />}

        {step === "request" ? (
          <form onSubmit={handleRequest} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-[#46423C] mb-1.5">Account Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3.5 py-2.5 text-sm"
              />
            </div>
            <button type="submit" className="btn-primary w-full py-2.5 text-sm">
              Generate Reset Token
            </button>
          </form>
        ) : (
          <form onSubmit={handleConfirm} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-[#46423C] mb-1.5">Reset Token</label>
              <input
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3.5 py-2.5 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#46423C] mb-1.5">New Password (8+ chars)</label>
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3.5 py-2.5 text-sm"
              />
            </div>
            <button type="submit" className="btn-primary w-full py-2.5 text-sm">
              Update Password
            </button>
          </form>
        )}

        <p className="text-center text-xs text-[#5F5A52]">
          <Link href="/login" className="text-[#C83E2B] hover:underline">
            Back to Sign In
          </Link>
        </p>
      </div>
    </div>
  );
}
