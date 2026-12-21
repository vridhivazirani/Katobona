"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { ErrorBanner } from "@/components/StateViews";

export default function LoginPage() {
  const { user, loading, login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && user) {
      router.replace("/");
    }
  }, [loading, user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      router.push("/");
    } catch (err: any) {
      setError(err.message || "Could not sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#FAF7F2] flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="h-12 w-12 mx-auto rounded-xl bg-[#C83E2B] text-white flex items-center justify-center font-editorial text-2xl font-semibold shadow-xs">
            言
          </div>
          <h1 className="mt-4 font-editorial text-3xl text-[#1C1B19]">Kotoba AI</h1>
          <p className="mt-1 text-sm text-[#5F5A52]">
            Your personal Japanese teacher, grounded in GENKI I (Third Edition)
          </p>
        </div>

        <form onSubmit={handleSubmit} className="paper-card p-7 space-y-5">
          <div>
            <h2 className="font-editorial text-xl text-[#1C1B19]">Sign in to your study desk</h2>
            <p className="text-xs text-[#5F5A52] mt-1">Resume your GENKI lessons and spaced-repetition schedule.</p>
          </div>

          {error && <ErrorBanner message={error} />}

          <div className="space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-xs font-medium text-[#46423C] mb-1.5">Email</label>
              <input
                id="login-email"
                name="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3.5 py-2.5 text-sm focus:border-[#C83E2B] focus:outline-none"
              />
            </div>
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label htmlFor="login-password" className="block text-xs font-medium text-[#46423C]">Password</label>
                <Link href="/reset-password" className="text-xs text-[#C83E2B] hover:underline">
                  Forgot password?
                </Link>
              </div>
              <input
                id="login-password"
                name="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3.5 py-2.5 text-sm focus:border-[#C83E2B] focus:outline-none"
              />
            </div>
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5 text-sm">
            {submitting ? "Signing in..." : "Sign In"}
          </button>

          <p className="text-center text-xs text-[#5F5A52]">
            New to Kotoba AI?{" "}
            <Link href="/register" className="font-medium text-[#C83E2B] hover:underline">
              Create a learner account
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
