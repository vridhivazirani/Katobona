"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Check, Clock, RotateCw, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SpeakButton } from "@/components/SpeakButton";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function RevisionPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any>(null);
  const [activeQueue, setActiveQueue] = useState<any[]>([]);
  const [revealed, setRevealed] = useState(false);
  const [confidence, setConfidence] = useState(4);
  const [startedAt, setStartedAt] = useState(Date.now());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch("/revisions");
      setData(res);
      setActiveQueue(res.due_today || []);
      setRevealed(false);
      setStartedAt(Date.now());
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

  const currentItem = activeQueue[0];

  const handleGrade = async (isCorrect: boolean) => {
    if (!currentItem) return;
    try {
      const res = await apiFetch("/revisions/submit", {
        method: "POST",
        body: JSON.stringify({
          review_id: currentItem.id,
          is_correct: isCorrect,
          response_time_ms: Math.min(120000, Date.now() - startedAt),
          confidence,
        }),
      });
      setNotice(
        `Scheduled "${currentItem.item_label}" next in ${res.interval_days} day(s) (Ease ${res.ease_factor}).`
      );
      setActiveQueue((prev) => prev.slice(1));
      setRevealed(false);
      setStartedAt(Date.now());
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Spaced Repetition Engine</p>
          <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
            Smart Revision <span className="jp-text text-xl text-[#8B857B] font-normal">ふくしゅう</span>
          </h1>
        </div>

        {error && <ErrorBanner message={error} onRetry={load} />}
        {notice && <SuccessBanner message={notice} />}
        {loading && <LoadingState message="Calculating your SRS revision queue..." />}

        {data && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
              {[
                { label: "Due Today", val: data.summary.due_today_count, accent: "text-[#C83E2B]" },
                { label: "Overdue", val: data.summary.overdue_count, accent: "text-[#A63121]" },
                { label: "Difficult", val: data.summary.difficult_count, accent: "text-amber-700" },
                { label: "Recently Mastered", val: data.summary.recently_mastered_count, accent: "text-[#3A6B4C]" },
                { label: "Reviewed This Week", val: data.summary.weekly_completed_count, accent: "text-[#2B4A6F]" },
              ].map((stat) => (
                <div key={stat.label} className="paper-card p-4">
                  <p className="text-xs text-[#5F5A52]">{stat.label}</p>
                  <p className={`font-editorial text-2xl mt-1 ${stat.accent}`}>{stat.val}</p>
                </div>
              ))}
            </div>

            {/* Active Review Card */}
            {currentItem ? (
              <div className="paper-card p-8 max-w-xl mx-auto text-center space-y-5">
                <div className="flex items-center justify-between text-xs text-[#8B857B]">
                  <span className="uppercase tracking-wider">{currentItem.item_type}</span>
                  <span>{activeQueue.length} remaining in queue</span>
                </div>
                <p className="jp-text text-4xl font-medium text-[#1C1B19] py-4">{currentItem.item_label}</p>
                <div className="flex justify-center">
                  <SpeakButton text={currentItem.item_label} />
                </div>

                {!revealed ? (
                  <button onClick={() => setRevealed(true)} className="btn-primary px-6 py-2.5 text-sm">
                    Show Answer
                  </button>
                ) : (
                  <div className="pt-4 border-t border-[#EFE9DE] space-y-4">
                    <p className="font-editorial text-xl text-[#1C1B19]">{currentItem.item_sublabel || "—"}</p>
                    <div className="flex items-center justify-center gap-2 text-xs text-[#5F5A52]">
                      <span>Confidence:</span>
                      {[1, 2, 3, 4, 5].map((c) => (
                        <button
                          key={c}
                          onClick={() => setConfidence(c)}
                          className={`h-7 w-7 rounded-md border text-xs ${
                            confidence === c ? "border-[#C83E2B] bg-[#C83E2B] text-white" : "border-[#E5DDD0]"
                          }`}
                        >
                          {c}
                        </button>
                      ))}
                    </div>
                    <div className="flex justify-center gap-3">
                      <button
                        onClick={() => handleGrade(false)}
                        className="btn-secondary px-5 py-2.5 text-xs text-[#C83E2B] inline-flex items-center gap-1"
                      >
                        <X className="h-4 w-4" /> Missed (Re-learn Soon)
                      </button>
                      <button
                        onClick={() => handleGrade(true)}
                        className="btn-primary px-5 py-2.5 text-xs inline-flex items-center gap-1"
                      >
                        <Check className="h-4 w-4" /> Recalled Correctly
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <EmptyState
                title="All caught up on revisions!"
                description={
                  data.summary.total_tracked === 0
                    ? "Study vocabulary, grammar, or kanji to start building your spaced-repetition schedule."
                    : `You have ${data.summary.total_tracked} items tracked. New reviews will unlock automatically as intervals mature.`
                }
                action={
                  <div className="flex flex-wrap items-center justify-center gap-2.5">
                    {data.upcoming?.length > 0 && (
                      <button
                        onClick={() => {
                          setActiveQueue(data.upcoming.slice(0, 10));
                          setRevealed(false);
                          setStartedAt(Date.now());
                        }}
                        className="btn-secondary px-4 py-2 text-xs"
                      >
                        Practice Upcoming Early ({Math.min(10, data.upcoming.length)})
                      </button>
                    )}
                    <Link href="/vocabulary" className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5">
                      <RotateCw className="h-3.5 w-3.5" /> Study More Vocabulary
                    </Link>
                  </div>
                }
              />
            )}

            {/* Upcoming & Difficult Lists */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="paper-card p-5 space-y-3">
                <h2 className="font-editorial text-lg text-[#1C1B19]">Difficult Concepts</h2>
                {data.difficult.length === 0 ? (
                  <p className="text-xs text-[#5F5A52]">No difficult concepts flagged yet.</p>
                ) : (
                  <div className="divide-y divide-[#EFE9DE]">
                    {data.difficult.map((d: any) => (
                      <div key={d.id} className="py-2.5 flex items-center justify-between text-xs">
                        <div>
                          <span className="jp-text font-medium text-[#1C1B19]">{d.item_label}</span>
                          <span className="text-[#8B857B] ml-2">({d.item_type})</span>
                        </div>
                        <span className="text-[#C83E2B]">{d.lapses} lapses</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="paper-card p-5 space-y-3">
                <h2 className="font-editorial text-lg text-[#1C1B19]">Upcoming Schedule</h2>
                {data.upcoming.length === 0 ? (
                  <p className="text-xs text-[#5F5A52]">No upcoming scheduled items yet.</p>
                ) : (
                  <div className="divide-y divide-[#EFE9DE]">
                    {data.upcoming.slice(0, 8).map((u: any) => (
                      <div key={u.id} className="py-2.5 flex items-center justify-between text-xs">
                        <span className="jp-text font-medium text-[#1C1B19]">{u.item_label}</span>
                        <span className="text-[#5F5A52] inline-flex items-center gap-1">
                          <Clock className="h-3 w-3" /> {new Date(u.next_review_at).toLocaleDateString()}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
