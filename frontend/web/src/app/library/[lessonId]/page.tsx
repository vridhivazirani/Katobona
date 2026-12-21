"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Bookmark,
  CheckCircle2,
  Circle,
  Eye,
  MessageCircle,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SourceBadge, VerificationBadge } from "@/components/SourceBadge";
import { SpeakButton } from "@/components/SpeakButton";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch, fetchAuthorizedImageBlobUrl } from "@/lib/api";

const LESSON_TABS = [
  { key: "overview", label: "1. Overview & Objectives" },
  { key: "dialogue", label: "2. Dialogue" },
  { key: "vocabulary", label: "3. Vocabulary" },
  { key: "grammar", label: "4. Grammar" },
  { key: "kanji", label: "5. Kana & Kanji" },
  { key: "notes", label: "6. Expression Notes" },
  { key: "practice", label: "7. Practice & Assessment" },
  { key: "pages", label: "8. Textbook Pages" },
];

export default function LessonEnginePage() {
  const params = useParams();
  const lessonId = String(params.lessonId);
  const { user, loading: authLoading } = useAuth();

  const [data, setData] = useState<any>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [showRomaji, setShowRomaji] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pagePreviewUrl, setPagePreviewUrl] = useState<string | null>(null);
  const [selectedPdfPage, setSelectedPdfPage] = useState<number | null>(null);

  useEffect(() => {
    if (user?.preferences) {
      setShowRomaji(Boolean(user.preferences.show_romaji));
    }
  }, [user]);

  useEffect(() => {
    return () => {
      if (pagePreviewUrl) URL.revokeObjectURL(pagePreviewUrl);
    };
  }, [pagePreviewUrl]);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch(`/library/lessons/${lessonId}`);
      setData(res);
      if (res.lesson?.track === "reading_writing" && res.kanji?.length > 0) {
        setActiveTab("kanji");
      }
    } catch (e: any) {
      setError(e.message || "Failed to load lesson.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    load();
  }, [lessonId, authLoading, user]);

  const toggleSectionComplete = async (sectionKey: string) => {
    if (!data) return;
    const isDone = (data.progress.completed_sections || []).includes(sectionKey);
    try {
      const res = await apiFetch(`/lessons/${lessonId}/progress`, {
        method: "POST",
        body: JSON.stringify({ section_key: sectionKey, completed: !isDone }),
      });
      setData((prev: any) => ({ ...prev, progress: { ...prev.progress, ...res } }));
      setNotice(!isDone ? `Marked '${sectionKey}' complete. Remember: mastery grows through practice & recall.` : `Unmarked '${sectionKey}'.`);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const addBookmark = async (itemType: string, itemId: string, label: string) => {
    try {
      await apiFetch("/bookmarks", {
        method: "POST",
        body: JSON.stringify({ item_type: itemType, item_id: itemId, label }),
      });
      setNotice(`Bookmarked "${label}".`);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const openPageImage = async (pageId: string, pdfNum: number) => {
    setSelectedPdfPage(pdfNum);
    setPagePreviewUrl(null);
    try {
      const url = await fetchAuthorizedImageBlobUrl(`/library/pages/${pageId}/image`);
      setPagePreviewUrl(url);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const completedSet = new Set<string>(data?.progress?.completed_sections || []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-4">
          <Link href="/library" className="inline-flex items-center gap-1.5 text-xs font-medium text-[#5F5A52] hover:text-[#1C1B19]">
            <ArrowLeft className="h-4 w-4" /> Back to GENKI Library
          </Link>
          <label className="inline-flex items-center gap-2 text-xs text-[#5F5A52] cursor-pointer">
            <input
              type="checkbox"
              checked={showRomaji}
              onChange={(e) => setShowRomaji(e.target.checked)}
              className="accent-[#C83E2B]"
            />
            Show Romaji
          </label>
        </div>

        {error && <ErrorBanner message={error} onRetry={load} />}
        {notice && <SuccessBanner message={notice} />}
        {loading && <LoadingState message="Loading interactive lesson..." />}

        {data && (
          <>
            {/* Lesson Header */}
            <section className="paper-card p-6 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wider text-[#C83E2B]">
                      {data.lesson.lesson_number === 0 ? "Introduction" : `GENKI I · Lesson ${data.lesson.lesson_number}`}
                    </span>
                    {data.lesson.book_page_start && (
                      <SourceBadge origin="textbook" pageLabel={`${data.lesson.book_page_start}–${data.lesson.book_page_end}`} />
                    )}
                    <VerificationBadge status={data.lesson.verification_status} />
                  </div>
                  <h1 className="font-editorial text-3xl text-[#1C1B19] mt-2">
                    {data.lesson.title_en}
                    {data.lesson.title_jp && (
                      <span className="jp-text text-xl text-[#5F5A52] ml-3 font-normal">{data.lesson.title_jp}</span>
                    )}
                  </h1>
                </div>

                <Link
                  href={`/sensei?lessonId=${lessonId}&prompt=${encodeURIComponent(`Explain key concepts from GENKI I Lesson ${data.lesson.lesson_number}: ${data.lesson.title_en}`)}`}
                  className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-2"
                >
                  <Sparkles className="h-3.5 w-3.5" /> Ask AI Sensei About This Lesson
                </Link>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-3 border-t border-[#EFE9DE]">
                <div>
                  <div className="flex justify-between text-xs text-[#5F5A52] mb-1">
                    <span>Lesson Completion (Sections Read)</span>
                    <span className="font-medium text-[#1C1B19]">{data.progress.completion_percent}%</span>
                  </div>
                  <div className="h-2 rounded-full bg-[#F2ECE2] overflow-hidden">
                    <div className="h-full bg-[#1C1B19]" style={{ width: `${data.progress.completion_percent}%` }} />
                  </div>
                </div>
                <div>
                  <div className="flex justify-between text-xs text-[#5F5A52] mb-1">
                    <span>Verified Mastery (Practice &amp; Recall)</span>
                    <span className="font-medium text-[#3A6B4C]">{data.progress.mastery_score}%</span>
                  </div>
                  <div className="h-2 rounded-full bg-[#F2ECE2] overflow-hidden">
                    <div className="h-full bg-[#3A6B4C]" style={{ width: `${data.progress.mastery_score}%` }} />
                  </div>
                </div>
              </div>
            </section>

            {/* Step Tabs */}
            <div className="flex items-center gap-2 overflow-x-auto pb-2">
              {LESSON_TABS.map((tab) => {
                const done = completedSet.has(tab.key);
                const active = activeTab === tab.key;
                return (
                  <button
                    key={tab.key}
                    onClick={() => setActiveTab(tab.key)}
                    className={`shrink-0 inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium border transition ${
                      active
                        ? "bg-[#1C1B19] text-white border-[#1C1B19]"
                        : "bg-white text-[#46423C] border-[#E5DDD0] hover:bg-[#F2ECE2]"
                    }`}
                  >
                    {done && <CheckCircle2 className={`h-3.5 w-3.5 ${active ? "text-[#E7A295]" : "text-[#3A6B4C]"}`} />}
                    {tab.label}
                  </button>
                );
              })}
            </div>

            {/* Section Completion Bar */}
            <div className="flex items-center justify-between bg-[#F2ECE2]/70 rounded-xl px-4 py-3 border border-[#E5DDD0]">
              <p className="text-xs text-[#46423C]">
                Current Section: <strong className="capitalize">{activeTab}</strong>
              </p>
              <button
                onClick={() => toggleSectionComplete(activeTab)}
                className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
              >
                {completedSet.has(activeTab) ? (
                  <>
                    <CheckCircle2 className="h-3.5 w-3.5 text-[#3A6B4C]" /> Marked Complete
                  </>
                ) : (
                  <>
                    <Circle className="h-3.5 w-3.5 text-[#8B857B]" /> Mark Section Complete
                  </>
                )}
              </button>
            </div>

            {/* TAB 1: OVERVIEW */}
            {activeTab === "overview" && (
              <div className="paper-card p-6 space-y-5">
                {data.lesson.verification_status !== "verified" && (
                  <div className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900">
                    This lesson&apos;s PDF pages (PDF pp.{data.lesson.pdf_page_start}–{data.lesson.pdf_page_end}) are indexed from the GENKI I Table of Contents, but have not yet been visually verified. Open the{" "}
                    <Link href="/admin/verification" className="underline font-medium">
                      OCR Verification Workbench
                    </Link>{" "}
                    to run OCR and verify pages before publishing structured textbook records.
                  </div>
                )}
                <div>
                  <h2 className="font-editorial text-xl text-[#1C1B19]">Lesson Overview</h2>
                  <p className="mt-2 text-sm text-[#46423C] leading-relaxed">
                    {data.lesson.overview || "Structured overview pending OCR verification of this chapter."}
                  </p>
                </div>

                {data.lesson.learning_objectives?.length > 0 && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#8B857B] mb-2.5">
                      In This Lesson, We Will
                    </h3>
                    <ul className="space-y-2">
                      {data.lesson.learning_objectives.map((obj: string, i: number) => (
                        <li key={i} className="flex items-start gap-2.5 text-sm text-[#1C1B19]">
                          <span className="mt-1.5 h-2 w-2 rounded-full bg-[#C83E2B] shrink-0" />
                          <span>{obj}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}

            {/* TAB 2: DIALOGUE */}
            {activeTab === "dialogue" && (
              <div className="space-y-5">
                {data.dialogues.length === 0 ? (
                  <EmptyState
                    title="No verified dialogues yet for this lesson"
                    description="Verify this lesson's dialogue pages in the OCR Verification Workbench to display authoritative GENKI dialogues."
                  />
                ) : (
                  data.dialogues.map((dlg: any) => (
                    <div key={dlg.id} className="paper-card p-6 space-y-4">
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EFE9DE] pb-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-xs font-semibold text-[#C83E2B]">Dialogue {dlg.part_label}</span>
                            <SourceBadge origin="textbook" pageLabel={dlg.book_page_label} />
                            {dlg.audio_track_ref && (
                              <span className="text-[11px] text-[#8B857B]">Audio ref: {dlg.audio_track_ref}</span>
                            )}
                          </div>
                          <h3 className="font-editorial text-xl text-[#1C1B19] mt-1">{dlg.title}</h3>
                          {dlg.context_en && <p className="text-xs text-[#5F5A52] mt-1">{dlg.context_en}</p>}
                        </div>
                      </div>

                      <div className="space-y-3">
                        {dlg.lines.map((line: any, idx: number) => (
                          <div key={idx} className="rounded-lg bg-[#FAF7F2] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                            <div className="space-y-1">
                              <div className="flex items-center gap-2">
                                <span className="jp-text text-xs font-semibold text-[#C83E2B]">{line.speaker}</span>
                                <span className="text-xs text-[#8B857B]">({line.speaker_en})</span>
                              </div>
                              <p className="jp-text text-base font-medium text-[#1C1B19]">{line.jp}</p>
                              {showRomaji && line.romaji && (
                                <p className="text-xs text-[#5F5A52] italic">{line.romaji}</p>
                              )}
                              <p className="text-sm text-[#46423C]">{line.en}</p>
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              <SpeakButton text={line.jp} />
                              <SpeakButton text={line.jp} slow />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {/* TAB 3: VOCABULARY */}
            {activeTab === "vocabulary" && (
              <div className="space-y-4">
                {data.vocabulary.length === 0 ? (
                  <EmptyState title="No verified vocabulary yet" description="Verify vocabulary pages for this lesson first." />
                ) : (
                  <div className="paper-card overflow-hidden">
                    <div className="p-4 border-b border-[#EFE9DE] flex items-center justify-between">
                      <p className="text-xs text-[#5F5A52]">{data.vocabulary.length} verified GENKI I words</p>
                      <Link href={`/vocabulary?lessonId=${lessonId}`} className="text-xs font-medium text-[#C83E2B] hover:underline">
                        Open in Vocabulary Practice Studio →
                      </Link>
                    </div>
                    <div className="divide-y divide-[#EFE9DE]">
                      {data.vocabulary.map((v: any) => (
                        <div key={v.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="jp-text text-lg font-medium text-[#1C1B19]">{v.japanese_word}</span>
                              {v.kanji_form && <span className="jp-text text-sm text-[#5F5A52]">({v.kanji_form})</span>}
                              {showRomaji && v.romaji && <span className="text-xs text-[#8B857B]">{v.romaji}</span>}
                              <SourceBadge origin="textbook" pageLabel={v.book_page_label} />
                              {v.category && (
                                <span className="text-[11px] bg-[#F2ECE2] px-2 py-0.5 rounded text-[#5F5A52]">{v.category}</span>
                              )}
                            </div>
                            <p className="text-sm text-[#46423C]">{v.english_meaning}</p>
                            {v.example_sentence_jp && (
                              <p className="text-xs text-[#5F5A52] mt-1">
                                <span className="jp-text text-[#1C1B19]">{v.example_sentence_jp}</span> — {v.example_sentence_en}
                              </p>
                            )}
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <SpeakButton text={v.kana_reading || v.japanese_word} />
                            <button
                              onClick={() => addBookmark("vocabulary", v.id, `${v.japanese_word} (${v.english_meaning})`)}
                              className="btn-secondary p-1.5"
                              title="Bookmark word"
                            >
                              <Bookmark className="h-3.5 w-3.5 text-[#5F5A52]" />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* TAB 4: GRAMMAR */}
            {activeTab === "grammar" && (
              <div className="space-y-5">
                {data.grammar_points.length === 0 ? (
                  <EmptyState title="No verified grammar points yet" description="Verify grammar pages for this lesson in the OCR Workbench." />
                ) : (
                  data.grammar_points.map((gp: any) => (
                    <div key={gp.id} className="paper-card p-6 space-y-4">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-[#C83E2B] text-white text-xs font-semibold">
                              {gp.grammar_number}
                            </span>
                            <h3 className="jp-text font-editorial text-xl text-[#1C1B19]">{gp.pattern}</h3>
                            <SourceBadge origin="textbook" pageLabel={gp.book_page_start} />
                          </div>
                          <p className="text-sm text-[#5F5A52] mt-1">{gp.meaning}</p>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => addBookmark("grammar", gp.id, gp.pattern)}
                            className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1"
                          >
                            <Bookmark className="h-3.5 w-3.5" /> Bookmark
                          </button>
                          <Link
                            href={`/sensei?lessonId=${lessonId}&mode=explain&prompt=${encodeURIComponent(`Explain GENKI I grammar point: ${gp.pattern}`)}`}
                            className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1 text-[#2B4A6F]"
                          >
                            <MessageCircle className="h-3.5 w-3.5" /> Ask AI
                          </Link>
                        </div>
                      </div>

                      {gp.formation && (
                        <div className="rounded-lg bg-[#FAF7F2] border border-[#E5DDD0] px-4 py-3 text-sm font-mono text-[#1C1B19]">
                          {gp.formation}
                        </div>
                      )}

                      <div className="space-y-2">
                        <SourceBadge origin="textbook" pageLabel={gp.book_page_start} />
                        <p className="text-sm text-[#46423C] leading-relaxed">{gp.usage_notes}</p>
                      </div>

                      {gp.ai_simplified_explanation && (
                        <div className="rounded-lg border border-[#2B4A6F]/20 bg-[#2B4A6F]/5 p-4 space-y-1.5">
                          <SourceBadge origin="ai_explanation" />
                          <p className="text-sm text-[#233954] leading-relaxed">{gp.ai_simplified_explanation}</p>
                        </div>
                      )}

                      {gp.textbook_examples?.length > 0 && (
                        <div className="space-y-2">
                          <p className="text-xs font-semibold uppercase tracking-wider text-[#8B857B]">
                            Textbook Examples
                          </p>
                          <div className="space-y-2">
                            {gp.textbook_examples.map((ex: any, i: number) => (
                              <div key={i} className="flex items-center justify-between gap-3 rounded-lg bg-[#FAF7F2] px-4 py-2.5">
                                <div>
                                  <p className="jp-text text-sm font-medium text-[#1C1B19]">{ex.jp}</p>
                                  {showRomaji && ex.romaji && <p className="text-xs text-[#8B857B]">{ex.romaji}</p>}
                                  <p className="text-xs text-[#46423C]">{ex.en} {ex.book_page ? `(p.${ex.book_page})` : ""}</p>
                                </div>
                                <SpeakButton text={ex.jp} />
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {Array.isArray(gp.common_mistakes) && gp.common_mistakes.length > 0 && (
                        <div className="space-y-2 pt-2 border-t border-[#EFE9DE]">
                          <p className="text-xs font-semibold uppercase tracking-wider text-[#C83E2B]">Common Mistakes</p>
                          {gp.common_mistakes.map((m: any, idx: number) => (
                            <div key={idx} className="text-xs space-y-1 bg-[#C83E2B]/5 p-3 rounded-lg">
                              {(m.mistake || m.correction) && (
                                <p>
                                  {m.mistake && <span className="line-through text-[#C83E2B] jp-text">{m.mistake}</span>}
                                  {m.mistake && m.correction && " → "}
                                  {m.correction && <strong className="text-[#3A6B4C] jp-text">{m.correction}</strong>}
                                </p>
                              )}
                              {m.explanation && <p className="text-[#46423C]">{m.explanation}</p>}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}

            {/* TAB 5: KANA & KANJI (Reading & Writing Track) */}
            {activeTab === "kanji" && (
              <div className="space-y-4">
                {!data.kanji || data.kanji.length === 0 ? (
                  <EmptyState
                    title="No Kana or Kanji characters linked to this lesson"
                    description="Hiragana, Katakana, and GENKI Kanji sets are attached to the Reading & Writing lessons and accessible in the Kana & Kanji Studio."
                    action={
                      <Link href="/kana-kanji" className="btn-primary px-4 py-2 text-xs">
                        Open Kana &amp; Kanji Studio
                      </Link>
                    }
                  />
                ) : (
                  <div className="paper-card p-6 space-y-4">
                    <div className="flex items-center justify-between">
                      <p className="text-xs text-[#5F5A52]">
                        {data.kanji.length} verified GENKI I characters in this lesson
                      </p>
                      <Link href="/kana-kanji" className="text-xs font-medium text-[#C83E2B] hover:underline">
                        Practice Writing &amp; Recognition in Studio →
                      </Link>
                    </div>
                    <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-5 gap-3">
                      {data.kanji.map((k: any) => (
                        <div key={k.id} className="rounded-xl border border-[#E5DDD0] bg-[#FAF7F2] p-3.5 space-y-1.5">
                          <div className="flex items-start justify-between">
                            <span className="jp-text text-3xl font-medium text-[#1C1B19]">{k.character}</span>
                            <SpeakButton text={k.character} label=" " />
                          </div>
                          <p className="text-xs font-medium text-[#1C1B19]">{k.meaning}</p>
                          {k.romaji && <p className="text-[11px] text-[#8B857B]">{k.romaji}</p>}
                          {k.onyomi && <p className="text-[11px] text-[#5F5A52] jp-text">On: {k.onyomi}</p>}
                          {k.kunyomi && <p className="text-[11px] text-[#5F5A52] jp-text">Kun: {k.kunyomi}</p>}
                          {k.stroke_count && <p className="text-[10px] text-[#8B857B]">{k.stroke_count} strokes · p.{k.book_page_label}</p>}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* TAB 6: NOTES */}
            {activeTab === "notes" && (
              <div className="space-y-4">
                {data.notes.length === 0 ? (
                  <EmptyState title="No additional verified notes yet" description="Verified expression and culture notes will appear here." />
                ) : (
                  data.notes.map((n: any) => (
                    <div key={n.id} className="paper-card p-6 space-y-2">
                      <div className="flex items-center gap-2">
                        <SourceBadge origin={n.content_origin} pageLabel={n.book_page_label} />
                        <VerificationBadge status={n.verification_status} />
                      </div>
                      <h3 className="font-editorial text-lg text-[#1C1B19]">{n.heading}</h3>
                      <p className="text-sm text-[#46423C] leading-relaxed">{n.body_text}</p>
                    </div>
                  ))
                )}
              </div>
            )}

            {/* TAB 6: PRACTICE & ASSESSMENT */}
            {activeTab === "practice" && (
              <div className="space-y-4">
                {data.exercises.length === 0 ? (
                  <EmptyState title="No exercises linked to this lesson yet" description="Visit the Practice Centre or ask AI Sensei in Test Me mode." />
                ) : (
                  data.exercises.map((ex: any) => (
                    <div key={ex.id} className="paper-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <SourceBadge origin={ex.source_origin} pageLabel={ex.book_page_label} />
                          {ex.is_assessment && (
                            <span className="text-xs font-medium text-[#C83E2B]">Lesson Assessment</span>
                          )}
                        </div>
                        <h3 className="font-editorial text-lg text-[#1C1B19]">{ex.title}</h3>
                        <p className="text-xs text-[#5F5A52]">{ex.description} · {ex.question_count} questions</p>
                      </div>
                      <Link href={`/practice?exerciseId=${ex.id}`} className="btn-primary px-4 py-2 text-xs shrink-0">
                        Start Practice
                      </Link>
                    </div>
                  ))
                )}
              </div>
            )}

            {/* TAB 7: PRIVATE TEXTBOOK PAGES */}
            {activeTab === "pages" && (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="paper-card p-4 space-y-2 max-h-[540px] overflow-y-auto">
                  <p className="text-xs font-semibold uppercase tracking-wider text-[#8B857B] px-2 pb-2">
                    Private GENKI I Pages ({data.pages.length})
                  </p>
                  {data.pages.map((p: any) => (
                    <button
                      key={p.id}
                      onClick={() => openPageImage(p.id, p.pdf_page_number)}
                      className={`w-full text-left px-3 py-2.5 rounded-lg text-xs flex items-center justify-between transition ${
                        selectedPdfPage === p.pdf_page_number ? "bg-[#C83E2B]/10 text-[#A63121]" : "hover:bg-[#FAF7F2]"
                      }`}
                    >
                      <span>
                        Book p.{p.book_page_label || "?"} <span className="text-[#8B857B]">(PDF p.{p.pdf_page_number})</span>
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Eye className="h-3.5 w-3.5" />
                      </span>
                    </button>
                  ))}
                </div>
                <div className="lg:col-span-2 paper-card p-4 flex items-center justify-center min-h-[420px] bg-[#FAF7F2]">
                  {pagePreviewUrl ? (
                    <img
                      src={pagePreviewUrl}
                      alt={`GENKI PDF page ${selectedPdfPage}`}
                      className="max-h-[680px] w-auto rounded border border-[#E5DDD0] shadow-xs"
                    />
                  ) : (
                    <p className="text-sm text-[#5F5A52]">
                      Select a page on the left to privately inspect your uploaded GENKI I scan.
                    </p>
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
