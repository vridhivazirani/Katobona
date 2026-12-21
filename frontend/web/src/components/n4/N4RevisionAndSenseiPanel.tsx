"use client";

import React, { useEffect, useState } from "react";
import { BookOpen, Check, Info, Send, Sparkles, X } from "lucide-react";
import { SpeakButton } from "@/components/SpeakButton";
import { EmptyState, SuccessBanner } from "@/components/StateViews";
import { apiFetch } from "@/lib/api";

const SENSEI_MODES = [
  { key: "explain_kanji", label: "Explain Kanji" },
  { key: "compare_kanji", label: "Compare Kanji" },
  { key: "explain_vocabulary", label: "Explain Vocabulary" },
  { key: "generate_examples", label: "Generate Examples" },
  { key: "test_me", label: "Test Me" },
  { key: "correct_writing", label: "Correct My Writing" },
  { key: "memory_tricks", label: "Memory Tricks" },
] as const;

export function N4RevisionPanel() {
  const [data, setData] = useState<any>(null);
  const [queue, setQueue] = useState<any[]>([]);
  const [revealed, setRevealed] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [startedAt, setStartedAt] = useState(Date.now());

  const load = async () => {
    const res = await apiFetch("/n4-kanji/revisions");
    setData(res);
    setQueue(res.due_today || []);
    setRevealed(false);
    setStartedAt(Date.now());
  };

  useEffect(() => {
    load();
  }, []);

  const current = queue[0];

  const grade = async (isCorrect: boolean) => {
    if (!current) return;
    const res = await apiFetch("/n4-kanji/revisions/submit", {
      method: "POST",
      body: JSON.stringify({
        review_id: current.id,
        is_correct: isCorrect,
        response_time_ms: Math.min(120000, Date.now() - startedAt),
        confidence: isCorrect ? 4 : 2,
      }),
    });
    setNotice(`Scheduled 「${current.character}」 (${current.skill_dimension}) next in ${res.interval_days} day(s).`);
    setQueue((prev) => prev.slice(1));
    setRevealed(false);
    setStartedAt(Date.now());
  };

  if (!data) return <div className="paper-card p-8 text-center text-sm text-[#5F5A52]">Loading N4 Smart Revision...</div>;

  return (
    <div className="space-y-5">
      {notice && <SuccessBanner message={notice} />}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {[
          { label: "Due Today", val: data.summary.due_today_count, cls: "text-[#C83E2B]" },
          { label: "Overdue", val: data.summary.overdue_count, cls: "text-[#A63121]" },
          { label: "Difficult Kanji", val: data.summary.difficult_count, cls: "text-amber-700" },
          { label: "Recently Learned", val: data.summary.recently_learned_count, cls: "text-[#2B4A6F]" },
          { label: "Mastered N4", val: data.summary.mastered_count, cls: "text-[#3A6B4C]" },
        ].map((s) => (
          <div key={s.label} className="paper-card p-4">
            <p className="text-xs text-[#5F5A52]">{s.label}</p>
            <p className={`font-editorial text-2xl mt-1 ${s.cls}`}>{s.val}</p>
          </div>
        ))}
      </div>

      {current ? (
        <div className="paper-card p-8 max-w-lg mx-auto text-center space-y-5">
          <p className="text-xs uppercase tracking-wider text-[#8B857B]">
            Skill: {current.skill_dimension} · GENKI II Lesson {current.lesson_number} (p.{current.book_page_label}) · {queue.length} left
          </p>
          <p className="jp-text text-7xl text-[#1C1B19] py-2">{current.character}</p>
          <div className="flex justify-center">
            <SpeakButton text={current.character} />
          </div>
          {!revealed ? (
            <button onClick={() => setRevealed(true)} className="btn-primary px-6 py-2.5 text-sm">
              Reveal Meaning &amp; Readings
            </button>
          ) : (
            <div className="pt-4 border-t border-[#EFE9DE] space-y-3">
              <p className="font-editorial text-2xl text-[#1C1B19]">{current.meaning_en}</p>
              <p className="text-xs text-[#5F5A52] jp-text">
                On&apos;yomi: {current.onyomi || "—"} · Kun&apos;yomi: {current.kunyomi || "—"}
              </p>
              <div className="flex justify-center gap-3 pt-2">
                <button onClick={() => grade(false)} className="btn-secondary px-5 py-2 text-xs text-[#C83E2B] inline-flex items-center gap-1">
                  <X className="h-3.5 w-3.5" /> Missed
                </button>
                <button onClick={() => grade(true)} className="btn-primary px-5 py-2 text-xs inline-flex items-center gap-1">
                  <Check className="h-3.5 w-3.5" /> Recalled
                </button>
              </div>
            </div>
          )}
        </div>
      ) : (
        <EmptyState
          title="No N4 Kanji revisions due right now"
          description={
            data.summary.total_tracked === 0
              ? "Study kanji cards, practice handwriting, or take an N4 quiz to start your spaced-repetition schedule."
              : `Tracking ${data.summary.total_tracked} N4 skill cards. Difficult kanji automatically reappear sooner.`
          }
          action={
            data.upcoming?.length > 0 ? (
              <button
                onClick={() => {
                  setQueue(data.upcoming.slice(0, 10));
                  setRevealed(false);
                  setStartedAt(Date.now());
                }}
                className="btn-secondary px-4 py-2 text-xs"
              >
                Practice Upcoming Early ({Math.min(10, data.upcoming.length)})
              </button>
            ) : undefined
          }
        />
      )}
    </div>
  );
}

export function N4KanjiSenseiPanel({ focusKanji }: { focusKanji?: any | null }) {
  const [mode, setMode] = useState<string>("explain_kanji");
  const [input, setInput] = useState(
    focusKanji ? `Explain GENKI II N4 kanji ${focusKanji.character} (${focusKanji.meaning_en}) and its vocabulary.` : ""
  );
  const [messages, setMessages] = useState<any[]>([]);
  const [aiStatus, setAiStatus] = useState<any>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    apiFetch("/n4-kanji/sensei/status").then(setAiStatus).catch(() => {});
  }, []);

  useEffect(() => {
    if (focusKanji) {
      setInput(`Explain GENKI II N4 kanji ${focusKanji.character} (${focusKanji.meaning_en}) and its readings.`);
    }
  }, [focusKanji?.id]);

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || sending) return;
    const text = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setSending(true);
    try {
      const res = await apiFetch("/n4-kanji/sensei", {
        method: "POST",
        body: JSON.stringify({
          mode,
          message: text,
          kanji_id: focusKanji?.id || null,
        }),
      });
      setMessages((prev) => [...prev, { role: "assistant", content: res.content, citations: res.citations }]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-4">
      {aiStatus && !aiStatus.configured && (
        <div className="rounded-xl border border-[#2B4A6F]/25 bg-[#2B4A6F]/6 p-4 flex items-start gap-3 text-xs text-[#233954]">
          <Info className="h-5 w-5 text-[#2B4A6F] shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Cloud LLM API Key Not Configured — GENKI II N4 Textbook Retrieval Active</p>
            <p className="mt-0.5">{aiStatus.setup_hint}</p>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {SENSEI_MODES.map((m) => (
          <button
            key={m.key}
            onClick={() => setMode(m.key)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
              mode === m.key ? "border-[#C83E2B] bg-[#C83E2B]/10 text-[#A63121]" : "border-[#E5DDD0] bg-white text-[#46423C]"
            }`}
          >
            {m.label}
          </button>
        ))}
      </div>

      <div className="paper-card flex flex-col h-[460px]">
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto space-y-3">
              <Sparkles className="h-6 w-6 text-[#C83E2B]" />
              <p className="font-editorial text-xl text-[#1C1B19]">AI Kanji Sensei (JLPT N4)</p>
              <p className="text-xs text-[#5F5A52]">
                Grounded directly in your uploaded GENKI II Third Edition textbook (Kanji #146–#317).
              </p>
              <div className="flex flex-wrap justify-center gap-2">
                {[
                  "Compare 料 and 理 from Lesson 13",
                  "Explain 物 (thing) readings and compounds",
                  "Give a memory trick for 試験 (exam)",
                ].map((q) => (
                  <button key={q} onClick={() => setInput(q)} className="btn-secondary px-3 py-1.5 text-xs">
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m, idx) => (
              <div key={idx} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
                <div
                  className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                    m.role === "user" ? "bg-[#1C1B19] text-white" : "bg-[#FAF7F2] border border-[#E5DDD0] text-[#1C1B19]"
                  }`}
                >
                  {m.content}
                </div>
                {m.citations?.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5 max-w-[88%]">
                    {m.citations.map((c: any, ci: number) => (
                      <span key={ci} className="inline-flex items-center gap-1 rounded-md border border-[#E5DDD0] bg-white px-2.5 py-1 text-[11px] text-[#1C1B19]">
                        <BookOpen className="h-3 w-3 text-[#C83E2B]" />
                        <strong className="jp-text">{c.character}</strong> · GENKI II L{c.lesson_number} p.{c.book_page}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <form onSubmit={send} className="p-4 border-t border-[#E5DDD0] flex items-center gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={`Ask AI Kanji Sensei (${mode.replace("_", " ")})...`}
            className="flex-1 rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3.5 py-2.5 text-sm"
          />
          <button type="submit" disabled={sending || !input.trim()} className="btn-primary px-4 py-2.5 text-sm inline-flex items-center gap-1.5">
            <Send className="h-4 w-4" /> {sending ? "..." : "Send"}
          </button>
        </form>
      </div>
    </div>
  );
}
