"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Check, Columns2, MessageCircle, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SourceBadge } from "@/components/SourceBadge";
import { SpeakButton } from "@/components/SpeakButton";
import { ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function GrammarPage() {
  const { user, loading: authLoading } = useAuth();
  const [grammarPoints, setGrammarPoints] = useState<any[]>([]);
  const [comparisons, setComparisons] = useState<any[]>([]);
  const [tab, setTab] = useState<"library" | "compare">("library");
  const [selectedCompId, setSelectedCompId] = useState("wa_vs_ga");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = search.trim() ? `?q=${encodeURIComponent(search.trim())}` : "";
      const res = await apiFetch(`/grammar${qs}`);
      setGrammarPoints(res.grammar_points || []);
      setComparisons(res.comparisons || []);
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

  const logGrammarPractice = async (id: string, isCorrect: boolean) => {
    try {
      const res = await apiFetch("/grammar/review", {
        method: "POST",
        body: JSON.stringify({ grammar_point_id: id, is_correct: isCorrect, confidence: isCorrect ? 4 : 2 }),
      });
      setNotice(`Grammar mastery updated (${res.mastery_score}%) and scheduled in Smart Revision.`);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const activeComparison = comparisons.find((c) => c.id === selectedCompId) || comparisons[0];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Structured Japanese Grammar</p>
            <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
              Grammar Library <span className="jp-text text-xl text-[#8B857B] font-normal">ぶんぽう</span>
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setTab("library")}
              className={`px-4 py-2 rounded-lg text-xs font-medium ${tab === "library" ? "bg-[#1C1B19] text-white" : "btn-secondary"}`}
            >
              Grammar Patterns ({grammarPoints.length})
            </button>
            <button
              onClick={() => setTab("compare")}
              className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 ${
                tab === "compare" ? "bg-[#1C1B19] text-white" : "btn-secondary"
              }`}
            >
              <Columns2 className="h-3.5 w-3.5" /> Interactive Comparisons
            </button>
          </div>
        </div>

        {error && <ErrorBanner message={error} onRetry={load} />}
        {notice && <SuccessBanner message={notice} />}
        {loading && <LoadingState message="Loading GENKI I grammar library..." />}

        {!loading && tab === "library" && (
          <>
            <div className="paper-card p-3.5 flex items-center gap-3">
              <Search className="h-4 w-4 text-[#8B857B]" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && load()}
                placeholder="Search grammar pattern, meaning, or particle..."
                className="flex-1 bg-transparent text-sm focus:outline-none"
              />
              <button onClick={load} className="btn-secondary px-3 py-1.5 text-xs">
                Search
              </button>
            </div>

            <div className="space-y-5">
              {grammarPoints.map((gp) => (
                <div key={gp.id} className="paper-card p-6 space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-semibold text-[#C83E2B]">
                          Lesson {gp.lesson_number} · #{gp.grammar_number}
                        </span>
                        <SourceBadge origin="textbook" pageLabel={gp.book_page_start} />
                        <span className="text-[11px] bg-[#F2ECE2] px-2 py-0.5 rounded text-[#5F5A52]">
                          Mastery: {gp.mastery.score}% ({gp.mastery.level})
                        </span>
                      </div>
                      <h2 className="jp-text font-editorial text-2xl text-[#1C1B19] mt-1">{gp.pattern}</h2>
                      <p className="text-sm text-[#5F5A52]">{gp.meaning}</p>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => logGrammarPractice(gp.id, true)}
                        className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 text-[#3A6B4C]"
                      >
                        <Check className="h-3.5 w-3.5" /> Understood
                      </button>
                      <button
                        onClick={() => logGrammarPractice(gp.id, false)}
                        className="btn-secondary px-3 py-1.5 text-xs text-[#C83E2B]"
                      >
                        Schedule Review
                      </button>
                      <Link
                        href={`/sensei?lessonId=${gp.lesson_id}&mode=explain&prompt=${encodeURIComponent(`Explain ${gp.pattern} in simple terms`)}`}
                        className="btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1"
                      >
                        <MessageCircle className="h-3.5 w-3.5" /> Ask Sensei
                      </Link>
                    </div>
                  </div>

                  {gp.formation && (
                    <div className="rounded-lg bg-[#FAF7F2] border border-[#E5DDD0] px-4 py-2.5 text-xs font-mono text-[#1C1B19]">
                      Formation: {gp.formation}
                    </div>
                  )}

                  <p className="text-sm text-[#46423C] leading-relaxed">{gp.usage_notes}</p>

                  {gp.ai_simplified_explanation && (
                    <div className="rounded-lg bg-[#2B4A6F]/5 border border-[#2B4A6F]/20 p-3.5 space-y-1">
                      <SourceBadge origin="ai_explanation" />
                      <p className="text-xs text-[#233954] leading-relaxed">{gp.ai_simplified_explanation}</p>
                    </div>
                  )}

                  {gp.textbook_examples?.length > 0 && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                      {gp.textbook_examples.map((ex: any, i: number) => (
                        <div key={i} className="rounded-lg bg-[#FAF7F2] p-3 flex items-center justify-between gap-2">
                          <div>
                            <p className="jp-text text-sm font-medium text-[#1C1B19]">{ex.jp}</p>
                            <p className="text-xs text-[#5F5A52]">{ex.en}</p>
                          </div>
                          <SpeakButton text={ex.jp} />
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </>
        )}

        {!loading && tab === "compare" && activeComparison && (
          <div className="space-y-5">
            <div className="flex flex-wrap gap-2">
              {comparisons.map((c) => (
                <button
                  key={c.id}
                  onClick={() => setSelectedCompId(c.id)}
                  className={`px-4 py-2 rounded-lg text-xs font-medium border jp-text ${
                    selectedCompId === c.id ? "border-[#C83E2B] bg-[#C83E2B]/10 text-[#A63121]" : "bg-white border-[#E5DDD0] text-[#1C1B19]"
                  }`}
                >
                  {c.title}
                </button>
              ))}
            </div>

            <div className="paper-card p-6 space-y-5">
              <div>
                <h2 className="jp-text font-editorial text-2xl text-[#1C1B19]">{activeComparison.title}</h2>
                <p className="text-sm text-[#46423C] mt-1">{activeComparison.summary}</p>
                <p className="text-xs text-[#2B4A6F] mt-2 bg-[#2B4A6F]/6 px-3 py-2 rounded-lg inline-block">
                  Attribution: {activeComparison.attribution}
                </p>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-[#E5DDD0]">
                      <th className="py-3 pr-4 text-xs uppercase tracking-wider text-[#8B857B] w-36">Aspect</th>
                      <th className="py-3 px-4 text-xs font-semibold text-[#C83E2B] bg-[#FAF7F2]">{activeComparison.left_pattern}</th>
                      <th className="py-3 px-4 text-xs font-semibold text-[#2B4A6F] bg-[#F5F7FA]">{activeComparison.right_pattern}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9DE]">
                    {activeComparison.rows.map((row: any, idx: number) => (
                      <tr key={idx}>
                        <td className="py-3.5 pr-4 font-medium text-xs text-[#1C1B19]">{row.aspect}</td>
                        <td className="py-3.5 px-4 text-xs text-[#46423C] jp-text bg-[#FAF7F2]/50">{row.left}</td>
                        <td className="py-3.5 px-4 text-xs text-[#46423C] jp-text bg-[#F5F7FA]/50">{row.right}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
