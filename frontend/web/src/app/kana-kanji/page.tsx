"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, Check, Search, Sparkles, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SourceBadge } from "@/components/SourceBadge";
import { SpeakButton } from "@/components/SpeakButton";
import { ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { StrokeAnimatorCanvas } from "@/components/n4/StrokeAnimatorCanvas";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function KanaKanjiStudioPage() {
  const { user, loading: authLoading } = useAuth();
  const [scriptType, setScriptType] = useState<"hiragana" | "katakana" | "kanji">("kanji");
  const [chars, setChars] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [lessonFilter, setLessonFilter] = useState<number | "all">("all");
  const [search, setSearch] = useState("");
  const [quizMode, setQuizMode] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = async (stype: "hiragana" | "katakana" | "kanji") => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch(`/kanji-kana?script_type=${stype}`);
      const list = res.characters || [];
      setChars(list);
      setLessonFilter("all");
      setSearch("");
      setSelected(list[0] || null);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    load(scriptType);
  }, [scriptType, authLoading, user]);

  const lessonNumbers = useMemo(() => {
    const set = new Set<number>();
    for (const c of chars) {
      if (typeof c.lesson_number === "number") set.add(c.lesson_number);
    }
    return Array.from(set).sort((a, b) => a - b);
  }, [chars]);

  const filteredChars = useMemo(() => {
    const q = search.trim().toLowerCase();
    return chars.filter((c) => {
      if (scriptType === "kanji" && lessonFilter !== "all" && c.lesson_number !== lessonFilter) {
        return false;
      }
      if (!q) return true;
      return (
        (c.character || "").includes(q) ||
        (c.meaning || "").toLowerCase().includes(q) ||
        (c.onyomi || "").toLowerCase().includes(q) ||
        (c.kunyomi || "").toLowerCase().includes(q) ||
        (c.romaji || "").toLowerCase().includes(q)
      );
    });
  }, [chars, scriptType, lessonFilter, search]);

  useEffect(() => {
    if (filteredChars.length > 0 && (!selected || !filteredChars.some((c) => c.id === selected.id))) {
      setSelected(filteredChars[0]);
    }
  }, [filteredChars, selected]);

  const syncMasteryState = (kanjiId: string, recognition: number, writing: number, msg: string) => {
    setChars((prev) =>
      prev.map((ch) =>
        ch.id === kanjiId
          ? {
              ...ch,
              mastery: {
                ...ch.mastery,
                recognition_mastery: recognition,
                writing_mastery: writing,
              },
            }
          : ch
      )
    );
    setSelected((prev: any) =>
      prev && prev.id === kanjiId
        ? {
            ...prev,
            mastery: {
              ...prev.mastery,
              recognition_mastery: recognition,
              writing_mastery: writing,
            },
          }
        : prev
    );
    setNotice(msg);
  };

  const submitMastery = async (practiceType: "recognition" | "writing", isCorrect: boolean) => {
    if (!selected) return;
    try {
      const res = await apiFetch("/kanji-kana/practice", {
        method: "POST",
        body: JSON.stringify({ kanji_id: selected.id, practice_type: practiceType, is_correct: isCorrect }),
      });
      syncMasteryState(
        selected.id,
        res.recognition_mastery,
        res.writing_mastery,
        `Saved ${practiceType} practice for 「${selected.character}」 — Recognition: ${res.recognition_mastery}% · Writing: ${res.writing_mastery}%`
      );
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">
              GENKI I · N5 Writing Studio
            </p>
            <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
              Kanji &amp; Kana Studio <span className="jp-text text-xl text-[#8B857B] font-normal">かな・漢字</span>
            </h1>
            <p className="text-xs text-[#5F5A52] mt-1">
              145 GENKI I Kanji, 46 Hiragana &amp; 46 Katakana — with verified KanjiVG stroke animations &amp; handwriting evaluation.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {(["hiragana", "katakana", "kanji"] as const).map((st) => (
              <button
                key={st}
                onClick={() => {
                  setScriptType(st);
                  setQuizMode(false);
                }}
                className={`px-4 py-2 rounded-lg text-xs font-medium capitalize ${
                  scriptType === st ? "bg-[#1C1B19] text-white" : "btn-secondary"
                }`}
              >
                {st}
              </button>
            ))}
          </div>
        </div>

        {error && <ErrorBanner message={error} />}
        {notice && <SuccessBanner message={notice} />}

        {/* Independent JLPT N4 Kanji Studio Integration Card */}
        <Link
          href="/kana-kanji/n4"
          className="paper-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:border-[#C83E2B] transition group"
        >
          <div className="space-y-0.5">
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-md bg-[#C83E2B] px-2 py-0.5 text-[11px] font-semibold text-white">
                <Sparkles className="h-3 w-3" /> JLPT N4
              </span>
              <span className="text-xs font-medium text-[#5F5A52]">GENKI II Third Edition · Separate Course Progress</span>
            </div>
            <p className="font-editorial text-lg text-[#1C1B19] group-hover:text-[#C83E2B] transition">
              Open JLPT N4 Kanji Studio (172 Kanji · Lessons 13–23)
            </p>
          </div>
          <span className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5 shrink-0">
            Enter N4 Studio <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </Link>

        {loading && <LoadingState message="Loading GENKI I characters and verified stroke data..." />}

        {!loading && (
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
            {/* Left: Filterable Character Selector */}
            <div className="xl:col-span-5 paper-card p-4 space-y-3.5">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-medium text-[#5F5A52]">
                  {filteredChars.length} of {chars.length} {scriptType}
                </p>
                <button
                  onClick={() => setQuizMode(!quizMode)}
                  className="text-xs font-medium text-[#C83E2B] hover:underline"
                >
                  {quizMode ? "Show Meanings" : "Hide Meanings (Quiz)"}
                </button>
              </div>

              <div className="flex items-center gap-2 rounded-lg border border-[#E5DDD0] bg-[#FAF7F2]/60 px-3 py-2">
                <Search className="h-3.5 w-3.5 text-[#8B857B]" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder={`Filter ${scriptType} by character, reading, or meaning...`}
                  className="flex-1 bg-transparent text-xs focus:outline-none"
                />
              </div>

              {scriptType === "kanji" && lessonNumbers.length > 1 && (
                <div className="flex flex-wrap gap-1.5">
                  <button
                    onClick={() => setLessonFilter("all")}
                    className={`px-2.5 py-1 rounded-md text-[11px] font-medium transition ${
                      lessonFilter === "all"
                        ? "bg-[#1C1B19] text-white"
                        : "bg-[#F2ECE2] text-[#5F5A52] hover:bg-[#E5DDD0]"
                    }`}
                  >
                    All
                  </button>
                  {lessonNumbers.map((num) => (
                    <button
                      key={num}
                      onClick={() => setLessonFilter(num)}
                      className={`px-2.5 py-1 rounded-md text-[11px] font-medium transition ${
                        lessonFilter === num
                          ? "bg-[#C83E2B] text-white"
                          : "bg-[#F2ECE2] text-[#5F5A52] hover:bg-[#E5DDD0]"
                      }`}
                    >
                      L{num}
                    </button>
                  ))}
                </div>
              )}

              <div className="grid grid-cols-5 sm:grid-cols-6 gap-2 max-h-[560px] overflow-y-auto pr-1">
                {filteredChars.map((ch) => {
                  const active = selected?.id === ch.id;
                  return (
                    <button
                      key={ch.id}
                      onClick={() => setSelected(ch)}
                      className={`rounded-xl p-2 border text-center transition ${
                        active
                          ? "border-[#C83E2B] bg-[#C83E2B]/10 shadow-xs"
                          : "border-[#E5DDD0] bg-[#FAF7F2]/60 hover:bg-[#F2ECE2]"
                      }`}
                    >
                      <p className="jp-text text-2xl text-[#1C1B19]">{ch.character}</p>
                      <p className="text-[10px] text-[#5F5A52] truncate mt-0.5">
                        {quizMode ? "?" : ch.romaji || ch.meaning}
                      </p>
                      <div className="mt-1 flex gap-0.5 justify-center">
                        <span className="h-1 w-4 rounded-full bg-[#E5DDD0] overflow-hidden">
                          <span
                            className="block h-full bg-[#2B4A6F]"
                            style={{ width: `${ch.mastery.recognition_mastery}%` }}
                          />
                        </span>
                        <span className="h-1 w-4 rounded-full bg-[#E5DDD0] overflow-hidden">
                          <span
                            className="block h-full bg-[#3A6B4C]"
                            style={{ width: `${ch.mastery.writing_mastery}%` }}
                          />
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Right: Focused Character Card + Verified Stroke Order & Drawing Evaluation */}
            {selected && (
              <div className="xl:col-span-7 paper-card p-6 space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-[#EFE9DE]">
                  <div className="flex items-center gap-4">
                    <div className="h-20 w-20 rounded-2xl bg-[#FAF7F2] border border-[#E5DDD0] flex items-center justify-center">
                      <span className="jp-text text-5xl text-[#1C1B19]">{selected.character}</span>
                    </div>
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        {selected.lesson_number && (
                          <span className="text-xs font-semibold text-[#C83E2B]">
                            R&amp;W Lesson {selected.lesson_number}
                          </span>
                        )}
                        <SourceBadge origin="textbook" pageLabel={selected.book_page_label} />
                        {selected.stroke_count && (
                          <span className="text-[11px] bg-[#F2ECE2] px-2 py-0.5 rounded text-[#5F5A52]">
                            {selected.stroke_count} strokes
                          </span>
                        )}
                      </div>
                      <p className="font-editorial text-2xl text-[#1C1B19]">{selected.meaning}</p>
                      <div className="flex flex-wrap gap-3 text-xs text-[#5F5A52]">
                        {selected.onyomi && (
                          <span>
                            On: <strong className="jp-text text-[#1C1B19]">{selected.onyomi}</strong>
                          </span>
                        )}
                        {selected.kunyomi && (
                          <span>
                            Kun: <strong className="jp-text text-[#1C1B19]">{selected.kunyomi}</strong>
                          </span>
                        )}
                        {selected.romaji && (
                          <span>
                            Romaji: <strong className="text-[#1C1B19]">{selected.romaji}</strong>
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  <SpeakButton text={selected.character} />
                </div>

                {/* Separate Recognition vs Writing Mastery */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-[#FAF7F2] border border-[#EFE9DE] p-3 flex items-center justify-between gap-3">
                    <div>
                      <p className="text-[#5F5A52]">Recognition Mastery</p>
                      <p className="font-semibold text-[#2B4A6F] text-lg">{selected.mastery.recognition_mastery}%</p>
                    </div>
                    <div className="flex gap-1.5">
                      <button
                        onClick={() => submitMastery("recognition", true)}
                        className="btn-secondary px-2.5 py-1.5 text-[11px] text-[#3A6B4C]"
                      >
                        <Check className="h-3 w-3 inline" /> Know
                      </button>
                      <button
                        onClick={() => submitMastery("recognition", false)}
                        className="btn-secondary px-2.5 py-1.5 text-[11px] text-[#C83E2B]"
                      >
                        <X className="h-3 w-3 inline" /> Miss
                      </button>
                    </div>
                  </div>
                  <div className="rounded-xl bg-[#FAF7F2] border border-[#EFE9DE] p-3 flex items-center justify-between gap-3">
                    <div>
                      <p className="text-[#5F5A52]">Writing Mastery</p>
                      <p className="font-semibold text-[#3A6B4C] text-lg">{selected.mastery.writing_mastery}%</p>
                    </div>
                    <span className="text-[11px] text-[#8B857B]">Updated via stroke check below</span>
                  </div>
                </div>

                {/* Verified KanjiVG Stroke Order Animation + Interactive Drawing Canvas */}
                <StrokeAnimatorCanvas
                  kanjiId={selected.id}
                  character={selected.character}
                  strokeData={selected.stroke_data || null}
                  evaluateEndpoint="/kanji-kana/writing/evaluate"
                  onEvaluated={(res) => {
                    syncMasteryState(
                      selected.id,
                      res.recognition_mastery ?? selected.mastery.recognition_mastery,
                      res.writing_mastery ?? res.writing_score ?? selected.mastery.writing_mastery,
                      res.feedback || `Writing evaluated for 「${selected.character}」.`
                    );
                  }}
                />

                {selected.vocabulary_examples?.length > 0 && (
                  <div className="space-y-2 pt-3 border-t border-[#EFE9DE]">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-[#8B857B]">
                      GENKI I Vocabulary Examples
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {selected.vocabulary_examples.map((ex: any, i: number) => (
                        <div
                          key={i}
                          className="rounded-lg bg-[#FAF7F2] border border-[#EFE9DE] px-3 py-2 flex items-center justify-between gap-2 text-xs"
                        >
                          <div>
                            <strong className="jp-text text-sm text-[#1C1B19]">{ex.word}</strong>{" "}
                            <span className="jp-text text-[#5F5A52]">({ex.reading})</span>
                            <p className="text-[#5F5A52]">{ex.meaning}</p>
                          </div>
                          <SpeakButton text={ex.word} />
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
