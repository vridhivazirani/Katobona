"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  Bookmark,
  BookOpen,
  Check,
  CheckSquare,
  Eye,
  Grid,
  MessageCircle,
  PenTool,
  RotateCw,
  Search,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SourceBadge, VerificationBadge } from "@/components/SourceBadge";
import { SpeakButton } from "@/components/SpeakButton";
import { ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { N4QuizzesPanel } from "@/components/n4/N4QuizzesPanel";
import { N4KanjiSenseiPanel, N4RevisionPanel } from "@/components/n4/N4RevisionAndSenseiPanel";
import { N4VocabAndReadingPanel } from "@/components/n4/N4VocabAndReadingPanel";
import { StrokeAnimatorCanvas } from "@/components/n4/StrokeAnimatorCanvas";
import { useAuth } from "@/context/AuthContext";
import { apiFetch, fetchAuthorizedImageBlobUrl } from "@/lib/api";

const STUDIO_TABS = [
  { key: "dashboard", label: "Dashboard & Analytics", icon: BarChart3 },
  { key: "library", label: "Kanji Library & Cards", icon: Grid },
  { key: "writing", label: "Stroke & Writing", icon: PenTool },
  { key: "vocab", label: "Vocab & Reading", icon: BookOpen },
  { key: "quizzes", label: "Kanji Quizzes", icon: CheckSquare },
  { key: "revision", label: "Smart Revision", icon: RotateCw },
  { key: "sensei", label: "AI Kanji Sensei", icon: Sparkles },
] as const;

type StudioTab = (typeof STUDIO_TABS)[number]["key"];

export default function N4KanjiStudioPage() {
  const { user, loading: authLoading } = useAuth();
  const [tab, setTab] = useState<StudioTab>("dashboard");
  const [dashboard, setDashboard] = useState<any>(null);
  const [lessons, setLessons] = useState<any[]>([]);
  const [characters, setCharacters] = useState<any[]>([]);
  const [bookmarks, setBookmarks] = useState<any[]>([]);
  const [bookmarkLists, setBookmarkLists] = useState<any[]>([]);

  // Library filters
  const [lessonFilter, setLessonFilter] = useState<string>("");
  const [searchQ, setSearchQ] = useState("");
  const [readingQ, setReadingQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [listFilter, setListFilter] = useState("");
  const [flaggedOnly, setFlaggedOnly] = useState(false);

  // Selected kanji card detail
  const [selectedDetail, setSelectedDetail] = useState<any>(null);
  const [newBookmarkList, setNewBookmarkList] = useState("Saved Kanji");
  const [pageScanUrl, setPageScanUrl] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (pageScanUrl) URL.revokeObjectURL(pageScanUrl);
    };
  }, [pageScanUrl]);

  const loadOverview = async () => {
    setLoading(true);
    setError(null);
    try {
      const [dashRes, lesRes, bmRes] = await Promise.all([
        apiFetch("/n4-kanji/dashboard"),
        apiFetch("/n4-kanji/lessons"),
        apiFetch("/n4-kanji/bookmarks"),
      ]);
      setDashboard(dashRes);
      setLessons(lesRes.lessons || []);
      setBookmarks(bmRes.bookmarks || []);
      setBookmarkLists(bmRes.lists || []);
    } catch (e: any) {
      setError(e.message || "Failed to load JLPT N4 Kanji Studio.");
    } finally {
      setLoading(false);
    }
  };

  const loadCharacters = async () => {
    try {
      const qs = new URLSearchParams();
      if (lessonFilter) qs.set("lesson_number", lessonFilter);
      if (searchQ.trim()) qs.set("q", searchQ.trim());
      if (readingQ.trim()) qs.set("reading", readingQ.trim());
      if (statusFilter) qs.set("learning_status", statusFilter);
      if (listFilter) qs.set("list_name", listFilter);
      if (flaggedOnly) qs.set("flagged_only", "true");
      const res = await apiFetch(`/n4-kanji/characters?${qs.toString()}`);
      const list = res.characters || [];
      setCharacters(list);
      if (!selectedDetail && list[0]) {
        openKanjiDetail(list[0].id);
      }
    } catch (e: any) {
      setError(e.message);
    }
  };

  const openKanjiDetail = async (id: string) => {
    setPageScanUrl(null);
    try {
      const det = await apiFetch(`/n4-kanji/characters/${id}`);
      setSelectedDetail(det);
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    loadOverview();
  }, [authLoading, user]);

  useEffect(() => {
    if (authLoading || !user) return;
    loadCharacters();
  }, [authLoading, user, lessonFilter, statusFilter, listFilter, flaggedOnly]);

  const handleCardAction = async (action: "self_know" | "need_practice") => {
    if (!selectedDetail) return;
    try {
      const res = await apiFetch(`/n4-kanji/characters/${selectedDetail.id}/action`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      setNotice(res.message);
      openKanjiDetail(selectedDetail.id);
      loadOverview();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleBookmark = async () => {
    if (!selectedDetail) return;
    try {
      await apiFetch("/n4-kanji/bookmarks", {
        method: "POST",
        body: JSON.stringify({
          kanji_id: selectedDetail.id,
          list_name: newBookmarkList.trim() || "Saved Kanji",
        }),
      });
      setNotice(`Bookmarked 「${selectedDetail.character}」 to "${newBookmarkList.trim() || "Saved Kanji"}".`);
      openKanjiDetail(selectedDetail.id);
      loadOverview();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const openTextbookScan = async (pdfPage: number) => {
    try {
      const url = await fetchAuthorizedImageBlobUrl(`/n4-kanji/pages/${pdfPage}/image`);
      setPageScanUrl(url);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const maxMinutes = dashboard
    ? Math.max(10, ...dashboard.daily_study_chart.map((d: any) => d.minutes))
    : 10;

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <Link href="/kana-kanji" className="inline-flex items-center gap-1 text-xs text-[#5F5A52] hover:text-[#1C1B19] mb-1.5">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to GENKI I (N5) Kana &amp; Kanji Studio
            </Link>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center rounded-md bg-[#C83E2B] px-2 py-0.5 text-[11px] font-semibold text-white">
                JLPT N4
              </span>
              <span className="text-xs font-medium uppercase tracking-wider text-[#5F5A52]">
                GENKI II Third Edition · Independent N4 Progress
              </span>
            </div>
            <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
              JLPT N4 Kanji Studio <span className="jp-text text-xl text-[#8B857B] font-normal">中級への漢字</span>
            </h1>
          </div>
          {dashboard && (
            <div className="text-right text-xs text-[#5F5A52]">
              <p className="font-medium text-[#1C1B19]">{dashboard.metrics.total_kanji} Kanji (#146–#317)</p>
              <p>Lessons 13–23 · KanjiVG Verified Strokes</p>
            </div>
          )}
        </div>

        {/* Studio Section Tabs */}
        <div className="flex items-center gap-2 overflow-x-auto pb-2 border-b border-[#E5DDD0]">
          {STUDIO_TABS.map((t) => {
            const Icon = t.icon;
            const active = tab === t.key;
            return (
              <button
                key={t.key}
                onClick={() => setTab(t.key)}
                className={`shrink-0 inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium transition ${
                  active ? "bg-[#1C1B19] text-white" : "bg-white border border-[#E5DDD0] text-[#46423C] hover:bg-[#F2ECE2]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        {error && <ErrorBanner message={error} onRetry={loadOverview} />}
        {notice && <SuccessBanner message={notice} />}
        {loading && <LoadingState message="Loading JLPT N4 Kanji Studio..." />}

        {/* TAB 1: DASHBOARD & PROGRESS ANALYTICS */}
        {!loading && tab === "dashboard" && dashboard && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="paper-card p-5">
                <p className="text-xs text-[#5F5A52]">N4 Textbook Kanji</p>
                <p className="font-editorial text-3xl text-[#1C1B19] mt-1">{dashboard.metrics.total_kanji}</p>
                <p className="text-xs text-[#8B857B] mt-1">
                  {dashboard.metrics.kanji_studied} studied · {dashboard.metrics.kanji_mastered} mastered
                </p>
              </div>
              <div className="paper-card p-5">
                <p className="text-xs text-[#5F5A52]">Revisions Due</p>
                <p className="font-editorial text-3xl text-[#C83E2B] mt-1">{dashboard.metrics.kanji_requiring_revision}</p>
                <button onClick={() => setTab("revision")} className="text-xs text-[#C83E2B] hover:underline mt-1">
                  {dashboard.metrics.weekly_revisions_completed} completed this week →
                </button>
              </div>
              <div className="paper-card p-5">
                <p className="text-xs text-[#5F5A52]">Recognition / Reading</p>
                <p className="font-editorial text-2xl text-[#1C1B19] mt-1">
                  {dashboard.metrics.recognition_accuracy != null ? `${dashboard.metrics.recognition_accuracy}%` : "—"} /{" "}
                  {dashboard.metrics.reading_accuracy != null ? `${dashboard.metrics.reading_accuracy}%` : "—"}
                </p>
                <p className="text-xs text-[#8B857B] mt-1">
                  Vocab: {dashboard.metrics.vocabulary_accuracy != null ? `${dashboard.metrics.vocabulary_accuracy}%` : "No quizzes yet"}
                </p>
              </div>
              <div className="paper-card p-5">
                <p className="text-xs text-[#5F5A52]">Writing Accuracy</p>
                <p className="font-editorial text-2xl text-[#3A6B4C] mt-1">
                  {dashboard.metrics.writing_accuracy != null ? `${dashboard.metrics.writing_accuracy}%` : "—"}
                </p>
                <p className="text-xs text-[#8B857B] mt-1">
                  Today: {dashboard.metrics.today_study_minutes}m · Week: {dashboard.metrics.weekly_study_minutes}m
                </p>
              </div>
            </div>

            {/* Weekly Study Chart + Quick Launch */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 paper-card p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-editorial text-xl text-[#1C1B19]">7-Day N4 Kanji Study Activity</h2>
                  <span className="text-xs text-[#5F5A52]">Tracked separately from GENKI I N5</span>
                </div>
                <div className="h-36 flex items-end justify-between gap-3 pt-2">
                  {dashboard.daily_study_chart.map((d: any) => (
                    <div key={d.date} className="flex-1 flex flex-col items-center gap-1.5">
                      <span className="text-[11px] text-[#5F5A52]">{d.minutes}m</span>
                      <div className="w-full max-w-[40px] h-24 bg-[#FAF7F2] rounded-t-lg border border-[#E5DDD0] flex items-end overflow-hidden">
                        <div className="w-full bg-[#C83E2B]" style={{ height: `${Math.max(4, Math.round((d.minutes / maxMinutes) * 100))}%` }} />
                      </div>
                      <span className="text-[10px] text-[#8B857B]">{d.date.slice(5)}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="paper-card p-6 space-y-3">
                <h2 className="font-editorial text-xl text-[#1C1B19]">Quick Study Actions</h2>
                <button onClick={() => setTab("library")} className="btn-primary w-full py-2.5 text-xs">
                  Browse All 172 N4 Kanji
                </button>
                <button onClick={() => setTab("writing")} className="btn-secondary w-full py-2.5 text-xs">
                  Stroke-Order &amp; Handwriting Practice
                </button>
                <button onClick={() => setTab("quizzes")} className="btn-secondary w-full py-2.5 text-xs">
                  Take Adaptive N4 Kanji Quiz
                </button>
                <button onClick={() => setTab("sensei")} className="btn-secondary w-full py-2.5 text-xs">
                  Ask AI Kanji Sensei
                </button>
              </div>
            </div>

            {/* Chapter-by-Chapter Progress (GENKI II Lessons 13–23) */}
            <div className="paper-card p-6 space-y-4">
              <h2 className="font-editorial text-xl text-[#1C1B19]">Progress by GENKI II Textbook Chapter</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {dashboard.chapter_progress.map((ch: any) => (
                  <button
                    key={ch.lesson_id}
                    onClick={() => {
                      setLessonFilter(String(ch.lesson_number));
                      setTab("library");
                    }}
                    className="text-left rounded-xl border border-[#E5DDD0] bg-[#FAF7F2] p-4 hover:border-[#C83E2B] transition space-y-2"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-[#C83E2B]">
                        Lesson {ch.lesson_number} · pp.{ch.book_page_start}–{ch.book_page_end}
                      </span>
                      <span className="text-[#5F5A52]">
                        {ch.kanji_studied}/{ch.kanji_total} studied · {ch.kanji_mastered} mastered
                      </span>
                    </div>
                    <p className="font-editorial text-base text-[#1C1B19]">
                      {ch.title_en} <span className="jp-text text-xs text-[#5F5A52]">{ch.title_jp}</span>
                    </p>
                    <div className="h-1.5 rounded-full bg-[#E5DDD0] overflow-hidden">
                      <div className="h-full bg-[#3A6B4C]" style={{ width: `${ch.avg_mastery}%` }} />
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* TAB 2: KANJI LIBRARY & INTERACTIVE LEARNING CARDS */}
        {!loading && tab === "library" && (
          <div className="space-y-5">
            {/* Search & Filter Bar */}
            <div className="paper-card p-4 flex flex-wrap items-center gap-3">
              <div className="relative flex-1 min-w-[180px]">
                <Search className="h-4 w-4 text-[#8B857B] absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && loadCharacters()}
                  placeholder="Kanji or English meaning..."
                  className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] pl-9 pr-3 py-2 text-xs"
                />
              </div>
              <input
                type="text"
                value={readingQ}
                onChange={(e) => setReadingQ(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && loadCharacters()}
                placeholder="Reading (kana)..."
                className="rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3 py-2 text-xs w-36"
              />
              <select
                value={lessonFilter}
                onChange={(e) => setLessonFilter(e.target.value)}
                className="rounded-lg border border-[#E5DDD0] bg-white px-3 py-2 text-xs"
              >
                <option value="">All Chapters (13–23)</option>
                {lessons.map((l) => (
                  <option key={l.id} value={l.lesson_number}>
                    L{l.lesson_number}: {l.title_en}
                  </option>
                ))}
              </select>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-lg border border-[#E5DDD0] bg-white px-3 py-2 text-xs"
              >
                <option value="">All Status</option>
                <option value="new">New</option>
                <option value="learning">Learning</option>
                <option value="familiar">Familiar</option>
                <option value="mastered">Mastered</option>
              </select>
              {bookmarkLists.length > 0 && (
                <select
                  value={listFilter}
                  onChange={(e) => setListFilter(e.target.value)}
                  className="rounded-lg border border-[#E5DDD0] bg-white px-3 py-2 text-xs"
                >
                  <option value="">All Revision Lists</option>
                  {bookmarkLists.map((bl) => (
                    <option key={bl.name} value={bl.name}>
                      {bl.name} ({bl.count})
                    </option>
                  ))}
                </select>
              )}
              <label className="inline-flex items-center gap-1.5 text-xs text-[#5F5A52]">
                <input type="checkbox" checked={flaggedOnly} onChange={(e) => setFlaggedOnly(e.target.checked)} className="accent-[#C83E2B]" />
                Flagged OCR
              </label>
              <button onClick={loadCharacters} className="btn-secondary px-3 py-2 text-xs">Filter</button>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Character Grid */}
              <div className="lg:col-span-6 paper-card p-4 space-y-3 max-h-[680px] overflow-y-auto">
                <p className="text-xs text-[#5F5A52]">{characters.length} N4 Kanji shown</p>
                <div className="grid grid-cols-4 sm:grid-cols-5 gap-2.5">
                  {characters.map((ch) => {
                    const active = selectedDetail?.id === ch.id;
                    return (
                      <button
                        key={ch.id}
                        onClick={() => openKanjiDetail(ch.id)}
                        className={`rounded-xl p-2.5 border text-center transition relative ${
                          active ? "border-[#C83E2B] bg-[#C83E2B]/10" : "border-[#E5DDD0] bg-[#FAF7F2]/70 hover:bg-[#F2ECE2]"
                        }`}
                      >
                        <span className="absolute top-1 left-1.5 text-[9px] text-[#8B857B]">#{ch.kanji_number}</span>
                        {ch.is_bookmarked && <Bookmark className="h-3 w-3 text-[#C83E2B] absolute top-1 right-1" />}
                        <p className="jp-text text-3xl text-[#1C1B19] mt-2">{ch.character}</p>
                        <p className="text-[10px] text-[#46423C] truncate mt-1">{ch.meaning_en}</p>
                        <div className="mt-1.5 h-1 rounded-full bg-[#E5DDD0] overflow-hidden">
                          <div className="h-full bg-[#3A6B4C]" style={{ width: `${ch.progress.overall_mastery}%` }} />
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Interactive Kanji Learning Card */}
              <div className="lg:col-span-6 space-y-4">
                {selectedDetail && (
                  <div className="paper-card p-6 space-y-5">
                    <div className="flex items-start justify-between gap-4 border-b border-[#EFE9DE] pb-4">
                      <div className="flex items-center gap-5">
                        <div className="h-24 w-24 rounded-2xl bg-[#FAF7F2] border border-[#E5DDD0] flex items-center justify-center">
                          <span className="jp-text text-6xl text-[#1C1B19]">{selectedDetail.character}</span>
                        </div>
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <SourceBadge origin="textbook" pageLabel={`GENKI II L${selectedDetail.lesson_number} · p.${selectedDetail.book_page_label}`} />
                            <VerificationBadge status={selectedDetail.verification_status} />
                          </div>
                          <h2 className="font-editorial text-2xl text-[#1C1B19]">{selectedDetail.meaning_en}</h2>
                          <p className="text-xs text-[#5F5A52]">
                            Kanji #{selectedDetail.kanji_number} · {selectedDetail.stroke_count || "?"} strokes · Mastery {selectedDetail.progress.overall_mastery}% ({selectedDetail.progress.status})
                          </p>
                        </div>
                      </div>
                      <SpeakButton text={selectedDetail.vocabulary?.[0]?.hiragana_reading || selectedDetail.character} />
                    </div>

                    {/* Readings */}
                    <div className="grid grid-cols-2 gap-3 text-xs">
                      <div className="rounded-lg bg-[#FAF7F2] p-3 border border-[#E5DDD0]">
                        <p className="text-[10px] uppercase tracking-wider text-[#8B857B]">On&apos;yomi (音読み)</p>
                        <p className="jp-text text-sm font-medium text-[#1C1B19] mt-1">{selectedDetail.onyomi || "—"}</p>
                      </div>
                      <div className="rounded-lg bg-[#FAF7F2] p-3 border border-[#E5DDD0]">
                        <p className="text-[10px] uppercase tracking-wider text-[#8B857B]">Kun&apos;yomi (訓読み)</p>
                        <p className="jp-text text-sm font-medium text-[#1C1B19] mt-1">{selectedDetail.kunyomi || "—"}</p>
                      </div>
                    </div>

                    {/* Required 6 Controls */}
                    <div className="flex flex-wrap gap-2">
                      <button onClick={() => handleCardAction("self_know")} className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 text-[#3A6B4C]">
                        <Check className="h-3.5 w-3.5" /> I know this
                      </button>
                      <button onClick={() => handleCardAction("need_practice")} className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 text-[#C83E2B]">
                        <AlertTriangle className="h-3.5 w-3.5" /> Need more practice
                      </button>
                      <button onClick={() => setTab("writing")} className="btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1">
                        <PenTool className="h-3.5 w-3.5" /> Practise writing
                      </button>
                      <button onClick={() => setTab("quizzes")} className="btn-secondary px-3 py-1.5 text-xs">
                        Test me
                      </button>
                      <button onClick={() => setTab("sensei")} className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 text-[#2B4A6F]">
                        <MessageCircle className="h-3.5 w-3.5" /> Ask Kanji Sensei
                      </button>
                      <button
                        onClick={() => openTextbookScan(selectedDetail.pdf_page_number)}
                        className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1"
                      >
                        <Eye className="h-3.5 w-3.5" /> GENKI II p.{selectedDetail.book_page_label}
                      </button>
                    </div>

                    {/* Personal Revision List Bookmark */}
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        value={newBookmarkList}
                        onChange={(e) => setNewBookmarkList(e.target.value)}
                        placeholder="Revision list name..."
                        className="flex-1 rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3 py-1.5 text-xs"
                      />
                      <button onClick={handleBookmark} className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1">
                        <Bookmark className="h-3.5 w-3.5 text-[#C83E2B]" /> Bookmark
                      </button>
                    </div>

                    {/* Textbook Vocabulary */}
                    {selectedDetail.vocabulary?.length > 0 && (
                      <div className="space-y-2">
                        <p className="text-xs font-semibold uppercase tracking-wider text-[#8B857B]">
                          GENKI II Textbook Vocabulary ({selectedDetail.vocabulary.length})
                        </p>
                        <div className="divide-y divide-[#EFE9DE] rounded-xl border border-[#E5DDD0] overflow-hidden">
                          {selectedDetail.vocabulary.map((v: any) => (
                            <div key={v.id} className="p-3 bg-[#FAF7F2]/60 flex items-center justify-between gap-2 text-xs">
                              <div>
                                <span className="jp-text text-sm font-medium text-[#1C1B19]">{v.japanese_word}</span>{" "}
                                <span className="jp-text text-[#5F5A52]">({v.hiragana_reading})</span> — {v.english_meaning}
                              </div>
                              <SpeakButton text={v.hiragana_reading} label=" " />
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Reading Passage Examples */}
                    {selectedDetail.examples?.length > 0 && (
                      <div className="space-y-2">
                        <p className="text-xs font-semibold uppercase tracking-wider text-[#8B857B]">
                          GENKI II Reading Context
                        </p>
                        {selectedDetail.examples.map((ex: any) => (
                          <div key={ex.id} className="rounded-lg bg-[#FAF7F2] border border-[#E5DDD0] p-3 text-xs space-y-1">
                            <p className="jp-text text-sm text-[#1C1B19]">{ex.sentence_jp}</p>
                            <p className="text-[#8B857B]">{ex.sentence_en}</p>
                          </div>
                        ))}
                      </div>
                    )}

                    {pageScanUrl && (
                      <div className="pt-2 border-t border-[#EFE9DE]">
                        <p className="text-[11px] text-[#8B857B] mb-2">Private GENKI II Textbook Page Scan (p.{selectedDetail.book_page_label})</p>
                        <img src={pageScanUrl} alt={`GENKI II p.${selectedDetail.book_page_label}`} className="w-full rounded-lg border border-[#E5DDD0]" />
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* TAB 3: STROKE ORDER & HANDWRITING PRACTICE */}
        {!loading && tab === "writing" && (
          <div className="space-y-5">
            <div className="paper-card p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="text-xs font-medium text-[#5F5A52]">Target Kanji:</span>
                <select
                  value={selectedDetail?.id || ""}
                  onChange={(e) => openKanjiDetail(e.target.value)}
                  className="rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3 py-1.5 text-sm jp-text"
                >
                  {characters.map((c) => (
                    <option key={c.id} value={c.id}>
                      #{c.kanji_number} {c.character} — {c.meaning_en} (L{c.lesson_number})
                    </option>
                  ))}
                </select>
              </div>
              {selectedDetail && (
                <div className="text-xs text-[#5F5A52]">
                  Writing Mastery: <strong className="text-[#3A6B4C]">{selectedDetail.progress.writing_score}%</strong> · Recognition: {selectedDetail.progress.recognition_score}%
                </div>
              )}
            </div>

            {selectedDetail && (
              <div className="paper-card p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-editorial text-2xl text-[#1C1B19]">
                      <span className="jp-text mr-2">{selectedDetail.character}</span>
                      {selectedDetail.meaning_en}
                    </h2>
                    <p className="text-xs text-[#5F5A52] jp-text">
                      On: {selectedDetail.onyomi || "—"} · Kun: {selectedDetail.kunyomi || "—"} · GENKI II Lesson {selectedDetail.lesson_number} p.{selectedDetail.book_page_label}
                    </p>
                  </div>
                  <SpeakButton text={selectedDetail.vocabulary?.[0]?.hiragana_reading || selectedDetail.character} />
                </div>

                <StrokeAnimatorCanvas
                  kanjiId={selectedDetail.id}
                  character={selectedDetail.character}
                  strokeData={selectedDetail.stroke_data}
                  onEvaluated={() => {
                    openKanjiDetail(selectedDetail.id);
                    loadOverview();
                  }}
                />
              </div>
            )}
          </div>
        )}

        {/* TAB 4: VOCABULARY BUILDER & READING PRACTICE */}
        {!loading && tab === "vocab" && <N4VocabAndReadingPanel lessons={lessons} />}

        {/* TAB 5: KANJI QUIZZES */}
        {!loading && tab === "quizzes" && (
          <N4QuizzesPanel lessons={lessons} initialLessonNumber={lessonFilter ? Number(lessonFilter) : null} />
        )}

        {/* TAB 6: SMART REVISION */}
        {!loading && tab === "revision" && <N4RevisionPanel />}

        {/* TAB 7: AI KANJI SENSEI */}
        {!loading && tab === "sensei" && <N4KanjiSenseiPanel focusKanji={selectedDetail} />}
      </div>
    </AppShell>
  );
}
