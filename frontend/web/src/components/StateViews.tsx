"use client";

import React from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

export function LoadingState({ message = "Loading..." }: { message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-[#5F5A52]">
      <Loader2 className="h-6 w-6 animate-spin text-[#C83E2B] mb-3" />
      <p className="text-sm">{message}</p>
    </div>
  );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-xl border border-[#C83E2B]/30 bg-[#C83E2B]/8 p-4 flex items-start justify-between gap-4">
      <div className="flex items-start gap-3">
        <AlertCircle className="h-5 w-5 text-[#C83E2B] shrink-0 mt-0.5" />
        <p className="text-sm text-[#7A2014]">{message}</p>
      </div>
      {onRetry && (
        <button onClick={onRetry} className="btn-secondary px-3 py-1.5 text-xs shrink-0">
          Retry
        </button>
      )}
    </div>
  );
}

export function SuccessBanner({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-[#3A6B4C]/30 bg-[#3A6B4C]/10 p-3.5 flex items-center gap-2.5">
      <CheckCircle2 className="h-4 w-4 text-[#3A6B4C] shrink-0" />
      <p className="text-sm text-[#274B35]">{message}</p>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="paper-card p-10 text-center">
      <p className="font-editorial text-lg text-[#1C1B19]">{title}</p>
      <p className="mt-1.5 text-sm text-[#5F5A52] max-w-md mx-auto">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
