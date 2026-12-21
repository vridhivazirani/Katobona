"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Bookmark, BookOpen, Clock, Flame, RotateCw, Sparkles, Target, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ErrorBanner, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function DashboardPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any>(null);
  const [bookmarks, setBookmarks] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setError(null);
    try {
      const [dashRes, bmRes] = await Promise.all([
        apiFetch("/dashboard"),
        apiFetch("/bookmarks"),
      ]);
      setData(dashRes);
      setBookmarks(bmRes.bookmarks || []);
    } catch (e: any) {
      setError(e.message || "Failed to load dashboard.");
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    load();
  }, [authLoading, user]);

  const removeBookmark = async (id: string) => {
    await apiFetch(`/bookmarks/${id}`, { method: "DELETE" });
    setBookmarks((prev) => prev.filter((b) => b.id !== id));
  };

  return (
    <AppShell>
      {error && <ErrorBanner message={error} onRetry={load} />}
      {!data && !error && <LoadingState message="Loading your study dashboard..." />}

      {data && (
        <div className="space-y-8">
          {/* Editorial Header + Continue Learning Hero */}
          <section className="paper-card p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-[#C83E2B]">
                <span>{data.current_level}</span>
                <span>·</span>
                <span className="jp-text">初級日本語 げんき I</span>
              </div>
              <h1 className="font-editorial text-3xl sm:text-4xl text-[#1C1B19]">
                Welcome back, {data.welcome_name}
              </h1>
              {data.current_lesson && (
                <p className="text-sm text-[#5F5A52]">
                  Current Focus: <strong className="text-[#1C1B19]">Lesson {data.current_lesson.lesson_number}: {data.current_lesson.title_en}</strong>
                  {data.current_lesson.title_jp ? <span className="jp-text ml-1.5 text-[#8B857B]">({data.current_lesson.title_jp})</span> : null}
                  {data.current_lesson.book_page_start ? ` · GENKI I pp.${data.current_lesson.book_page_start}–${data.current_lesson.book_page_end}` : ""}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3 shrink-0">
              {data.current_lesson && (
                <Link
                  href={`/library/${data.current_lesson.id}`}
                  className="btn-primary px-5 py-3 text-sm inline-flex items-center gap-2"
                >
                  Continue Learning
                  <ArrowRight className="h-4 w-4" />
                </Link>
              )}
              <Link href="/sensei" className="btn-secondary px-4 py-3 text-sm inline-flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#2B4A6F]" />
                Ask AI Sensei
              </Link>
            </div>
          </section>

          {/* Key Study Metrics */}
          <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="paper-card p-5">
              <div className="flex items-center justify-between text-xs text-[#5F5A52]">
                <span>Daily Goal Progress</span>
                <Target className="h-4 w-4 text-[#C83E2B]" />
              </div>
              <p className="mt-2 font-editorial text-2xl text-[#1C1B19]">
                {data.today_study_minutes} <span className="text-sm font-sans text-[#5F5A52]">/ {data.daily_goal_minutes}m</span>
              </p>
              <div className="mt-3 h-1.5 w-full rounded-full bg-[#F2ECE2] overflow-hidden">
                <div
                  className="h-full rounded-full bg-[#C83E2B] transition-all"
                  style={{ width: `${data.daily_progress_percent}%` }}
                />
              </div>
            </div>

            <div className="paper-card p-5">
              <div className="flex items-center justify-between text-xs text-[#5F5A52]">
                <span>Learning Streak</span>
                <Flame className="h-4 w-4 text-[#C83E2B]" />
              </div>
              <p className="mt-2 font-editorial text-2xl text-[#1C1B19]">
                {data.learning_streak_days} <span className="text-sm font-sans text-[#5F5A52]">days</span>
              </p>
              <p className="mt-2 text-xs text-[#5F5A52]">Total study: {data.total_study_minutes} mins</p>
            </div>

            <div className="paper-card p-5">
              <div className="flex items-center justify-between text-xs text-[#5F5A52]">
                <span>Curriculum Mastery</span>
                <BookOpen className="h-4 w-4 text-[#2B4A6F]" />
              </div>
              <p className="mt-2 font-editorial text-2xl text-[#1C1B19]">
                {data.vocabulary_learned} <span className="text-xs font-sans text-[#5F5A52]">vocab</span>
              </p>
              <p className="mt-2 text-xs text-[#5F5A52]">
                {data.grammar_studied} grammar · {data.kanji_learned} kanji
              </p>
            </div>

            <div className="paper-card p-5">
              <div className="flex items-center justify-between text-xs text-[#5F5A52]">
                <span>Upcoming Revisions</span>
                <RotateCw className="h-4 w-4 text-[#3A6B4C]" />
              </div>
              <p className="mt-2 font-editorial text-2xl text-[#1C1B19]">
                {data.due_revisions_count} <span className="text-sm font-sans text-[#5F5A52]">due</span>
              </p>
              <Link href="/revision" className="mt-2 inline-block text-xs font-medium text-[#C83E2B] hover:underline">
                {data.overdue_revisions_count > 0 ? `${data.overdue_revisions_count} overdue · Review now` : "Open Smart Revision →"}
              </Link>
            </div>
          </section>

          {/* Daily Study Plan + Insights */}
          <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 paper-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="font-editorial text-xl text-[#1C1B19]">Personalised Daily Study Plan</h2>
                  <p className="text-xs text-[#5F5A52] mt-0.5">Structured around your {data.daily_goal_minutes}-minute daily target</p>
                </div>
                <Link href="/planner" className="text-xs font-medium text-[#C83E2B] hover:underline">
                  Customise Plan
                </Link>
              </div>

              <div className="divide-y divide-[#EFE9DE]">
                {data.daily_plan_blocks.map((block: any) => (
                  <Link
                    key={block.key}
                    href={block.href}
                    className="py-3.5 flex items-center justify-between gap-4 hover:bg-[#FAF7F2] -mx-3 px-3 rounded-lg transition"
                  >
                    <div className="flex items-center gap-3.5">
                      <span className="inline-flex items-center justify-center rounded-md bg-[#F2ECE2] px-2.5 py-1 text-xs font-medium text-[#1C1B19] w-14">
                        {block.minutes}m
                      </span>
                      <div>
                        <p className="text-sm font-medium text-[#1C1B19]">{block.title}</p>
                        <p className="text-xs text-[#5F5A52]">{block.subtitle}</p>
                      </div>
                    </div>
                    <ArrowRight className="h-4 w-4 text-[#8B857B]" />
                  </Link>
                ))}
              </div>
            </div>

            <div className="space-y-6">
              {/* Recommended Next & Weak Topics */}
              <div className="paper-card p-6 space-y-4">
                <h2 className="font-editorial text-lg text-[#1C1B19]">Teacher Recommendations</h2>
                <ul className="space-y-2.5 text-sm text-[#46423C]">
                  {data.recommendations.map((rec: string, i: number) => (
                    <li key={i} className="flex items-start gap-2.5">
                      <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[#C83E2B] shrink-0" />
                      <span>{rec}</span>
                    </li>
                  ))}
                </ul>

                {data.weak_topics.length > 0 && (
                  <div className="pt-3 border-t border-[#EFE9DE]">
                    <p className="text-xs font-medium uppercase tracking-wider text-[#8B857B] mb-2">
                      Topics Needing Review
                    </p>
                    <div className="space-y-2">
                      {data.weak_topics.slice(0, 3).map((w: any, idx: number) => (
                        <div key={idx} className="flex items-center justify-between text-xs bg-[#FAF7F2] px-3 py-2 rounded-lg">
                          <span className="text-[#1C1B19] truncate pr-2">{w.topic}</span>
                          <span className="font-medium text-[#C83E2B] shrink-0">{w.accuracy_percent}%</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Saved Bookmarks */}
              <div className="paper-card p-6 space-y-3">
                <h2 className="font-editorial text-lg text-[#1C1B19] flex items-center gap-2">
                  <Bookmark className="h-4 w-4 text-[#C83E2B]" /> Saved Bookmarks
                </h2>
                {bookmarks.length === 0 ? (
                  <p className="text-xs text-[#5F5A52]">
                    Bookmark difficult vocabulary or grammar inside any GENKI lesson to keep quick notes here.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {bookmarks.slice(0, 6).map((b) => (
                      <div key={b.id} className="flex items-center justify-between text-xs gap-2 bg-[#FAF7F2] px-3 py-2 rounded-lg">
                        <div className="min-w-0">
                          <p className="jp-text text-[#1C1B19] truncate">{b.label}</p>
                          <p className="text-[10px] uppercase text-[#8B857B]">{b.item_type}</p>
                        </div>
                        <button
                          onClick={() => removeBookmark(b.id)}
                          className="text-[#8B857B] hover:text-[#C83E2B] shrink-0"
                          title="Remove bookmark"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Recent Study Activity */}
              <div className="paper-card p-6 space-y-3">
                <h2 className="font-editorial text-lg text-[#1C1B19]">Recent Activity</h2>
                {data.recent_sessions.length === 0 ? (
                  <p className="text-xs text-[#5F5A52]">
                    No sessions recorded yet. Open Lesson 1 or Vocabulary Studio to begin tracking your study time.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {data.recent_sessions.slice(0, 5).map((s: any) => (
                      <div key={s.id} className="flex items-center justify-between text-xs gap-2">
                        <div className="min-w-0">
                          <p className="text-[#1C1B19] truncate">{s.summary || s.activity_type}</p>
                          <p className="text-[#8B857B]">{new Date(s.started_at).toLocaleDateString()}</p>
                        </div>
                        <span className="inline-flex items-center gap-1 text-[#5F5A52] shrink-0">
                          <Clock className="h-3 w-3" /> {s.duration_minutes}m
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </section>
        </div>
      )}
    </AppShell>
  );
}
