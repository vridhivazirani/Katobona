"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { AlertTriangle, Bookmark, Check, Clock, Plus, RotateCcw, Search, Trash2, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SourceBadge } from "@/components/SourceBadge";
import { SpeakButton, speakJapanese } from "@/components/SpeakButton";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

const STUDY_MODES = [
  { key: "flashcards", label: "Flashcards" },
  { key: "jp_en", label: "Japanese → English" },
  { key: "en_jp", label: "English → Japanese" },
  { key: "listening", label: "Listening → Meaning" },
  { key: "spelling", label: "Spelling Recall" },
  { key: "sentence", label: "Sentence Completion" },
  { key: "timed", label: "Timed Revision (30s)" },
] as const;

type StudyMode = (typeof STUDY_MODES)[number]["key"];

function VocabularyWorkspace() {
  const { user, loading: authLoading } = useAuth();
  const searchParams = useSearchParams();
  const initialLessonId = searchParams.get("lessonId") || "";

  const [words, setWords] = useState<any[]>([]);
  const [allWords, setAllWords] = useState<any[]>([]);
  const [lessons, setLessons] = useState<any[]>([]);
  const [lists, setLists] = useState<any[]>([]);
  const [activeListId, setActiveListId] = useState<string | null>(null);
  const [lessonId, setLessonId] = useState(initialLessonId);
  const [search, setSearch] = useState("");
  const [filterFlag, setFilterFlag] = useState<"all" | "difficult" | "bookmarked" | "weak">("all");
  const [view, setView] = useState<"browse" | "study" | "lists">("browse");
  const [studyMode, setStudyMode] = useState<StudyMode>("flashcards");
  const [idx, setIdx] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [typedAnswer, setTypedAnswer] = useState("");
  const [mcChoices, setMcChoices] = useState<any[]>([]);
  const [feedback, setFeedback] = useState<{ correct: boolean; message: string } | null>(null);
  const [startedAt, setStartedAt] = useState<number>(Date.now());
  const [timeLeft, setTimeLeft] = useState<number>(30);
  const [timedScore, setTimedScore] = useState<{ correct: number; total: number }>({ correct: 0, total: 0 });
  const [newListName, setNewListName] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = async (overrideLessonId = lessonId) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (overrideLessonId) qs.set("lesson_id", overrideLessonId);
      if (search.trim()) qs.set("q", search.trim());
      if (filterFlag === "difficult") qs.set("only_difficult", "true");
      if (filterFlag === "bookmarked") qs.set("only_bookmarked", "true");
      if (filterFlag === "weak") qs.set("only_weak", "true");

      const [vRes, allRes, lRes, listRes] = await Promise.all([
        apiFetch(`/vocabulary?${qs.toString()}`),
        apiFetch("/vocabulary"),
        apiFetch("/library/lessons?track=conversation_grammar"),
        apiFetch("/vocabulary/lists"),
      ]);
      setWords(vRes.vocabulary || []);
      setAllWords(allRes.vocabulary || []);
      setLessons((lRes.lessons || []).filter((l: any) => l.counts.vocabulary > 0));
      setLists(listRes.lists || []);
      setIdx(0);
      setFlipped(false);
      setFeedback(null);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    load();
  }, [authLoading, user, lessonId, filterFlag]);

  const activeList = lists.find((l) => l.id === activeListId) || null;
  const activeStudyDeck = activeList
    ? allWords.filter((w) => (activeList.vocabulary_ids || []).includes(w.id))
    : words;
  const currentWord = activeStudyDeck[idx];

  // Build stable client-side multiple-choice distractors whenever current card changes
  useEffect(() => {
    if (!currentWord || allWords.length < 2) {
      setMcChoices([]);
      return;
    }
    const pool = allWords.filter((w) => w.id !== currentWord.id);
    const shuffled = [...pool].sort(() => Math.random() - 0.5).slice(0, 3);
    setMcChoices([currentWord, ...shuffled].sort(() => Math.random() - 0.5));
  }, [currentWord?.id, allWords.length]);

  // Timer for timed revision mode
  useEffect(() => {
    if (view !== "study" || studyMode !== "timed") return;
    setTimeLeft(30);
    setTimedScore({ correct: 0, total: 0 });
    const interval = setInterval(() => {
      setTimeLeft((t) => (t > 0 ? t - 1 : 0));
    }, 1000);
    return () => clearInterval(interval);
  }, [view, studyMode]);

  const restartTimedSprint = () => {
    setTimeLeft(30);
    setTimedScore({ correct: 0, total: 0 });
    setFeedback(null);
    setIdx((prev) => (prev + 1) % Math.max(activeStudyDeck.length, 1));
    setStartedAt(Date.now());
  };

  const recordReview = async (isCorrect: boolean, confidence = 4) => {
    if (!currentWord) return;
    const ms = Math.min(120000, Date.now() - startedAt);
    if (studyMode === "timed") {
      setTimedScore((s) => ({ correct: s.correct + (isCorrect ? 1 : 0), total: s.total + 1 }));
    }
    try {
      const res = await apiFetch("/vocabulary/review", {
        method: "POST",
        body: JSON.stringify({
          vocabulary_id: currentWord.id,
          is_correct: isCorrect,
          response_time_ms: ms,
          confidence,
          mode: studyMode,
        }),
      });
      setFeedback({
        correct: isCorrect,
        message: isCorrect
          ? `Saved! Mastery ${res.mastery_score}% · Next review in ${res.interval_days} day(s).`
          : `Expected: ${currentWord.japanese_word} (${currentWord.english_meaning}). Scheduled for quick re-learning.`,
      });
    } catch (e: any) {
      setError(e.message);
    }
  };

  const nextCard = () => {
    setIdx((prev) => (prev + 1) % Math.max(activeStudyDeck.length, 1));
    setFlipped(false);
    setTypedAnswer("");
    setFeedback(null);
    setStartedAt(Date.now());
  };

  const toggleFlag = async (word: any, field: "is_difficult" | "is_bookmarked") => {
    try {
      const updated = await apiFetch(`/vocabulary/${word.id}/flags`, {
        method: "PATCH",
        body: JSON.stringify({ [field]: !word.mastery[field] }),
      });
      setWords((prev) =>
        prev.map((w) => (w.id === word.id ? { ...w, mastery: { ...w.mastery, ...updated } } : w))
      );
    } catch (e: any) {
      setError(e.message);
    }
  };

  const createList = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newListName.trim()) return;
    await apiFetch("/vocabulary/lists", {
      method: "POST",
      body: JSON.stringify({ name: newListName.trim() }),
    });
    setNewListName("");
    setNotice("Created personal vocabulary list.");
    load();
  };

  const deleteList = async (listId: string) => {
    await apiFetch(`/vocabulary/lists/${listId}`, { method: "DELETE" });
    if (activeListId === listId) setActiveListId(null);
    setNotice("Deleted personal vocabulary list.");
    load();
  };

  const addToList = async (listId: string, vocabId: string) => {
    await apiFetch(`/vocabulary/lists/${listId}/items/${vocabId}`, { method: "POST" });
    setNotice("Added word to personal list.");
    load();
  };

  const removeFromList = async (listId: string, vocabId: string) => {
    await apiFetch(`/vocabulary/lists/${listId}/items/${vocabId}`, { method: "DELETE" });
    setNotice("Removed word from personal list.");
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">GENKI I Vocabulary Studio</p>
          <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
            Vocabulary <span className="jp-text text-xl text-[#8B857B] font-normal">たんご</span>
          </h1>
        </div>
        <div className="flex items-center gap-2">
          {(["browse", "study", "lists"] as const).map((v) => (
            <button
              key={v}
              onClick={() => {
                setView(v);
                if (v !== "study") setActiveListId(null);
                setStartedAt(Date.now());
              }}
              className={`px-3.5 py-2 rounded-lg text-xs font-medium capitalize transition ${
                view === v ? "bg-[#1C1B19] text-white" : "btn-secondary"
              }`}
            >
              {v === "study" ? "Practice Modes (7)" : v === "lists" ? `My Lists (${lists.length})` : "Browse Words"}
            </button>
          ))}
        </div>
      </div>

      {/* Search & Filter Bar */}
      <div className="paper-card p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="h-4 w-4 text-[#8B857B] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
            placeholder="Search Japanese, kana, romaji, or English..."
            className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] pl-9 pr-3 py-2 text-xs"
          />
        </div>
        <select
          value={lessonId}
          onChange={(e) => setLessonId(e.target.value)}
          className="rounded-lg border border-[#E5DDD0] bg-white px-3 py-2 text-xs"
        >
          <option value="">All Verified Lessons</option>
          {lessons.map((l) => (
            <option key={l.id} value={l.id}>
              {l.lesson_number === 0 ? "Greetings" : `Lesson ${l.lesson_number}: ${l.title_en}`}
            </option>
          ))}
        </select>
        <select
          value={filterFlag}
          onChange={(e) => setFilterFlag(e.target.value as any)}
          className="rounded-lg border border-[#E5DDD0] bg-white px-3 py-2 text-xs"
        >
          <option value="all">All Words</option>
          <option value="bookmarked">Bookmarked Only</option>
          <option value="difficult">Marked Difficult</option>
          <option value="weak">Weak Recall</option>
        </select>
        <button onClick={() => load()} className="btn-secondary px-3.5 py-2 text-xs">
          Filter
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => load()} />}
      {notice && <SuccessBanner message={notice} />}
      {loading && <LoadingState message="Loading GENKI I vocabulary..." />}

      {/* BROWSE VIEW */}
      {!loading && view === "browse" && (
        words.length === 0 ? (
          <EmptyState title="No matching vocabulary found" description="Adjust your search query or lesson filter." />
        ) : (
          <div className="paper-card divide-y divide-[#EFE9DE]">
            {words.map((w) => (
              <div key={w.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="jp-text text-lg font-medium text-[#1C1B19]">{w.japanese_word}</span>
                    {w.kanji_form && <span className="jp-text text-sm text-[#5F5A52]">({w.kanji_form})</span>}
                    {w.romaji && <span className="text-xs text-[#8B857B]">{w.romaji}</span>}
                    <SourceBadge origin="textbook" pageLabel={w.book_page_label} />
                    <span className="text-[11px] rounded bg-[#F2ECE2] px-2 py-0.5 text-[#5F5A52] capitalize">
                      {w.mastery.level} · {w.mastery.score}%
                    </span>
                  </div>
                  <p className="text-sm text-[#46423C]">{w.english_meaning}</p>
                  {w.example_sentence_jp && (
                    <p className="text-xs text-[#5F5A52]">
                      <span className="jp-text text-[#1C1B19]">{w.example_sentence_jp}</span> — {w.example_sentence_en}
                    </p>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <SpeakButton text={w.kana_reading || w.japanese_word} />
                  <button
                    onClick={() => toggleFlag(w, "is_bookmarked")}
                    className={`p-1.5 rounded-md border text-xs ${
                      w.mastery.is_bookmarked ? "border-[#C83E2B] bg-[#C83E2B]/10 text-[#C83E2B]" : "border-[#E5DDD0] text-[#5F5A52]"
                    }`}
                    title="Bookmark"
                  >
                    <Bookmark className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={() => toggleFlag(w, "is_difficult")}
                    className={`p-1.5 rounded-md border text-xs ${
                      w.mastery.is_difficult ? "border-amber-500 bg-amber-50 text-amber-700" : "border-[#E5DDD0] text-[#5F5A52]"
                    }`}
                    title="Mark difficult"
                  >
                    <AlertTriangle className="h-3.5 w-3.5" />
                  </button>
                  {lists.length > 0 && (
                    <select
                      defaultValue=""
                      onChange={(e) => {
                        if (e.target.value) addToList(e.target.value, w.id);
                        e.target.value = "";
                      }}
                      className="rounded-md border border-[#E5DDD0] bg-[#FAF7F2] px-2 py-1 text-[11px]"
                    >
                      <option value="">+ List</option>
                      {lists.map((l) => (
                        <option key={l.id} value={l.id}>{l.name}</option>
                      ))}
                    </select>
                  )}
                </div>
              </div>
            ))}
          </div>
        )
      )}

      {/* STUDY VIEW (7 LEARNING MODES) */}
      {!loading && view === "study" && (
        <div className="space-y-5">
          {activeList && (
            <div className="rounded-xl bg-[#F2ECE2] border border-[#E5DDD0] px-4 py-2.5 flex items-center justify-between text-xs">
              <span>Studying personal list: <strong>{activeList.name}</strong> ({activeStudyDeck.length} words)</span>
              <button onClick={() => { setActiveListId(null); setIdx(0); }} className="text-[#C83E2B] hover:underline">
                Switch to All Words
              </button>
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            {STUDY_MODES.map((m) => (
              <button
                key={m.key}
                onClick={() => {
                  setStudyMode(m.key);
                  setFlipped(false);
                  setFeedback(null);
                  setTypedAnswer("");
                  setStartedAt(Date.now());
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                  studyMode === m.key ? "border-[#C83E2B] bg-[#C83E2B]/10 text-[#A63121]" : "bg-white border-[#E5DDD0] text-[#46423C]"
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          {!currentWord ? (
            <EmptyState title="No words available for study" description="Add words to your list or clear filters to study GENKI I vocabulary." />
          ) : (
            <div className="paper-card p-8 max-w-2xl mx-auto space-y-6">
              <div className="flex items-center justify-between text-xs text-[#8B857B]">
                <span>Card {idx + 1} of {activeStudyDeck.length} · Lesson {currentWord.lesson_number}</span>
                {studyMode === "timed" && (
                  <span className="inline-flex items-center gap-2 font-semibold text-[#C83E2B]">
                    <span>Score: {timedScore.correct}/{timedScore.total}</span>
                    <span>·</span>
                    <Clock className="h-3.5 w-3.5" /> {timeLeft}s left
                  </span>
                )}
              </div>

              {studyMode === "timed" && timeLeft === 0 ? (
                <div className="text-center py-6 space-y-4">
                  <p className="font-editorial text-2xl text-[#1C1B19]">30-Second Sprint Complete</p>
                  <p className="text-sm text-[#5F5A52]">
                    You answered <strong>{timedScore.correct}</strong> of <strong>{timedScore.total}</strong> correctly.
                  </p>
                  <button onClick={restartTimedSprint} className="btn-primary px-5 py-2.5 text-xs inline-flex items-center gap-1.5">
                    <RotateCcw className="h-3.5 w-3.5" /> Start Another 30s Sprint
                  </button>
                </div>
              ) : (
                <>
                  {/* FLASHCARDS */}
                  {studyMode === "flashcards" && (
                    <div className="text-center space-y-4 py-6">
                      <p className="jp-text text-4xl font-medium text-[#1C1B19]">{currentWord.japanese_word}</p>
                      {currentWord.kanji_form && <p className="jp-text text-lg text-[#5F5A52]">{currentWord.kanji_form}</p>}
                      <div className="flex justify-center gap-2">
                        <SpeakButton text={currentWord.kana_reading || currentWord.japanese_word} />
                        <SpeakButton text={currentWord.kana_reading || currentWord.japanese_word} slow />
                      </div>
                      {!flipped ? (
                        <button onClick={() => setFlipped(true)} className="btn-secondary px-5 py-2.5 text-sm mt-4">
                          Reveal Meaning
                        </button>
                      ) : (
                        <div className="pt-4 border-t border-[#EFE9DE] space-y-3">
                          <p className="font-editorial text-2xl text-[#1C1B19]">{currentWord.english_meaning}</p>
                          {currentWord.romaji && <p className="text-xs text-[#8B857B]">{currentWord.romaji}</p>}
                          {currentWord.example_sentence_jp && (
                            <p className="text-xs text-[#5F5A52]">{currentWord.example_sentence_jp} — {currentWord.example_sentence_en}</p>
                          )}
                          <div className="flex justify-center gap-3 pt-2">
                            <button onClick={() => recordReview(false, 2)} className="btn-secondary px-4 py-2 text-xs text-[#C83E2B] inline-flex items-center gap-1">
                              <X className="h-3.5 w-3.5" /> Needs Review
                            </button>
                            <button onClick={() => recordReview(true, 4)} className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1">
                              <Check className="h-3.5 w-3.5" /> I Knew It
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* MULTIPLE CHOICE MODES */}
                  {(studyMode === "jp_en" || studyMode === "en_jp" || studyMode === "listening" || studyMode === "timed") && (
                    <div className="space-y-5">
                      <div className="text-center py-4 space-y-3">
                        {studyMode === "listening" ? (
                          <>
                            <p className="text-xs uppercase tracking-wider text-[#8B857B]">Listen &amp; choose the English meaning</p>
                            <button
                              onClick={() => speakJapanese(currentWord.kana_reading || currentWord.japanese_word, 0.9)}
                              className="btn-primary px-5 py-2.5 text-sm"
                            >
                              Play Pronunciation Audio
                            </button>
                          </>
                        ) : studyMode === "en_jp" ? (
                          <>
                            <p className="text-xs uppercase tracking-wider text-[#8B857B]">Select the Japanese word</p>
                            <p className="font-editorial text-2xl text-[#1C1B19]">{currentWord.english_meaning}</p>
                          </>
                        ) : (
                          <>
                            <p className="text-xs uppercase tracking-wider text-[#8B857B]">Select the English meaning</p>
                            <p className="jp-text text-3xl font-medium text-[#1C1B19]">{currentWord.japanese_word}</p>
                          </>
                        )}
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {mcChoices.map((ch) => (
                          <button
                            key={ch.id}
                            disabled={!!feedback}
                            onClick={() => recordReview(ch.id === currentWord.id, 4)}
                            className="btn-secondary p-3.5 text-sm text-left hover:border-[#C83E2B]"
                          >
                            {studyMode === "en_jp" ? (
                              <span className="jp-text text-base">{ch.japanese_word}</span>
                            ) : (
                              ch.english_meaning
                            )}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* SPELLING RECALL & SENTENCE COMPLETION */}
                  {(studyMode === "spelling" || studyMode === "sentence") && (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        const norm = typedAnswer.trim().toLowerCase();
                        const ok =
                          norm === currentWord.japanese_word.toLowerCase() ||
                          norm === currentWord.kana_reading.toLowerCase() ||
                          (currentWord.romaji && norm === currentWord.romaji.toLowerCase());
                        recordReview(Boolean(ok), ok ? 5 : 2);
                      }}
                      className="space-y-4"
                    >
                      <div className="text-center py-3 space-y-2">
                        {studyMode === "sentence" && currentWord.example_sentence_jp ? (
                          <>
                            <p className="text-xs uppercase tracking-wider text-[#8B857B]">Complete the GENKI sentence</p>
                            <p className="jp-text text-xl text-[#1C1B19]">
                              {currentWord.example_sentence_jp.replace(currentWord.japanese_word, "＿＿＿＿")}
                            </p>
                            <p className="text-xs text-[#5F5A52]">Hint: {currentWord.example_sentence_en}</p>
                          </>
                        ) : (
                          <>
                            <p className="text-xs uppercase tracking-wider text-[#8B857B]">Type in Kana or Romaji</p>
                            <p className="font-editorial text-2xl text-[#1C1B19]">{currentWord.english_meaning}</p>
                          </>
                        )}
                      </div>
                      <input
                        type="text"
                        value={typedAnswer}
                        onChange={(e) => setTypedAnswer(e.target.value)}
                        placeholder="Type kana or romaji..."
                        className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-4 py-3 text-sm jp-text"
                      />
                      <button type="submit" disabled={!typedAnswer.trim() || !!feedback} className="btn-primary w-full py-2.5 text-sm">
                        Check Spelling
                      </button>
                    </form>
                  )}

                  {feedback && (
                    <div className={`rounded-xl p-4 text-xs flex items-center justify-between gap-4 ${
                      feedback.correct ? "bg-[#3A6B4C]/12 text-[#274B35]" : "bg-[#C83E2B]/10 text-[#7A2014]"
                    }`}>
                      <span>{feedback.message}</span>
                      <button onClick={nextCard} className="btn-primary px-3.5 py-1.5 text-xs shrink-0">
                        Next Card →
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      )}

      {/* PERSONAL LISTS */}
      {!loading && view === "lists" && (
        <div className="space-y-4">
          <form onSubmit={createList} className="paper-card p-5 flex items-center gap-3">
            <input
              type="text"
              value={newListName}
              onChange={(e) => setNewListName(e.target.value)}
              placeholder="New personal vocabulary list (e.g., Restaurant Words)"
              className="flex-1 rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3.5 py-2 text-sm"
            />
            <button type="submit" className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1">
              <Plus className="h-3.5 w-3.5" /> Create List
            </button>
          </form>

          {lists.length === 0 ? (
            <EmptyState title="No personal lists yet" description="Create a custom vocabulary list above, then add words from Browse." />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {lists.map((l) => {
                const listWords = allWords.filter((w) => (l.vocabulary_ids || []).includes(w.id));
                return (
                  <div key={l.id} className="paper-card p-5 space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="font-editorial text-lg text-[#1C1B19]">{l.name}</h3>
                        <p className="text-xs text-[#5F5A52]">{listWords.length} saved words</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {listWords.length > 0 && (
                          <button
                            onClick={() => {
                              setActiveListId(l.id);
                              setIdx(0);
                              setView("study");
                            }}
                            className="btn-primary px-3 py-1.5 text-xs"
                          >
                            Study List
                          </button>
                        )}
                        <button
                          onClick={() => deleteList(l.id)}
                          className="p-1.5 text-[#8B857B] hover:text-[#C83E2B]"
                          title="Delete list"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                    {listWords.length === 0 ? (
                      <p className="text-xs text-[#8B857B]">Add words using the &ldquo;+ List&rdquo; selector in Browse Words.</p>
                    ) : (
                      <div className="divide-y divide-[#EFE9DE]">
                        {listWords.map((w) => (
                          <div key={w.id} className="py-2 flex items-center justify-between text-xs">
                            <span>
                              <strong className="jp-text text-[#1C1B19]">{w.japanese_word}</strong> — {w.english_meaning}
                            </span>
                            <button
                              onClick={() => removeFromList(l.id, w.id)}
                              className="text-[#8B857B] hover:text-[#C83E2B]"
                              title="Remove from list"
                            >
                              <X className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function VocabularyPage() {
  return (
    <AppShell>
      <Suspense fallback={<LoadingState message="Loading Vocabulary Studio..." />}>
        <VocabularyWorkspace />
      </Suspense>
    </AppShell>
  );
}
