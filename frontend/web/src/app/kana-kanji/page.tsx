"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Check, Eraser, Info, Sparkles, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SourceBadge } from "@/components/SourceBadge";
import { SpeakButton } from "@/components/SpeakButton";
import { ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function KanaKanjiStudioPage() {
  const { user, loading: authLoading } = useAuth();
  const [scriptType, setScriptType] = useState<"hiragana" | "katakana" | "kanji">("kanji");
  const [chars, setChars] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [quizMode, setQuizMode] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Canvas writing practice pad
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const drawingRef = useRef(false);

  const load = async (stype: "hiragana" | "katakana" | "kanji") => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch(`/kanji-kana?script_type=${stype}`);
      const list = res.characters || [];
      setChars(list);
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

  const clearCanvas = () => {
    const c = canvasRef.current;
    if (!c) return;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, c.width, c.height);
  };

  const startDraw = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const c = canvasRef.current;
    if (!c) return;
    const rect = c.getBoundingClientRect();
    const ctx = c.getContext("2d");
    if (!ctx) return;
    drawingRef.current = true;
    ctx.strokeStyle = "#1C1B19";
    ctx.lineWidth = 4;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(e.clientX - rect.left, e.clientY - rect.top);
  };

  const moveDraw = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawingRef.current) return;
    const c = canvasRef.current;
    if (!c) return;
    const rect = c.getBoundingClientRect();
    const ctx = c.getContext("2d");
    if (!ctx) return;
    ctx.lineTo(e.clientX - rect.left, e.clientY - rect.top);
    ctx.stroke();
  };

  const endDraw = () => {
    drawingRef.current = false;
  };

  const submitMastery = async (practiceType: "recognition" | "writing", isCorrect: boolean) => {
    if (!selected) return;
    try {
      const res = await apiFetch("/kanji-kana/practice", {
        method: "POST",
        body: JSON.stringify({ kanji_id: selected.id, practice_type: practiceType, is_correct: isCorrect }),
      });
      setChars((prev) =>
        prev.map((ch) =>
          ch.id === selected.id
            ? {
                ...ch,
                mastery: {
                  ...ch.mastery,
                  recognition_mastery: res.recognition_mastery,
                  writing_mastery: res.writing_mastery,
                },
              }
            : ch
        )
      );
      setSelected((prev: any) =>
        prev
          ? {
              ...prev,
              mastery: {
                ...prev.mastery,
                recognition_mastery: res.recognition_mastery,
                writing_mastery: res.writing_mastery,
              },
            }
          : prev
      );
      setNotice(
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
            <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Japanese Writing Studio</p>
            <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
              Kanji &amp; Kana Studio <span className="jp-text text-xl text-[#8B857B] font-normal">かな・漢字</span>
            </h1>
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
          className="paper-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:border-[#C83E2B] transition group"
        >
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-md bg-[#C83E2B] px-2 py-0.5 text-[11px] font-semibold text-white">
                <Sparkles className="h-3 w-3" /> JLPT N4
              </span>
              <span className="text-xs font-medium text-[#5F5A52]">GENKI II Third Edition · Separate Course Progress</span>
            </div>
            <p className="font-editorial text-xl text-[#1C1B19] group-hover:text-[#C83E2B] transition">
              Open JLPT N4 Kanji Studio (172 Kanji · Lessons 13–23)
            </p>
            <p className="text-xs text-[#5F5A52]">
              Verified KanjiVG stroke animations, handwriting evaluation, 638 GENKI II vocabulary words, 7 quiz modes, Smart Revision &amp; AI Kanji Sensei.
            </p>
          </div>
          <span className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5 shrink-0">
            Enter N4 Studio <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </Link>

        {loading && <LoadingState message="Loading characters..." />}

        {!loading && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Character Grid */}
            <div className="lg:col-span-2 paper-card p-5 space-y-4">
              <div className="flex items-center justify-between">
                <p className="text-xs text-[#5F5A52]">
                  {chars.length} GENKI I verified {scriptType} characters
                </p>
                <button
                  onClick={() => setQuizMode(!quizMode)}
                  className="text-xs font-medium text-[#C83E2B] hover:underline"
                >
                  {quizMode ? "Exit Quick Quiz" : "Quick Recognition Quiz"}
                </button>
              </div>

              <div className="grid grid-cols-5 sm:grid-cols-8 gap-2.5">
                {chars.map((ch) => {
                  const active = selected?.id === ch.id;
                  return (
                    <button
                      key={ch.id}
                      onClick={() => {
                        setSelected(ch);
                        clearCanvas();
                      }}
                      className={`rounded-xl p-2.5 border text-center transition ${
                        active
                          ? "border-[#C83E2B] bg-[#C83E2B]/10"
                          : "border-[#E5DDD0] bg-[#FAF7F2]/60 hover:bg-[#F2ECE2]"
                      }`}
                    >
                      <p className="jp-text text-2xl text-[#1C1B19]">{ch.character}</p>
                      <p className="text-[10px] text-[#5F5A52] truncate mt-0.5">
                        {quizMode ? "?" : ch.romaji || ch.meaning}
                      </p>
                      <div className="mt-1.5 flex gap-0.5 justify-center">
                        <span className="h-1 w-4 rounded-full bg-[#E5DDD0] overflow-hidden">
                          <span className="block h-full bg-[#2B4A6F]" style={{ width: `${ch.mastery.recognition_mastery}%` }} />
                        </span>
                        <span className="h-1 w-4 rounded-full bg-[#E5DDD0] overflow-hidden">
                          <span className="block h-full bg-[#3A6B4C]" style={{ width: `${ch.mastery.writing_mastery}%` }} />
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Inspector + Writing Pad */}
            {selected && (
              <div className="paper-card p-5 space-y-4">
                <div className="flex items-start justify-between">
                  <div>
                    <SourceBadge origin="textbook" pageLabel={selected.book_page_label} />
                    <p className="jp-text text-6xl text-[#1C1B19] mt-2">{selected.character}</p>
                  </div>
                  <SpeakButton text={selected.character} />
                </div>

                <div className="space-y-1 text-sm">
                  <p className="font-medium text-[#1C1B19]">{selected.meaning}</p>
                  {selected.onyomi && <p className="text-xs text-[#5F5A52]">On-yomi: <span className="jp-text text-[#1C1B19]">{selected.onyomi}</span></p>}
                  {selected.kunyomi && <p className="text-xs text-[#5F5A52]">Kun-yomi: <span className="jp-text text-[#1C1B19]">{selected.kunyomi}</span></p>}
                  {selected.stroke_count && <p className="text-xs text-[#5F5A52]">Strokes (GENKI I): {selected.stroke_count}</p>}
                </div>

                {/* Honest Stroke-Order Notice */}
                <div className="rounded-lg bg-[#FAF7F2] border border-[#E5DDD0] p-3 flex items-start gap-2 text-[11px] text-[#5F5A52]">
                  <Info className="h-4 w-4 text-[#8B857B] shrink-0 mt-0.5" />
                  <span>
                    Animated stroke-order diagrams are omitted until a verified stroke SVG dataset (e.g., KanjiVG) is attached; inspect the GENKI I p.{selected.book_page_label} scan in GENKI Library for printed stroke order.
                  </span>
                </div>

                {/* Separate Recognition vs Writing Mastery */}
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-lg bg-[#FAF7F2] p-2.5">
                    <p className="text-[#5F5A52]">Recognition</p>
                    <p className="font-semibold text-[#2B4A6F] text-base">{selected.mastery.recognition_mastery}%</p>
                    <div className="flex gap-1.5 mt-2">
                      <button onClick={() => submitMastery("recognition", true)} className="btn-secondary px-2 py-1 text-[11px] text-[#3A6B4C] flex-1">
                        <Check className="h-3 w-3 inline" /> Know
                      </button>
                      <button onClick={() => submitMastery("recognition", false)} className="btn-secondary px-2 py-1 text-[11px] text-[#C83E2B] flex-1">
                        <X className="h-3 w-3 inline" /> Miss
                      </button>
                    </div>
                  </div>
                  <div className="rounded-lg bg-[#FAF7F2] p-2.5">
                    <p className="text-[#5F5A52]">Writing</p>
                    <p className="font-semibold text-[#3A6B4C] text-base">{selected.mastery.writing_mastery}%</p>
                    <div className="flex gap-1.5 mt-2">
                      <button onClick={() => submitMastery("writing", true)} className="btn-secondary px-2 py-1 text-[11px] text-[#3A6B4C] flex-1">
                        <Check className="h-3 w-3 inline" /> Drew
                      </button>
                      <button onClick={() => submitMastery("writing", false)} className="btn-secondary px-2 py-1 text-[11px] text-[#C83E2B] flex-1">
                        <X className="h-3 w-3 inline" /> Retry
                      </button>
                    </div>
                  </div>
                </div>

                {/* Writing Practice Canvas */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-[#1C1B19]">Writing Practice Pad</span>
                    <button onClick={clearCanvas} className="text-[#5F5A52] hover:text-[#1C1B19] inline-flex items-center gap-1">
                      <Eraser className="h-3.5 w-3.5" /> Clear
                    </button>
                  </div>
                  <div className="relative rounded-xl border border-dashed border-[#CBBFA9] bg-[#FAF7F2] overflow-hidden flex items-center justify-center">
                    <span className="pointer-events-none select-none jp-text text-[120px] text-[#1C1B19]/10 absolute">
                      {selected.character}
                    </span>
                    <canvas
                      ref={canvasRef}
                      width={260}
                      height={180}
                      onPointerDown={startDraw}
                      onPointerMove={moveDraw}
                      onPointerUp={endDraw}
                      onPointerLeave={endDraw}
                      className="touch-none cursor-crosshair relative z-10"
                    />
                  </div>
                </div>

                {selected.vocabulary_examples?.length > 0 && (
                  <div className="space-y-1.5 pt-2 border-t border-[#EFE9DE]">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-[#8B857B]">
                      GENKI Vocabulary Examples
                    </p>
                    {selected.vocabulary_examples.map((ex: any, i: number) => (
                      <div key={i} className="flex items-center justify-between text-xs">
                        <span>
                          <strong className="jp-text text-[#1C1B19]">{ex.word}</strong>{" "}
                          <span className="jp-text text-[#5F5A52]">({ex.reading})</span> — {ex.meaning}
                        </span>
                      </div>
                    ))}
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
