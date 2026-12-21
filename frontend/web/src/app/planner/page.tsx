"use client";

import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default function StudyPlannerPage() {
  const { user, loading: authLoading } = useAuth();
  const [plan, setPlan] = useState<any>(null);
  const [blocks, setBlocks] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/study-plan");
      setPlan(res.plan);
      setBlocks(res.blocks || []);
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

  const toggleDay = (day: string) => {
    setPlan((prev: any) => {
      const days: string[] = prev.study_days || [];
      return {
        ...prev,
        study_days: days.includes(day) ? days.filter((d) => d !== day) : [...days, day],
      };
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const total =
        Number(plan.vocab_minutes) +
        Number(plan.lesson_minutes) +
        Number(plan.grammar_minutes) +
        Number(plan.exercise_minutes) +
        Number(plan.listening_speaking_minutes);
      const res = await apiFetch("/study-plan", {
        method: "PUT",
        body: JSON.stringify({ ...plan, daily_target_minutes: Math.max(10, total) }),
      });
      setBlocks(res.blocks || []);
      setNotice(`Study plan saved (${res.daily_target_minutes} minutes/day).`);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Daily Study Rhythm</p>
          <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">Personal Study Planner</h1>
          <p className="text-sm text-[#5F5A52] mt-1">
            Default recommendation: 60 minutes daily (10m vocabulary, 15m lesson, 15m grammar, 10m exercises, 10m listening/speaking).
          </p>
        </div>

        {error && <ErrorBanner message={error} />}
        {notice && <SuccessBanner message={notice} />}
        {loading && <LoadingState message="Loading your study plan..." />}

        {plan && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <form onSubmit={handleSave} className="lg:col-span-2 paper-card p-6 space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-[#46423C] mb-1.5">Target JLPT Level</label>
                  <select
                    value={plan.target_jlpt_level}
                    onChange={(e) => setPlan({ ...plan, target_jlpt_level: e.target.value })}
                    className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3 py-2 text-sm"
                  >
                    <option value="N5">JLPT N5 (GENKI I)</option>
                    <option value="N4">JLPT N4 (GENKI I + II)</option>
                    <option value="N3">JLPT N3</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#46423C] mb-1.5">Current GENKI I Lesson</label>
                  <select
                    value={plan.current_lesson_number}
                    onChange={(e) => setPlan({ ...plan, current_lesson_number: Number(e.target.value) })}
                    className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3 py-2 text-sm"
                  >
                    <option value={0}>Greetings</option>
                    {Array.from({ length: 12 }, (_, i) => i + 1).map((n) => (
                      <option key={n} value={n}>Lesson {n}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-[#46423C] mb-2">Study Days</label>
                <div className="flex flex-wrap gap-2">
                  {DAYS.map((d) => {
                    const on = (plan.study_days || []).includes(d);
                    return (
                      <button
                        type="button"
                        key={d}
                        onClick={() => toggleDay(d)}
                        className={`px-3.5 py-1.5 rounded-lg text-xs font-medium border ${
                          on ? "bg-[#1C1B19] text-white border-[#1C1B19]" : "bg-white border-[#E5DDD0] text-[#5F5A52]"
                        }`}
                      >
                        {d}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="space-y-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#8B857B]">
                  Daily Allocation (Total: {plan.vocab_minutes + plan.lesson_minutes + plan.grammar_minutes + plan.exercise_minutes + plan.listening_speaking_minutes} mins)
                </p>
                {[
                  { key: "vocab_minutes", label: "Vocabulary & SRS" },
                  { key: "lesson_minutes", label: "Textbook Lesson" },
                  { key: "grammar_minutes", label: "Grammar Study" },
                  { key: "exercise_minutes", label: "Practice Exercises" },
                  { key: "listening_speaking_minutes", label: "Listening & Speaking" },
                ].map((item) => (
                  <div key={item.key} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="text-[#1C1B19]">{item.label}</span>
                      <span className="font-medium text-[#C83E2B]">{plan[item.key]} min</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={60}
                      step={5}
                      value={plan[item.key]}
                      onChange={(e) => setPlan({ ...plan, [item.key]: Number(e.target.value) })}
                      className="w-full accent-[#C83E2B]"
                    />
                  </div>
                ))}
              </div>

              <button type="submit" disabled={saving} className="btn-primary px-5 py-2.5 text-sm inline-flex items-center gap-2">
                <Save className="h-4 w-4" /> {saving ? "Saving..." : "Save Study Plan"}
              </button>
            </form>

            <div className="paper-card p-6 space-y-4">
              <h2 className="font-editorial text-xl text-[#1C1B19]">Generated Daily Schedule</h2>
              <div className="space-y-3">
                {blocks.map((b) => (
                  <div key={b.key} className="rounded-lg bg-[#FAF7F2] border border-[#E5DDD0] p-3.5">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-medium text-[#1C1B19]">{b.title}</p>
                      <span className="text-xs font-semibold text-[#C83E2B]">{b.minutes}m</span>
                    </div>
                    <p className="text-xs text-[#5F5A52] mt-1">{b.subtitle}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
