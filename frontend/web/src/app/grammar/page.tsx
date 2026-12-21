"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BookOpen,
  Check,
  ChevronLeft,
  ChevronRight,
  Columns2,
  MessageCircle,
  RotateCcw,
  Search,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SourceBadge } from "@/components/SourceBadge";
import { SpeakButton } from "@/components/SpeakButton";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function GrammarPage() {
  const { user, loading: authLoading } = useAuth();
  const [grammarPoints, setGrammarPoints] = useState<any[]>([]);
  const [comparisons, setComparisons] = useState<any[]>([]);
  const [tab, setTab] = useState<"library" | "compare">("library");
  const [selectedLesson, setSelectedLesson] = useState<number | "all">("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedCompId, setSelectedCompId] = useState("wa_vs_ga");
  const [search, setSearch] = useState("");
  const [showRomaji, setShowRomaji] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch("/grammar");
      const pts = res.grammar_points || [];
      setGrammarPoints(pts);
      setComparisons(res.comparisons || []);
      if (pts.length > 0 && !selectedId) {
        setSelectedId(pts[0].id);
      }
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

  const lessonNumbers = useMemo(() => {
    const nums = new Set<number>();
    for (const gp of grammarPoints) {
      if (typeof gp.lesson_number === "number") nums.add(gp.lesson_number);
    }
    return Array.from(nums).sort((a, b) => a - b);
  }, [grammarPoints]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return grammarPoints.filter((gp) => {
      if (selectedLesson !== "all" && gp.lesson_number !== selectedLesson) return false;
      if (!q) return true;
      return (
        (gp.pattern || "").toLowerCase().includes(q) ||
        (gp.meaning || "").toLowerCase().includes(q) ||
        (gp.usage_notes || "").toLowerCase().includes(q) ||
        (gp.formation || "").toLowerCase().includes(q)
      );
    });
  }, [grammarPoints, selectedLesson, search]);

  useEffect(() => {
    if (filtered.length > 0 && (!selectedId || !filtered.some((g) => g.id === selectedId))) {
      setSelectedId(filtered[0].id);
    }
  }, [filtered, selectedId]);

  const groupedByLesson = useMemo(() => {
    const map = new Map<number, any[]>();
    for (const gp of filtered) {
      const n = gp.lesson_number ?? 0;
      if (!map.has(n)) map.set(n, []);
      map.get(n)!.push(gp);
    }
    return Array.from(map.entries()).sort((a, b) => a[0] - b[0]);
  }, [filtered]);

  const activeIdx = filtered.findIndex((g) => g.id === selectedId);
  const activeGrammar = activeIdx >= 0 ? filtered[activeIdx] : filtered[0] || null;
  const activeComparison = comparisons.find((c) => c.id === selectedCompId) || comparisons[0];

  const logGrammarPractice = async (id: string, isCorrect: boolean) => {
    try {
      const res = await apiFetch("/grammar/review", {
        method: "POST",
        body: JSON.stringify({ grammar_point_id: id, is_correct: isCorrect, confidence: isCorrect ? 4 : 2 }),
      });
      setGrammarPoints((prev) =>
        prev.map((g) =>
          g.id === id ? { ...g, mastery: { ...g.mastery, score: res.mastery_score, level: res.mastery_level } } : g
        )
      );
      setNotice(`Saved — mastery is now ${res.mastery_score}% (${res.mastery_level}) and scheduled in Smart Revision.`);
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <AppShell>
      <div className="space-y-5">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">
              GENKI I · Structured Grammar
            </p>
            <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
              Grammar Library <span className="jp-text text-xl text-[#8B857B] font-normal">ぶんぽう</span>
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setTab("library")}
              className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 ${
                tab === "library" ? "bg-[#1C1B19] text-white" : "btn-secondary"
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" /> Patterns ({grammarPoints.length})
            </button>
            <button
              onClick={() => setTab("compare")}
              className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 ${
                tab === "compare" ? "bg-[#1C1B19] text-white" : "btn-secondary"
              }`}
            >
              <Columns2 className="h-3.5 w-3.5" /> Comparisons
            </button>
          </div>
        </div>

        {error && <ErrorBanner message={error} onRetry={load} />}
        {notice && <SuccessBanner message={notice} />}
        {loading && <LoadingState message="Loading GENKI I grammar library..." />}

        {!loading && tab === "library" && (
          <div className="space-y-4">
            {/* Clean Filter Bar */}
            <div className="paper-card p-3.5 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center gap-3">
                <div className="flex-1 flex items-center gap-2.5 rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3 py-2">
                  <Search className="h-4 w-4 text-[#8B857B]" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Filter by pattern, particle (は, に, て), or English meaning..."
                    className="flex-1 bg-transparent text-sm focus:outline-none"
                  />
                  {search && (
                    <button onClick={() => setSearch("")} className="text-xs text-[#8B857B] hover:text-[#1C1B19]">
                      Clear
                    </button>
                  )}
                </div>
                <label className="inline-flex items-center gap-2 text-xs text-[#5F5A52] cursor-pointer select-none px-1">
                  <input
                    type="checkbox"
                    checked={showRomaji}
                    onChange={(e) => setShowRomaji(e.target.checked)}
                    className="accent-[#C83E2B]"
                  />
                  Show Romaji
                </label>
              </div>

              {/* Lesson Pills */}
              <div className="flex flex-wrap gap-1.5">
                <button
                  onClick={() => setSelectedLesson("all")}
                  className={`px-3 py-1 rounded-full text-xs font-medium transition ${
                    selectedLesson === "all"
                      ? "bg-[#1C1B19] text-white"
                      : "bg-[#F2ECE2] text-[#5F5A52] hover:bg-[#E5DDD0]"
                  }`}
                >
                  All Lessons ({grammarPoints.length})
                </button>
                {lessonNumbers.map((num) => (
                  <button
                    key={num}
                    onClick={() => setSelectedLesson(num)}
                    className={`px-3 py-1 rounded-full text-xs font-medium transition ${
                      selectedLesson === num
                        ? "bg-[#C83E2B] text-white"
                        : "bg-[#F2ECE2] text-[#5F5A52] hover:bg-[#E5DDD0]"
                    }`}
                  >
                    L{num}
                  </button>
                ))}
              </div>
            </div>

            {filtered.length === 0 ? (
              <EmptyState
                title="No matching grammar points"
                description="Try clearing your search or selecting another GENKI I lesson."
              />
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
                {/* Left Rail: Clean Grouped Pattern Index */}
                <aside className="lg:col-span-4 paper-card p-3 max-h-[680px] overflow-y-auto space-y-4">
                  {groupedByLesson.map(([lessonNum, items]) => (
                    <div key={lessonNum} className="space-y-1">
                      <p className="px-2.5 pt-1 text-[11px] font-semibold uppercase tracking-wider text-[#8B857B]">
                        Lesson {lessonNum} · {items.length} {items.length === 1 ? "point" : "points"}
                      </p>
                      <div className="space-y-1">
                        {items.map((gp) => {
                          const isActive = activeGrammar?.id === gp.id;
                          return (
                            <button
                              key={gp.id}
                              onClick={() => setSelectedId(gp.id)}
                              className={`w-full text-left rounded-xl px-3 py-2.5 transition border ${
                                isActive
                                  ? "bg-[#C83E2B]/8 border-[#C83E2B]/50"
                                  : "bg-transparent border-transparent hover:bg-[#FAF7F2]"
                              }`}
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="jp-text text-sm font-semibold text-[#1C1B19] line-clamp-1">
                                  {gp.grammar_number ? `${gp.grammar_number}. ` : ""}
                                  {gp.pattern}
                                </span>
                                <span
                                  className={`text-[10px] font-medium px-1.5 py-0.5 rounded shrink-0 ${
                                    gp.mastery.score >= 70
                                      ? "bg-[#3A6B4C]/12 text-[#3A6B4C]"
                                      : gp.mastery.score > 0
                                      ? "bg-amber-500/15 text-amber-800"
                                      : "bg-[#EFE9DE] text-[#8B857B]"
                                  }`}
                                >
                                  {gp.mastery.score}%
                                </span>
                              </div>
                              <p className="text-xs text-[#5F5A52] line-clamp-1 mt-0.5">{gp.meaning}</p>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </aside>

                {/* Right Pane: Spacious Focused Grammar Reader */}
                {activeGrammar && (
                  <article className="lg:col-span-8 paper-card p-6 sm:p-7 space-y-6">
                    {/* Top Metadata + Actions */}
                    <div className="space-y-4 pb-5 border-b border-[#EFE9DE]">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="inline-flex items-center rounded-md bg-[#C83E2B]/10 px-2.5 py-1 text-xs font-semibold text-[#A63121]">
                            Lesson {activeGrammar.lesson_number} · Grammar #{activeGrammar.grammar_number}
                          </span>
                          <SourceBadge origin="textbook" pageLabel={activeGrammar.book_page_start} />
                          <span className="text-xs text-[#5F5A52]">
                            Mastery: <strong className="text-[#1C1B19]">{activeGrammar.mastery.score}%</strong>{" "}
                            ({activeGrammar.mastery.level})
                          </span>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            onClick={() => logGrammarPractice(activeGrammar.id, true)}
                            className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5 text-[#3A6B4C]"
                          >
                            <Check className="h-3.5 w-3.5" /> Understood
                          </button>
                          <button
                            onClick={() => logGrammarPractice(activeGrammar.id, false)}
                            className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5 text-[#C83E2B]"
                          >
                            <RotateCcw className="h-3.5 w-3.5" /> Review
                          </button>
                          <Link
                            href={`/sensei?lessonId=${activeGrammar.lesson_id}&mode=explain&prompt=${encodeURIComponent(
                              `Explain ${activeGrammar.pattern} in simple terms`
                            )}`}
                            className="btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
                          >
                            <MessageCircle className="h-3.5 w-3.5" /> Ask Sensei
                          </Link>
                        </div>
                      </div>

                      <div>
                        <h2 className="jp-text font-editorial text-2xl sm:text-3xl text-[#1C1B19]">
                          {activeGrammar.pattern}
                        </h2>
                        <p className="text-sm text-[#5F5A52] mt-1">{activeGrammar.meaning}</p>
                      </div>

                      {activeGrammar.formation && (
                        <div className="rounded-xl bg-[#FAF7F2] border border-[#E5DDD0] px-4 py-3">
                          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#8B857B] mb-1">
                            Formation
                          </p>
                          <p className="jp-text text-sm font-medium text-[#1C1B19]">{activeGrammar.formation}</p>
                        </div>
                      )}
                    </div>

                    {/* Textbook Explanation */}
                    <section className="space-y-2">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-[#8B857B]">
                        GENKI I Explanation
                      </h3>
                      <p className="text-sm text-[#36332E] leading-7">{activeGrammar.usage_notes}</p>
                    </section>

                    {/* AI Simplified Note */}
                    {activeGrammar.ai_simplified_explanation && (
                      <section className="rounded-xl bg-[#2B4A6F]/5 border border-[#2B4A6F]/15 p-4 space-y-1.5">
                        <div className="flex items-center gap-2">
                          <Sparkles className="h-3.5 w-3.5 text-[#2B4A6F]" />
                          <SourceBadge origin="ai_explanation" />
                        </div>
                        <p className="text-xs text-[#233954] leading-6">
                          {activeGrammar.ai_simplified_explanation.replace(/^\[AI Explanation\]\s*/i, "")}
                        </p>
                      </section>
                    )}

                    {/* Textbook Example Sentences */}
                    {activeGrammar.textbook_examples?.length > 0 && (
                      <section className="space-y-2.5">
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-[#8B857B]">
                          Textbook Examples ({activeGrammar.textbook_examples.length})
                        </h3>
                        <div className="space-y-2">
                          {activeGrammar.textbook_examples.map((ex: any, i: number) => (
                            <div
                              key={i}
                              className="rounded-xl bg-[#FAF7F2] border border-[#EFE9DE] px-4 py-3 flex items-center justify-between gap-3"
                            >
                              <div className="space-y-0.5">
                                <p className="jp-text text-base font-medium text-[#1C1B19]">{ex.jp}</p>
                                {ex.reading && (
                                  <p className="jp-text text-xs text-[#8B857B]">{ex.reading}</p>
                                )}
                                {showRomaji && ex.romaji && (
                                  <p className="text-xs text-[#8B857B] italic">{ex.romaji}</p>
                                )}
                                <p className="text-xs text-[#46423C] pt-0.5">{ex.en}</p>
                              </div>
                              <SpeakButton text={ex.jp} />
                            </div>
                          ))}
                        </div>
                      </section>
                    )}

                    {/* Common Mistakes */}
                    {(() => {
                      const raw = activeGrammar.common_mistakes;
                      const list = Array.isArray(raw)
                        ? raw
                        : typeof raw === "string" && raw.trim()
                        ? [{ explanation: raw }]
                        : [];
                      if (list.length === 0) return null;
                      return (
                        <section className="space-y-2">
                          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#C83E2B] inline-flex items-center gap-1.5">
                            <AlertTriangle className="h-3.5 w-3.5" /> Common Mistakes
                          </h3>
                          <div className="space-y-2">
                            {list.map((cm: any, i: number) =>
                              typeof cm === "string" ? (
                                <div key={i} className="rounded-xl bg-[#C83E2B]/5 border border-[#C83E2B]/15 p-3.5 text-xs text-[#46423C]">
                                  {cm}
                                </div>
                              ) : (
                                <div key={i} className="rounded-xl bg-[#C83E2B]/5 border border-[#C83E2B]/15 p-3.5 text-xs space-y-1">
                                  {(cm.mistake || cm.correction) && (
                                    <p className="jp-text">
                                      {cm.mistake && <span className="line-through text-[#A63121] mr-2">{cm.mistake}</span>}
                                      {cm.correction && <span className="font-semibold text-[#3A6B4C]">→ {cm.correction}</span>}
                                    </p>
                                  )}
                                  {cm.explanation && <p className="text-[#46423C]">{cm.explanation}</p>}
                                </div>
                              )
                            )}
                          </div>
                        </section>
                      );
                    })()}

                    {/* Prev / Next Navigation */}
                    <div className="flex items-center justify-between pt-4 border-t border-[#EFE9DE]">
                      <button
                        disabled={activeIdx <= 0}
                        onClick={() => activeIdx > 0 && setSelectedId(filtered[activeIdx - 1].id)}
                        className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 disabled:opacity-40"
                      >
                        <ChevronLeft className="h-3.5 w-3.5" /> Previous
                      </button>
                      <span className="text-xs text-[#8B857B]">
                        {activeIdx + 1} / {filtered.length}
                      </span>
                      <button
                        disabled={activeIdx < 0 || activeIdx >= filtered.length - 1}
                        onClick={() => activeIdx < filtered.length - 1 && setSelectedId(filtered[activeIdx + 1].id)}
                        className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 disabled:opacity-40"
                      >
                        Next <ChevronRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </article>
                )}
              </div>
            )}
          </div>
        )}

        {!loading && tab === "compare" && activeComparison && (
          <div className="space-y-5">
            <div className="flex flex-wrap gap-2">
              {comparisons.map((c) => (
                <button
                  key={c.id}
                  onClick={() => setSelectedCompId(c.id)}
                  className={`px-4 py-2 rounded-lg text-xs font-medium border jp-text ${
                    selectedCompId === c.id
                      ? "border-[#C83E2B] bg-[#C83E2B]/10 text-[#A63121]"
                      : "bg-white border-[#E5DDD0] text-[#1C1B19]"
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
                      <th className="py-3 px-4 text-xs font-semibold text-[#C83E2B] bg-[#FAF7F2]">
                        {activeComparison.left_pattern}
                      </th>
                      <th className="py-3 px-4 text-xs font-semibold text-[#2B4A6F] bg-[#F5F7FA]">
                        {activeComparison.right_pattern}
                      </th>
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
