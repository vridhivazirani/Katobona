"use client";

import React from "react";

export function SourceBadge({
  origin,
  pageLabel,
}: {
  origin: "textbook" | "textbook_linked" | "ai_explanation" | "ai_practice" | "ai_generated" | "workbook_imported" | string;
  pageLabel?: string | null;
}) {
  if (origin === "textbook" || origin === "textbook_linked") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-[#C83E2B]/25 bg-[#C83E2B]/8 px-2 py-0.5 text-xs font-medium text-[#A63121]">
        GENKI I{pageLabel ? ` · p.${pageLabel}` : ""}
      </span>
    );
  }
  if (origin === "ai_explanation") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-[#2B4A6F]/25 bg-[#2B4A6F]/8 px-2 py-0.5 text-xs font-medium text-[#2B4A6F]">
        AI Explanation
      </span>
    );
  }
  if (origin === "ai_practice" || origin === "ai_generated") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-[#2B4A6F]/25 bg-[#F2ECE2] px-2 py-0.5 text-xs font-medium text-[#2B4A6F]">
        AI-Generated Practice
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-[#E5DDD0] bg-[#F2ECE2] px-2 py-0.5 text-xs font-medium text-[#5F5A52]">
      {origin}
    </span>
  );
}

export function VerificationBadge({ status }: { status: string }) {
  if (status === "verified") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-[#3A6B4C]/12 px-2.5 py-0.5 text-xs font-medium text-[#3A6B4C]">
        Verified Textbook
      </span>
    );
  }
  if (status === "flagged") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-[#C83E2B]/12 px-2.5 py-0.5 text-xs font-medium text-[#C83E2B]">
        Flagged OCR
      </span>
    );
  }
  if (status === "needs_verification" || status === "ocr_extracted") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
        OCR · Needs Verification
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-[#F2ECE2] px-2.5 py-0.5 text-xs font-medium text-[#5F5A52]">
      TOC Indexed · Unprocessed
    </span>
  );
}
