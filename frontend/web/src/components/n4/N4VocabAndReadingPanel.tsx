"use client";

import React, { useEffect, useState } from "react";
import { BookOpen, Check, Search, X } from "lucide-react";
import { SourceBadge } from "@/components/SourceBadge";
import { SpeakButton } from "@/components/SpeakButton";
import { apiFetch } from "@/lib/api";

export function N4VocabAndReadingPanel({ lessons }: { lessons: any[] }) {
  const [subTab, setSubTab] = useState<"vocab" | "reading">("vocab");
  const [lessonNum, setLessonNum] = useState<string>("13");
  const [search, setSearch] = useState("");
  const [vocab, setVocab] = useState<any[]>([]);
  const [drillMode, setDrillMode] = useState<"browse" | "match">("browse");
  const [matchSelectedJp, setMatchSelectedJp] = useState<string | null>(null);
  const [matchedIds, setMatchedIds] = useState<string[]>([]);
  const [readingData, setReadingData] = useState<any>(null);
  const [revealedReadingAnswers, setRevealedReadingAnswers] = useState<Record<number, boolean>>({});

  const loadVocab = async () => {
    const qs = new URLSearchParams();
    if (lessonNum) qs.set("lesson_number", lessonNum);
    if (search.trim()) qs.set("q", search.trim());
    const res = await apiFetch(`/n4-kanji/vocabulary?${qs.toString()}`);
    setVocab(res.vocabulary || []);
    setMatchedIds([]);
    setMatchSelectedJp(null);
  };

  const loadReading = async (lNum: number) => {
    const lesson = lessons.find((l) => l.lesson_number === lNum);
    if (!lesson) return;
    const res = await apiFetch(`/n4-kanji/lessons/${lesson.id}/reading`);
    setReadingData(res);
    setRevealedReadingAnswers({});
  };

  useEffect(() => {
    loadVocab();
  }, [lessonNum]);

  useEffect(() => {
    if (subTab === "reading" && lessons.length > 0) {
      loadReading(Number(lessonNum || 13));
    }
  }, [subTab, lessonNum, lessons.length]);

  const matchSet = vocab.slice(0, 6);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setSubTab("vocab")}
            className={`px-4 py-2 rounded-lg text-xs font-medium ${subTab === "vocab" ? "bg-[#1C1B19] text-white" : "btn-secondary"}`}
          >
            Kanji Vocabulary Builder ({vocab.length})
          </button>
          <button
            onClick={() => setSubTab("reading")}
            className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 ${
              subTab === "reading" ? "bg-[#1C1B19] text-white" : "btn-secondary"
            }`}
          >
            <BookOpen className="h-3.5 w-3.5" /> GENKI II Reading Passages &amp; Drills
          </button>
        </div>

        <select
          value={lessonNum}
          onChange={(e) => setLessonNum(e.target.value)}
          className="rounded-lg border border-[#E5DDD0] bg-white px-3 py-2 text-xs"
        >
          {subTab === "vocab" && <option value="">All GENKI II Lessons (13–23)</option>}
          {lessons.map((l) => (
            <option key={l.id} value={String(l.lesson_number)}>
              Lesson {l.lesson_number}: {l.title_en}
            </option>
          ))}
        </select>
      </div>

      {subTab === "vocab" && (
        <div className="space-y-4">
          <div className="paper-card p-3.5 flex flex-wrap items-center gap-3">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="h-4 w-4 text-[#8B857B] absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && loadVocab()}
                placeholder="Search GENKI II N4 vocabulary (kanji, hiragana, English)..."
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] pl-9 pr-3 py-2 text-xs"
              />
            </div>
            <button onClick={loadVocab} className="btn-secondary px-3 py-2 text-xs">Search</button>
            <button
              onClick={() => setDrillMode(drillMode === "browse" ? "match" : "browse")}
              className="btn-primary px-3.5 py-2 text-xs"
            >
              {drillMode === "browse" ? "Vocabulary Matching Drill" : "Back to List"}
            </button>
          </div>

          {drillMode === "match" ? (
            <div className="paper-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <p className="text-sm font-medium text-[#1C1B19]">
                  Match each Japanese kanji word with its English meaning ({matchedIds.length}/{matchSet.length})
                </p>
                <button onClick={() => { setMatchedIds([]); setMatchSelectedJp(null); }} className="text-xs text-[#C83E2B] hover:underline">
                  Reset
                </button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-2">
                  {matchSet.map((v) => {
                    const done = matchedIds.includes(v.id);
                    return (
                      <button
                        key={v.id}
                        disabled={done}
                        onClick={() => setMatchSelectedJp(v.id)}
                        className={`w-full p-3 rounded-lg border text-left jp-text text-sm transition ${
                          done
                            ? "bg-[#3A6B4C]/10 border-[#3A6B4C]/30 text-[#3A6B4C]"
                            : matchSelectedJp === v.id
                            ? "border-[#C83E2B] bg-[#C83E2B]/10"
                            : "border-[#E5DDD0] bg-white"
                        }`}
                      >
                        <span className="font-medium">{v.japanese_word}</span>{" "}
                        <span className="text-xs text-[#8B857B]">({v.hiragana_reading})</span>
                      </button>
                    );
                  })}
                </div>
                <div className="space-y-2">
                  {[...matchSet].reverse().map((v) => {
                    const done = matchedIds.includes(v.id);
                    return (
                      <button
                        key={`en-${v.id}`}
                        disabled={done || !matchSelectedJp}
                        onClick={() => {
                          if (matchSelectedJp === v.id) {
                            setMatchedIds((prev) => [...prev, v.id]);
                            setMatchSelectedJp(null);
                          } else {
                            setMatchSelectedJp(null);
                          }
                        }}
                        className={`w-full p-3 rounded-lg border text-left text-sm transition ${
                          done ? "bg-[#3A6B4C]/10 border-[#3A6B4C]/30 text-[#3A6B4C]" : "border-[#E5DDD0] bg-[#FAF7F2] hover:border-[#C83E2B]"
                        }`}
                      >
                        {v.english_meaning}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : (
            <div className="paper-card divide-y divide-[#EFE9DE]">
              {vocab.map((v) => (
                <div key={v.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="jp-text text-lg font-medium text-[#1C1B19]">{v.japanese_word}</span>
                      <span className="jp-text text-xs text-[#5F5A52]">({v.hiragana_reading})</span>
                      <span className="text-[11px] rounded bg-[#F2ECE2] px-2 py-0.5 text-[#1C1B19] jp-text">
                        Kanji: {v.kanji_character}
                      </span>
                      <SourceBadge origin={v.content_origin} pageLabel={`GENKI II ${v.book_page_label}`} />
                    </div>
                    <p className="text-sm text-[#46423C]">{v.english_meaning}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <SpeakButton text={v.hiragana_reading} />
                    <SpeakButton text={v.hiragana_reading} slow />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {subTab === "reading" && readingData && (
        <div className="space-y-5">
          <div className="paper-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EFE9DE] pb-3">
              <div>
                <p className="text-xs font-semibold text-[#C83E2B]">
                  GENKI II Lesson {readingData.lesson.lesson_number} · Book pp.{readingData.lesson.book_page_start}–{readingData.lesson.book_page_end}
                </p>
                <h2 className="font-editorial text-2xl text-[#1C1B19] mt-0.5">
                  {readingData.lesson.title_en}{" "}
                  <span className="jp-text text-lg text-[#5F5A52] font-normal">{readingData.lesson.title_jp}</span>
                </h2>
              </div>
              {readingData.lesson.reading_passage_jp && (
                <SpeakButton text={readingData.lesson.reading_passage_jp.slice(0, 350)} label="Listen to Excerpt" />
              )}
            </div>

            <div className="flex flex-wrap gap-1.5">
              {readingData.target_kanji.map((k: any) => (
                <span key={k.id} className="jp-text text-xs px-2.5 py-1 rounded-md bg-[#FAF7F2] border border-[#E5DDD0]">
                  <strong>{k.character}</strong> ({k.meaning_en})
                </span>
              ))}
            </div>

            {readingData.lesson.reading_passage_jp ? (
              <div className="rounded-xl bg-[#FAF7F2] border border-[#E5DDD0] p-5 jp-text text-sm leading-loose whitespace-pre-wrap text-[#1C1B19]">
                {readingData.lesson.reading_passage_jp}
              </div>
            ) : (
              <p className="text-xs text-[#5F5A52]">Reading passage OCR text unavailable for this lesson.</p>
            )}
          </div>

          {readingData.exercises?.map((ex: any) => (
            <div key={ex.id} className="paper-card p-6 space-y-4">
              <div>
                <SourceBadge origin="textbook" pageLabel={`GENKI II ${ex.book_page_label}`} />
                <h3 className="font-editorial text-xl text-[#1C1B19] mt-1.5">{ex.title}</h3>
                <p className="text-xs text-[#5F5A52]">{ex.instructions}</p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                {ex.questions.map((q: any, i: number) => {
                  const shown = !!revealedReadingAnswers[i];
                  return (
                    <button
                      key={i}
                      onClick={() => setRevealedReadingAnswers((p) => ({ ...p, [i]: !p[i] }))}
                      className="rounded-xl border border-[#E5DDD0] bg-[#FAF7F2] p-3.5 text-left hover:border-[#C83E2B] transition"
                    >
                      <p className="jp-text text-lg font-medium text-[#1C1B19]">{q.prompt_jp}</p>
                      <p className="text-xs mt-1 text-[#C83E2B]">
                        {shown ? `Reading: ${q.answer}` : "Tap to reveal reading"}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
