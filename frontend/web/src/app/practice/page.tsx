"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, FileWarning, RotateCcw, Upload, XCircle } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SourceBadge } from "@/components/SourceBadge";
import { SpeakButton } from "@/components/SpeakButton";
import { EmptyState, ErrorBanner, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

function PracticeCentreWorkspace() {
  const { user, loading: authLoading } = useAuth();
  const searchParams = useSearchParams();
  const initialExerciseId = searchParams.get("exerciseId") || "";

  const [exercises, setExercises] = useState<any[]>([]);
  const [workbookStatus, setWorkbookStatus] = useState<any>(null);
  const [activeEx, setActiveEx] = useState<any>(null);
  const [qIdx, setQIdx] = useState(0);
  const [answer, setAnswer] = useState("");
  const [selectedTileIndices, setSelectedTileIndices] = useState<number[]>([]);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [startedAt, setStartedAt] = useState(Date.now());

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch("/exercises");
      const list = res.exercises || [];
      setExercises(list);
      setWorkbookStatus(res.workbook_status);
      const picked = list.find((e: any) => e.id === initialExerciseId) || list[0] || null;
      setActiveEx(picked);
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

  const currentQ = activeEx?.questions?.[qIdx];

  const handleSubmit = async (submittedValue: string) => {
    if (!activeEx || !currentQ || !submittedValue.trim()) return;
    setError(null);
    try {
      const res = await apiFetch(`/exercises/${activeEx.id}/submit`, {
        method: "POST",
        body: JSON.stringify({
          question_id: currentQ.id,
          submitted_answer: submittedValue.trim(),
          response_time_ms: Math.min(300000, Date.now() - startedAt),
        }),
      });
      setResult(res);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const resetQuestion = (nextIndex: number) => {
    setQIdx(nextIndex);
    setAnswer("");
    setSelectedTileIndices([]);
    setResult(null);
    setStartedAt(Date.now());
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Interactive Assessment &amp; Drills</p>
          <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
            Practice Centre <span className="jp-text text-xl text-[#8B857B] font-normal">れんしゅう</span>
          </h1>
        </div>
      </div>

      {/* Honest Workbook Readiness Banner */}
      {workbookStatus && !workbookStatus.is_supplied && (
        <div className="rounded-xl border border-amber-300/70 bg-amber-50/70 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <FileWarning className="h-5 w-5 text-amber-700 shrink-0 mt-0.5" />
            <div className="text-xs text-amber-900">
              <p className="font-semibold">GENKI I Workbook Not Yet Supplied</p>
              <p className="mt-0.5">{workbookStatus.status_note} Textbook-linked and clearly labeled AI-generated practice sets are ready below.</p>
            </div>
          </div>
          <Link href="/admin/verification" className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5 shrink-0">
            <Upload className="h-3.5 w-3.5" /> Import Workbook PDF
          </Link>
        </div>
      )}

      {error && <ErrorBanner message={error} onRetry={load} />}
      {loading && <LoadingState message="Loading practice sets..." />}

      {!loading && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Exercise Set Selector */}
          <div className="space-y-3">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#8B857B]">Available Practice Sets</p>
            {exercises.map((ex) => (
              <button
                key={ex.id}
                onClick={() => {
                  setActiveEx(ex);
                  resetQuestion(0);
                }}
                className={`w-full text-left paper-card p-4 space-y-2 transition ${
                  activeEx?.id === ex.id ? "border-[#C83E2B] ring-1 ring-[#C83E2B]/30" : "hover:bg-[#FAF7F2]"
                }`}
              >
                <div className="flex flex-wrap items-center gap-1.5">
                  <SourceBadge origin={ex.source_origin} pageLabel={ex.book_page_label} />
                  {ex.is_assessment && <span className="text-[11px] font-medium text-[#C83E2B]">Assessment</span>}
                </div>
                <p className="font-editorial text-base text-[#1C1B19]">{ex.title}</p>
                <p className="text-xs text-[#5F5A52]">{ex.questions.length} questions · {ex.exercise_category}</p>
              </button>
            ))}
          </div>

          {/* Active Question Runner */}
          <div className="lg:col-span-2">
            {!activeEx || !currentQ ? (
              <EmptyState title="Select a practice set" description="Choose an exercise on the left to begin." />
            ) : (
              <div className="paper-card p-6 sm:p-8 space-y-6">
                <div className="flex items-center justify-between border-b border-[#EFE9DE] pb-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <SourceBadge origin={activeEx.source_origin} pageLabel={currentQ.book_page_label} />
                      <span className="text-xs text-[#8B857B] capitalize">{currentQ.question_type.replace("_", " ")}</span>
                    </div>
                    <h2 className="font-editorial text-xl text-[#1C1B19] mt-1">{activeEx.title}</h2>
                  </div>
                  <span className="text-xs font-medium text-[#5F5A52]">
                    Question {qIdx + 1} / {activeEx.questions.length}
                  </span>
                </div>

                <div className="space-y-3">
                  <p className="text-sm font-medium text-[#1C1B19]">{currentQ.prompt}</p>
                  {currentQ.prompt_jp && (
                    <div className="rounded-xl bg-[#FAF7F2] border border-[#E5DDD0] p-4 flex items-center justify-between gap-3">
                      <p className="jp-text text-xl text-[#1C1B19]">{currentQ.prompt_jp}</p>
                      <SpeakButton text={currentQ.prompt_jp} />
                    </div>
                  )}
                </div>

                {/* Sentence Rearrange */}
                {currentQ.question_type === "rearrange" ? (
                  <div className="space-y-4">
                    <div className="min-h-[52px] rounded-xl border border-dashed border-[#CBBFA9] bg-[#FAF7F2] p-3 flex flex-wrap gap-2 items-center">
                      {selectedTileIndices.length === 0 ? (
                        <span className="text-xs text-[#8B857B]">Click the Japanese tiles below in order...</span>
                      ) : (
                        selectedTileIndices.map((tileIdx, i) => (
                          <span key={i} className="jp-text rounded-lg bg-[#1C1B19] text-white px-3 py-1.5 text-sm">
                            {currentQ.options[tileIdx]}
                          </span>
                        ))
                      )}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {currentQ.options.map((tile: string, i: number) => (
                        <button
                          key={i}
                          disabled={!!result || selectedTileIndices.includes(i)}
                          onClick={() => setSelectedTileIndices((prev) => [...prev, i])}
                          className="btn-secondary jp-text px-4 py-2 text-sm disabled:opacity-40"
                        >
                          {tile}
                        </button>
                      ))}
                      <button
                        onClick={() => setSelectedTileIndices([])}
                        className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1 text-[#5F5A52]"
                      >
                        <RotateCcw className="h-3.5 w-3.5" /> Reset
                      </button>
                    </div>
                    <button
                      disabled={!!result || selectedTileIndices.length === 0}
                      onClick={() => handleSubmit(selectedTileIndices.map((i) => currentQ.options[i]).join(""))}
                      className="btn-primary px-5 py-2.5 text-sm"
                    >
                      Submit Sentence
                    </button>
                  </div>
                ) : currentQ.options?.length > 0 ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {currentQ.options.map((opt: string, i: number) => (
                      <button
                        key={i}
                        disabled={!!result}
                        onClick={() => {
                          setAnswer(opt);
                          handleSubmit(opt);
                        }}
                        className={`p-4 rounded-xl border text-left text-sm jp-text transition ${
                          answer === opt
                            ? "border-[#C83E2B] bg-[#C83E2B]/8 font-medium"
                            : "border-[#E5DDD0] bg-white hover:bg-[#FAF7F2]"
                        }`}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                ) : (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleSubmit(answer);
                    }}
                    className="space-y-3"
                  >
                    <input
                      type="text"
                      value={answer}
                      onChange={(e) => setAnswer(e.target.value)}
                      disabled={!!result}
                      placeholder="Type your Japanese answer..."
                      className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-4 py-3 text-sm jp-text"
                    />
                    <button type="submit" disabled={!!result || !answer.trim()} className="btn-primary px-5 py-2.5 text-sm">
                      Grade Answer
                    </button>
                  </form>
                )}

                {/* Instant Feedback */}
                {result && (
                  <div
                    className={`rounded-xl p-5 space-y-3 border ${
                      result.is_correct
                        ? "bg-[#3A6B4C]/10 border-[#3A6B4C]/30 text-[#274B35]"
                        : "bg-[#C83E2B]/8 border-[#C83E2B]/30 text-[#7A2014]"
                    }`}
                  >
                    <div className="flex items-center gap-2 font-semibold text-sm">
                      {result.is_correct ? <CheckCircle2 className="h-5 w-5" /> : <XCircle className="h-5 w-5" />}
                      <span>{result.is_correct ? "Correct!" : "Review This Concept"}</span>
                    </div>
                    <p className="text-xs leading-relaxed">{result.feedback}</p>
                    {result.concept_tag && (
                      <p className="text-[11px] opacity-80">Underlying Concept: {result.concept_tag}</p>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                      {!result.is_correct && result.similar_question && (
                        <button
                          onClick={() => {
                            const targetEx =
                              exercises.find((e) => e.id === result.similar_question.exercise_id) || activeEx;
                            if (targetEx.id !== activeEx.id) setActiveEx(targetEx);
                            const nextIdx = targetEx.questions.findIndex((q: any) => q.id === result.similar_question.id);
                            resetQuestion(nextIdx >= 0 ? nextIdx : (qIdx + 1) % targetEx.questions.length);
                          }}
                          className="btn-secondary px-3.5 py-1.5 text-xs"
                        >
                          Try a Similar Question
                        </button>
                      )}
                      <button
                        onClick={() => resetQuestion((qIdx + 1) % activeEx.questions.length)}
                        className="btn-primary px-4 py-1.5 text-xs ml-auto"
                      >
                        {qIdx + 1 < activeEx.questions.length ? "Next Question →" : "Restart Practice Set"}
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default function PracticeCentrePage() {
  return (
    <AppShell>
      <Suspense fallback={<LoadingState message="Loading Practice Centre..." />}>
        <PracticeCentreWorkspace />
      </Suspense>
    </AppShell>
  );
}
