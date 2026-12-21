"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { BookOpen, Info, Plus, Send, Sparkles, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { VerificationBadge } from "@/components/SourceBadge";
import { ErrorBanner, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

const MODES = [
  { key: "explain", label: "Explain", desc: "Simple English explanations + GENKI examples" },
  { key: "ask", label: "Ask", desc: "Q&A grounded in GENKI textbook citations" },
  { key: "conversation", label: "Conversation", desc: "Level-adapted Japanese dialogue practice" },
  { key: "test_me", label: "Test Me", desc: "Interactive quiz without spoiling the answer" },
  { key: "correct_me", label: "Correct Me", desc: "Fair Japanese sentence review & alternatives" },
] as const;

type SenseiMode = (typeof MODES)[number]["key"];

function SenseiWorkspace() {
  const { user, loading: authLoading } = useAuth();
  const searchParams = useSearchParams();
  const initialMode = (searchParams.get("mode") as SenseiMode) || "explain";
  const initialLessonId = searchParams.get("lessonId") || "";
  const initialPrompt = searchParams.get("prompt") || "";

  const [mode, setMode] = useState<SenseiMode>(initialMode);
  const [lessonId, setLessonId] = useState<string>(initialLessonId);
  const [lessons, setLessons] = useState<any[]>([]);
  const [aiStatus, setAiStatus] = useState<any>(null);
  const [conversations, setConversations] = useState<any[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState(initialPrompt);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadConversations = async () => {
    const convRes = await apiFetch("/sensei/conversations");
    setConversations(convRes.conversations || []);
  };

  const loadMeta = async () => {
    try {
      const [statusRes, lesRes, convRes] = await Promise.all([
        apiFetch("/sensei/status"),
        apiFetch("/library/lessons?track=conversation_grammar"),
        apiFetch("/sensei/conversations"),
      ]);
      setAiStatus(statusRes);
      setLessons(lesRes.lessons || []);
      setConversations(convRes.conversations || []);
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    loadMeta();
  }, [authLoading, user]);

  const loadConversation = async (id: string) => {
    setActiveConvId(id);
    try {
      const res = await apiFetch(`/sensei/conversations/${id}`);
      setMode(res.mode);
      setLessonId(res.lesson_id || "");
      setMessages(res.messages || []);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const handleDeleteConv = async (id: string) => {
    await apiFetch(`/sensei/conversations/${id}`, { method: "DELETE" });
    if (activeConvId === id) {
      setActiveConvId(null);
      setMessages([]);
    }
    loadMeta();
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || sending) return;
    setError(null);
    const promptText = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { id: `tmp-${Date.now()}`, role: "user", content: promptText }]);
    setSending(true);
    try {
      const res = await apiFetch("/sensei/chat", {
        method: "POST",
        body: JSON.stringify({
          mode,
          message: promptText,
          lesson_id: lessonId || null,
          conversation_id: activeConvId,
        }),
      });
      setActiveConvId(res.conversation_id);
      setMessages((prev) => [...prev, res.message]);
      await loadConversations();
    } catch (e: any) {
      setError(e.message || "Sensei request failed.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#2B4A6F]">RAG-Grounded Japanese Tutor</p>
          <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">AI Sensei <span className="jp-text text-xl text-[#8B857B] font-normal">先生</span></h1>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={lessonId}
            onChange={(e) => setLessonId(e.target.value)}
            className="rounded-lg border border-[#E5DDD0] bg-white px-3 py-2 text-xs text-[#1C1B19]"
          >
            <option value="">All GENKI I Lessons (RAG)</option>
            {lessons.map((l) => (
              <option key={l.id} value={l.id}>
                {l.lesson_number === 0 ? "Greetings" : `Lesson ${l.lesson_number}: ${l.title_en}`}
              </option>
            ))}
          </select>
          <button
            onClick={() => {
              setActiveConvId(null);
              setMessages([]);
            }}
            className="btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1"
          >
            <Plus className="h-3.5 w-3.5" /> New Chat
          </button>
        </div>
      </div>

      {/* Honest AI Configuration Status */}
      {aiStatus && !aiStatus.configured && (
        <div className="rounded-xl border border-[#2B4A6F]/25 bg-[#2B4A6F]/6 p-4 flex items-start gap-3">
          <Info className="h-5 w-5 text-[#2B4A6F] shrink-0 mt-0.5" />
          <div className="text-xs text-[#233954] space-y-1">
            <p className="font-semibold">Cloud LLM API Key Not Configured — Textbook RAG Retrieval Active</p>
            <p>{aiStatus.setup_hint}</p>
          </div>
        </div>
      )}

      {/* 5 Mode Selector */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
        {MODES.map((m) => (
          <button
            key={m.key}
            onClick={() => setMode(m.key)}
            className={`text-left rounded-xl p-3 border transition ${
              mode === m.key
                ? "border-[#C83E2B] bg-[#C83E2B]/8"
                : "border-[#E5DDD0] bg-white hover:bg-[#FAF7F2]"
            }`}
          >
            <p className={`text-xs font-semibold ${mode === m.key ? "text-[#A63121]" : "text-[#1C1B19]"}`}>
              {m.label}
            </p>
            <p className="text-[11px] text-[#5F5A52] mt-0.5 line-clamp-2">{m.desc}</p>
          </button>
        ))}
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Saved Conversations */}
        <div className="paper-card p-4 space-y-2 max-h-[540px] overflow-y-auto">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#8B857B] px-2 pb-1">
            Conversations
          </p>
          {conversations.length === 0 ? (
            <p className="text-xs text-[#8B857B] px-2 py-4">Your saved Sensei sessions will appear here.</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                className={`group flex items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs cursor-pointer ${
                  activeConvId === c.id ? "bg-[#F2ECE2] font-medium text-[#1C1B19]" : "hover:bg-[#FAF7F2] text-[#46423C]"
                }`}
                onClick={() => loadConversation(c.id)}
              >
                <span className="truncate">{c.title}</span>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDeleteConv(c.id);
                  }}
                  className="opacity-0 group-hover:opacity-100 text-[#8B857B] hover:text-[#C83E2B]"
                  title="Delete conversation"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>

        {/* Chat Stream */}
        <div className="lg:col-span-3 paper-card flex flex-col h-[560px]">
          <div className="flex-1 overflow-y-auto p-5 space-y-4">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto space-y-3">
                <Sparkles className="h-7 w-7 text-[#C83E2B]" />
                <h2 className="font-editorial text-xl text-[#1C1B19]">Ask Sensei anything about GENKI I</h2>
                <p className="text-xs text-[#5F5A52]">
                  Try: &ldquo;Explain X は Y です and question particle か&rdquo;, &ldquo;What is the difference between これ and この?&rdquo;, or switch to Correct Me and submit a Japanese sentence.
                </p>
                <div className="flex flex-wrap justify-center gap-2 pt-2">
                  {[
                    "Explain X は Y です in Lesson 1",
                    "How do これ and この differ in Lesson 2?",
                    "Correct my sentence: わたしわ だいがくのがくせいです。",
                  ].map((q) => (
                    <button
                      key={q}
                      onClick={() => setInput(q)}
                      className="btn-secondary px-3 py-1.5 text-xs"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
                  <div
                    className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                      m.role === "user"
                        ? "bg-[#1C1B19] text-white"
                        : "bg-[#FAF7F2] border border-[#E5DDD0] text-[#1C1B19]"
                    }`}
                  >
                    {m.content}
                  </div>
                  {m.citations?.length > 0 && (
                    <div className="mt-2 max-w-[88%] space-y-1.5">
                      <p className="text-[11px] font-medium uppercase tracking-wider text-[#8B857B] flex items-center gap-1">
                        <BookOpen className="h-3 w-3" /> Grounded GENKI Textbook Citations
                      </p>
                      <div className="flex flex-wrap gap-2">
                        {m.citations.map((c: any, idx: number) => (
                          <div
                            key={idx}
                            className="rounded-lg border border-[#E5DDD0] bg-white px-2.5 py-1.5 text-[11px] flex items-center gap-2"
                          >
                            <span className="font-medium text-[#1C1B19]">
                              {c.lesson_title} · {c.book_page ? `Book p.${c.book_page}` : `PDF p.${c.pdf_page}`}
                            </span>
                            <VerificationBadge status={c.verification_status} />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <form onSubmit={handleSend} className="p-4 border-t border-[#E5DDD0] flex items-center gap-2.5">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={`Message AI Sensei in ${mode.replace("_", " ")} mode...`}
              className="flex-1 rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3.5 py-2.5 text-sm focus:border-[#C83E2B] focus:outline-none"
            />
            <button type="submit" disabled={sending || !input.trim()} className="btn-primary px-4 py-2.5 text-sm inline-flex items-center gap-1.5">
              <Send className="h-4 w-4" /> {sending ? "Thinking..." : "Send"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

export default function SenseiPage() {
  return (
    <AppShell>
      <Suspense fallback={<LoadingState message="Loading AI Sensei..." />}>
        <SenseiWorkspace />
      </Suspense>
    </AppShell>
  );
}
