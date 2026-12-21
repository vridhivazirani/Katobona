"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { ErrorBanner } from "@/components/StateViews";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await register(fullName, email, password);
      router.push("/");
    } catch (err: any) {
      setError(err.message || "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#FAF7F2] flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="h-12 w-12 mx-auto rounded-xl bg-[#C83E2B] text-white flex items-center justify-center font-editorial text-2xl font-semibold">
            言
          </div>
          <h1 className="mt-4 font-editorial text-3xl text-[#1C1B19]">Begin with GENKI I</h1>
          <p className="mt-1 text-sm text-[#5F5A52]">Create your private Kotoba AI learning profile</p>
        </div>

        <form onSubmit={handleSubmit} className="paper-card p-7 space-y-5">
          {error && <ErrorBanner message={error} />}

          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-[#46423C] mb-1.5">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Aiko Tanaka"
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3.5 py-2.5 text-sm focus:border-[#C83E2B] focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#46423C] mb-1.5">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="aiko@example.com"
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3.5 py-2.5 text-sm focus:border-[#C83E2B] focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#46423C] mb-1.5">Password (8+ characters)</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3.5 py-2.5 text-sm focus:border-[#C83E2B] focus:outline-none"
              />
            </div>
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5 text-sm">
            {submitting ? "Creating account..." : "Create Account"}
          </button>

          <p className="text-center text-xs text-[#5F5A52]">
            Already have an account?{" "}
            <Link href="/login" className="font-medium text-[#C83E2B] hover:underline">
              Sign in
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
