"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { VerificationBadge } from "@/components/SourceBadge";
import { ErrorBanner, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function AnalyticsPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await apiFetch("/analytics"));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    load();
  }, [authLoading, user]);

  const maxMinutes = data
    ? Math.max(10, ...data.daily_study_chart.map((d: any) => d.minutes))
    : 10;

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Performance Analytics</p>
          <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">Progress &amp; Mastery</h1>
          <p className="text-sm text-[#5F5A52] mt-1">
            All metrics and recommendations are computed directly from your recorded practice and review history.
          </p>
        </div>

        {error && <ErrorBanner message={error} onRetry={load} />}
        {loading && <LoadingState message="Computing learning analytics..." />}

        {data && (
          <>
            {/* Top Skill Metrics */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { label: "Curriculum Progress", val: `${data.overall_curriculum_progress}%`, sub: `${data.completed_lessons}/${data.total_lessons} lessons completed` },
                { label: "Vocabulary Recall", val: data.vocabulary_recall_rate != null ? `${data.vocabulary_recall_rate}%` : "No data yet", sub: `${data.vocabulary_learned} words learned` },
                { label: "Grammar Accuracy", val: data.grammar_accuracy != null ? `${data.grammar_accuracy}%` : "No data yet", sub: `${data.grammar_studied} grammar points studied` },
                { label: "Kanji Recognition / Writing", val: data.kanji_recognition_rate != null ? `${data.kanji_recognition_rate}% / ${data.kanji_writing_rate ?? 0}%` : "No data yet", sub: `${data.kanji_learned} characters learned` },
              ].map((card) => (
                <div key={card.label} className="paper-card p-5">
                  <p className="text-xs text-[#5F5A52]">{card.label}</p>
                  <p className="font-editorial text-2xl text-[#1C1B19] mt-1">{card.val}</p>
                  <p className="text-xs text-[#8B857B] mt-1">{card.sub}</p>
                </div>
              ))}
            </div>

            {/* 7-Day Study Time Chart + Recommendations */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 paper-card p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-editorial text-xl text-[#1C1B19]">7-Day Study Consistency</h2>
                  <span className="text-xs text-[#5F5A52]">
                    {data.week_study_minutes} mins this week · {data.learning_streak_days}-day streak
                  </span>
                </div>

                <div className="h-44 flex items-end justify-between gap-3 pt-4">
                  {data.daily_study_chart.map((d: any) => {
                    const hPct = Math.max(4, Math.round((d.minutes / maxMinutes) * 100));
                    return (
                      <div key={d.date} className="flex-1 flex flex-col items-center gap-2">
                        <span className="text-[11px] text-[#5F5A52]">{d.minutes}m</span>
                        <div className="w-full max-w-[44px] h-28 bg-[#FAF7F2] rounded-t-lg flex items-end overflow-hidden border border-[#E5DDD0]">
                          <div
                            className="w-full bg-[#C83E2B] rounded-t-md transition-all"
                            style={{ height: `${hPct}%` }}
                          />
                        </div>
                        <span className="text-[10px] text-[#8B857B]">{d.date.slice(5)}</span>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="paper-card p-6 space-y-4">
                <h2 className="font-editorial text-xl text-[#1C1B19]">Actionable Recommendations</h2>
                <ul className="space-y-3 text-sm text-[#46423C]">
                  {data.recommendations.map((r: string, i: number) => (
                    <li key={i} className="flex items-start gap-2.5">
                      <span className="mt-1.5 h-2 w-2 rounded-full bg-[#C83E2B] shrink-0" />
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
                <div className="pt-3 border-t border-[#EFE9DE] text-xs text-[#5F5A52] space-y-1">
                  <p>Reading accuracy: {data.reading_performance != null ? `${data.reading_performance}%` : "No attempts yet"}</p>
                  <p>Listening accuracy: {data.listening_performance != null ? `${data.listening_performance}%` : "No attempts yet"}</p>
                  <p>Speaking sessions logged: {data.speaking_sessions_count}</p>
                </div>
              </div>
            </div>

            {/* Lesson Mastery Breakdown */}
            <div className="paper-card p-6 space-y-4">
              <h2 className="font-editorial text-xl text-[#1C1B19]">GENKI I Lesson Completion vs Mastery</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-[#E5DDD0] text-[#8B857B] uppercase tracking-wider">
                      <th className="py-2.5 pr-4">Lesson</th>
                      <th className="py-2.5 px-3">Source Status</th>
                      <th className="py-2.5 px-3">Completion</th>
                      <th className="py-2.5 px-3">Mastery</th>
                      <th className="py-2.5 pl-3">State</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9DE]">
                    {data.lesson_breakdown.map((l: any) => (
                      <tr key={l.lesson_id}>
                        <td className="py-3 pr-4 font-medium text-[#1C1B19]">
                          {l.lesson_number === 0 ? "Greetings" : `Lesson ${l.lesson_number}: ${l.title_en}`}
                        </td>
                        <td className="py-3 px-3"><VerificationBadge status={l.verification_status} /></td>
                        <td className="py-3 px-3">{l.completion_percent}%</td>
                        <td className="py-3 px-3 font-medium text-[#3A6B4C]">{l.mastery_score}%</td>
                        <td className="py-3 pl-3 capitalize text-[#5F5A52]">{l.status.replace("_", " ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
