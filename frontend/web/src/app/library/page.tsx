"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, BookOpen, FileCheck2, Lock, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { VerificationBadge } from "@/components/SourceBadge";
import { ErrorBanner, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function GenkiLibraryPage() {
  const { user, loading: authLoading } = useAuth();
  const [textbooks, setTextbooks] = useState<any[]>([]);
  const [lessons, setLessons] = useState<any[]>([]);
  const [track, setTrack] = useState<"conversation_grammar" | "reading_writing">("conversation_grammar");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [tbRes, lesRes] = await Promise.all([
        apiFetch("/library/textbooks"),
        apiFetch("/library/lessons"),
      ]);
      setTextbooks(tbRes.textbooks || []);
      setLessons(lesRes.lessons || []);
    } catch (e: any) {
      setError(e.message || "Failed to load GENKI library.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    load();
  }, [authLoading, user]);

  const filtered = lessons.filter((l) => l.track === track);
  const tb = textbooks[0];

  return (
    <AppShell>
      <div className="space-y-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Curriculum Foundation</p>
            <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">GENKI I Library</h1>
            <p className="text-sm text-[#5F5A52] mt-1">
              Indexed directly from your supplied GENKI I Third Edition PDF. Unverified lessons are clearly labeled and never fabricated.
            </p>
          </div>
          <Link href="/admin/verification" className="btn-secondary px-4 py-2 text-xs inline-flex items-center gap-2 shrink-0">
            <FileCheck2 className="h-4 w-4 text-[#C83E2B]" />
            OCR Verification Workbench
          </Link>
        </div>

        {error && <ErrorBanner message={error} onRetry={load} />}
        {loading && <LoadingState message="Loading GENKI I curriculum..." />}

        {!loading && tb && (
          <>
            {/* Volume Cards: Supplied Textbook + Unsupplied Workbook Architecture */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {tb.volumes.map((vol: any) => (
                <div key={vol.id} className="paper-card p-5 flex flex-col justify-between gap-4">
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium uppercase tracking-wider text-[#8B857B]">
                        Volume {vol.volume_number} · {vol.volume_type}
                      </span>
                      {vol.is_supplied ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-[#3A6B4C]/12 px-2.5 py-0.5 text-xs font-medium text-[#3A6B4C]">
                          <Lock className="h-3 w-3" /> Private Copy Indexed
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                          Awaiting Source PDF
                        </span>
                      )}
                    </div>
                    <h2 className="font-editorial text-xl text-[#1C1B19]">{vol.title}</h2>
                    <p className="text-xs text-[#5F5A52]">{vol.status_note}</p>
                  </div>

                  {vol.is_supplied ? (
                    <div className="flex flex-wrap items-center gap-3 text-xs text-[#5F5A52] pt-3 border-t border-[#EFE9DE]">
                      <span>{vol.files?.[0]?.page_count || 392} PDF pages</span>
                      <span>·</span>
                      <span>{vol.lesson_count} TOC lessons</span>
                      <span>·</span>
                      <span className="text-[#3A6B4C] font-medium">{vol.verified_lesson_count} verified</span>
                    </div>
                  ) : (
                    <div className="pt-3 border-t border-[#EFE9DE] flex items-center justify-between">
                      <span className="text-xs text-[#5F5A52]">Workbook exercises are not fabricated.</span>
                      <Link
                        href="/admin/verification"
                        className="text-xs font-medium text-[#C83E2B] inline-flex items-center gap-1 hover:underline"
                      >
                        <Upload className="h-3.5 w-3.5" /> Import Workbook PDF
                      </Link>
                    </div>
                  )}
                </div>
              ))}
            </div>

            {/* Track Switcher */}
            <div className="flex items-center gap-2 border-b border-[#E5DDD0] pb-3">
              <button
                onClick={() => setTrack("conversation_grammar")}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
                  track === "conversation_grammar"
                    ? "bg-[#1C1B19] text-white"
                    : "text-[#5F5A52] hover:bg-[#F2ECE2]"
                }`}
              >
                Conversation &amp; Grammar <span className="jp-text text-xs opacity-75 ml-1">会話・文法編</span>
              </button>
              <button
                onClick={() => setTrack("reading_writing")}
                className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
                  track === "reading_writing"
                    ? "bg-[#1C1B19] text-white"
                    : "text-[#5F5A52] hover:bg-[#F2ECE2]"
                }`}
              >
                Reading &amp; Writing <span className="jp-text text-xs opacity-75 ml-1">読み書き編</span>
              </button>
            </div>

            {/* Lesson Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filtered.map((lesson) => (
                <Link
                  key={lesson.id}
                  href={`/library/${lesson.id}`}
                  className="paper-card p-5 hover:border-[#C83E2B]/50 transition group flex flex-col justify-between gap-4"
                >
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-[#C83E2B]">
                        {lesson.lesson_number === 0 ? "Introduction" : `Lesson ${lesson.lesson_number}`}
                        {lesson.book_page_start ? ` · Book pp.${lesson.book_page_start}–${lesson.book_page_end}` : ""}
                      </span>
                      <VerificationBadge status={lesson.verification_status} />
                    </div>
                    <div>
                      <h3 className="font-editorial text-xl text-[#1C1B19] group-hover:text-[#C83E2B] transition">
                        {lesson.title_en}
                      </h3>
                      {lesson.title_jp && (
                        <p className="jp-text text-sm text-[#5F5A52] mt-0.5">{lesson.title_jp}</p>
                      )}
                    </div>
                    {lesson.overview ? (
                      <p className="text-xs text-[#5F5A52] line-clamp-2">{lesson.overview}</p>
                    ) : (
                      <p className="text-xs text-[#8B857B] italic">
                        PDF pp.{lesson.pdf_page_start}–{lesson.pdf_page_end} indexed from TOC. Run OCR &amp; verify in Admin Workbench to unlock full structured content.
                      </p>
                    )}
                  </div>

                  <div className="space-y-2.5 pt-3 border-t border-[#EFE9DE]">
                    <div className="flex items-center justify-between text-xs text-[#5F5A52]">
                      <span>
                        {lesson.counts.vocabulary} vocab · {lesson.counts.grammar} grammar · {lesson.counts.verified_pages}/{lesson.counts.total_pages} pages verified
                      </span>
                      <ArrowRight className="h-4 w-4 text-[#8B857B] group-hover:text-[#C83E2B]" />
                    </div>
                    <div className="grid grid-cols-2 gap-3 text-[11px]">
                      <div>
                        <div className="flex justify-between text-[#5F5A52] mb-1">
                          <span>Completion</span>
                          <span>{lesson.progress.completion_percent}%</span>
                        </div>
                        <div className="h-1.5 rounded-full bg-[#F2ECE2] overflow-hidden">
                          <div className="h-full bg-[#1C1B19]" style={{ width: `${lesson.progress.completion_percent}%` }} />
                        </div>
                      </div>
                      <div>
                        <div className="flex justify-between text-[#5F5A52] mb-1">
                          <span>Mastery</span>
                          <span>{lesson.progress.mastery_score}%</span>
                        </div>
                        <div className="h-1.5 rounded-full bg-[#F2ECE2] overflow-hidden">
                          <div className="h-full bg-[#3A6B4C]" style={{ width: `${lesson.progress.mastery_score}%` }} />
                        </div>
                      </div>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
