"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Clock, Play, RotateCcw, Volume2, XCircle } from "lucide-react";
import { speakJapanese } from "@/components/SpeakButton";
import { apiFetch } from "@/lib/api";

const QUIZ_TYPES = [
  { key: "recognition", label: "A. Recognition (Kanji → Meaning)" },
  { key: "reading", label: "B. Reading (On/Kun)" },
  { key: "meaning", label: "C. Meaning (English → Kanji)" },
  { key: "vocabulary", label: "D. Vocabulary" },
  { key: "sentence_completion", label: "E. Sentence Completion" },
  { key: "listening", label: "F. Listening" },
  { key: "writing", label: "G. Writing Input" },
  { key: "mixed", label: "Mixed Revision" },
  { key: "timed", label: "Timed Test (60s)" },
] as const;

export function N4QuizzesPanel({
  lessons,
  initialLessonNumber,
}: {
  lessons: any[];
  initialLessonNumber?: number | null;
}) {
  const [quizType, setQuizType] = useState<string>("recognition");
  const [lessonNum, setLessonNum] = useState<string>(initialLessonNumber ? String(initialLessonNumber) : "");
  const [questions, setQuestions] = useState<any[]>([]);
  const [idx, setIdx] = useState(0);
  const [typed, setTyped] = useState("");
  const [result, setResult] = useState<any>(null);
  const [score, setScore] = useState({ correct: 0, total: 0 });
  const [timeLeft, setTimeLeft] = useState(60);
  const [startedAt, setStartedAt] = useState(Date.now());
  const [loading, setLoading] = useState(false);

  const startQuiz = async (qType = quizType, lNum = lessonNum) => {
    setLoading(true);
    setResult(null);
    setTyped("");
    setIdx(0);
    setScore({ correct: 0, total: 0 });
    setTimeLeft(60);
    setStartedAt(Date.now());
    try {
      const qs = new URLSearchParams({ quiz_type: qType, count: "8" });
      if (lNum) qs.set("lesson_number", lNum);
      const res = await apiFetch(`/n4-kanji/quiz/generate?${qs.toString()}`);
      setQuestions(res.questions || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    startQuiz();
  }, []);

  useEffect(() => {
    if (quizType !== "timed" || questions.length === 0) return;
    const timer = setInterval(() => {
      setTimeLeft((t) => (t > 0 ? t - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [quizType, questions]);

  const currentQ = questions[idx];

  const submitAnswer = async (ans: string) => {
    if (!currentQ || !ans.trim() || result) return;
    const res = await apiFetch("/n4-kanji/quiz/submit", {
      method: "POST",
      body: JSON.stringify({
        kanji_id: currentQ.kanji_id,
        quiz_type: currentQ.quiz_type,
        prompt: currentQ.prompt,
        submitted_answer: ans.trim(),
        expected_answer: "",
        response_time_ms: Math.min(300000, Date.now() - startedAt),
      }),
    });
    setResult(res);
    setScore((s) => ({ correct: s.correct + (res.is_correct ? 1 : 0), total: s.total + 1 }));
  };

  const nextQuestion = () => {
    setIdx((p) => p + 1);
    setTyped("");
    setResult(null);
    setStartedAt(Date.now());
  };

  const finished = questions.length > 0 && (idx >= questions.length || (quizType === "timed" && timeLeft === 0));

  return (
    <div className="space-y-5">
      <div className="paper-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            {QUIZ_TYPES.map((qt) => (
              <button
                key={qt.key}
                onClick={() => {
                  setQuizType(qt.key);
                  startQuiz(qt.key, lessonNum);
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                  quizType === qt.key ? "border-[#C83E2B] bg-[#C83E2B]/10 text-[#A63121]" : "border-[#E5DDD0] bg-white text-[#46423C]"
                }`}
              >
                {qt.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2">
            <select
              value={lessonNum}
              onChange={(e) => {
                setLessonNum(e.target.value);
                startQuiz(quizType, e.target.value);
              }}
              className="rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3 py-1.5 text-xs"
            >
              <option value="">All Lessons (13–23)</option>
              {lessons.map((l) => (
                <option key={l.id} value={l.lesson_number}>
                  Lesson {l.lesson_number}: {l.title_en}
                </option>
              ))}
            </select>
            <button onClick={() => startQuiz()} className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1">
              <RotateCcw className="h-3.5 w-3.5" /> New Set
            </button>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="paper-card p-10 text-center text-sm text-[#5F5A52]">Generating adaptive GENKI II N4 quiz...</div>
      ) : finished ? (
        <div className="paper-card p-8 max-w-lg mx-auto text-center space-y-4">
          <p className="font-editorial text-2xl text-[#1C1B19]">Quiz Complete</p>
          <p className="text-sm text-[#5F5A52]">
            Score: <strong className="text-[#1C1B19]">{score.correct} / {score.total}</strong> ({score.total ? Math.round((score.correct / score.total) * 100) : 0}%)
          </p>
          <p className="text-xs text-[#8B857B]">
            Your N4 mastery metrics and SM-2+ spaced-repetition schedule have been updated.
          </p>
          <button onClick={() => startQuiz()} className="btn-primary px-5 py-2.5 text-xs inline-flex items-center gap-1.5">
            <Play className="h-3.5 w-3.5" /> Start Another Quiz
          </button>
        </div>
      ) : currentQ ? (
        <div className="paper-card p-6 sm:p-8 max-w-2xl mx-auto space-y-6">
          <div className="flex items-center justify-between text-xs text-[#8B857B]">
            <span>
              Question {idx + 1} / {questions.length} · GENKI II Lesson {currentQ.lesson_number} (p.{currentQ.book_page})
            </span>
            <div className="flex items-center gap-3">
              <span>Score: {score.correct}/{score.total}</span>
              {quizType === "timed" && (
                <span className="inline-flex items-center gap-1 font-semibold text-[#C83E2B]">
                  <Clock className="h-3.5 w-3.5" /> {timeLeft}s
                </span>
              )}
            </div>
          </div>

          <div className="text-center space-y-3 py-2">
            <p className="text-sm font-medium text-[#1C1B19]">{currentQ.prompt}</p>
            {currentQ.display_jp && (
              <p className={`jp-text text-[#1C1B19] font-medium ${currentQ.display_jp.length <= 2 ? "text-6xl py-3" : "text-xl bg-[#FAF7F2] rounded-xl p-4"}`}>
                {currentQ.display_jp}
              </p>
            )}
            {currentQ.audio_jp && (
              <button
                onClick={() => speakJapanese(currentQ.audio_jp, 0.85)}
                className="btn-primary px-5 py-2.5 text-xs inline-flex items-center gap-2"
              >
                <Volume2 className="h-4 w-4" /> Play Spoken Word
              </button>
            )}
          </div>

          {currentQ.options?.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {currentQ.options.map((opt: string, i: number) => (
                <button
                  key={i}
                  disabled={!!result}
                  onClick={() => submitAnswer(opt)}
                  className="btn-secondary p-4 text-sm jp-text text-left hover:border-[#C83E2B]"
                >
                  {opt}
                </button>
              ))}
            </div>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                submitAnswer(typed);
              }}
              className="space-y-3"
            >
              <input
                type="text"
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                disabled={!!result}
                placeholder="Type the target kanji character..."
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-4 py-3 text-base jp-text text-center"
              />
              <button type="submit" disabled={!!result || !typed.trim()} className="btn-primary w-full py-2.5 text-sm">
                Submit Answer
              </button>
            </form>
          )}

          {result && (
            <div
              className={`rounded-xl p-4 border space-y-2 text-xs ${
                result.is_correct ? "bg-[#3A6B4C]/10 border-[#3A6B4C]/30 text-[#274B35]" : "bg-[#C83E2B]/8 border-[#C83E2B]/30 text-[#7A2014]"
              }`}
            >
              <div className="flex items-center gap-2 font-semibold text-sm">
                {result.is_correct ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}
                <span>{result.is_correct ? "Correct!" : `Expected: 「${result.expected_answer}」`}</span>
              </div>
              <p>{result.explanation}</p>
              <div className="flex justify-end pt-1">
                <button onClick={nextQuestion} className="btn-primary px-4 py-1.5 text-xs">
                  {idx + 1 < questions.length ? "Next Question →" : "See Results"}
                </button>
              </div>
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}
