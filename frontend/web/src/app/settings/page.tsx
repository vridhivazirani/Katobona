"use client";

import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/context/AuthContext";
import { ErrorBanner, SuccessBanner } from "@/components/StateViews";
import { apiFetch } from "@/lib/api";

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState("");
  const [level, setLevel] = useState("");
  const [showFurigana, setShowFurigana] = useState(true);
  const [showRomaji, setShowRomaji] = useState(false);
  const [tutorLevel, setTutorLevel] = useState<"beginner" | "elementary" | "intermediate">("beginner");
  const [aiStatus, setAiStatus] = useState<any>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    setFullName(user.full_name);
    setLevel(user.current_level);
    setShowFurigana(user.preferences.show_furigana);
    setShowRomaji(user.preferences.show_romaji);
    setTutorLevel(user.preferences.ai_tutor_level);
    apiFetch("/sensei/status").then(setAiStatus).catch(() => {});
  }, [user]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/auth/profile", {
        method: "PATCH",
        body: JSON.stringify({ full_name: fullName, current_level: level }),
      });
      await apiFetch("/auth/preferences", {
        method: "PATCH",
        body: JSON.stringify({
          show_furigana: showFurigana,
          show_romaji: showRomaji,
          ai_tutor_level: tutorLevel,
        }),
      });
      await refreshUser();
      setNotice("Profile and learning preferences saved.");
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6 max-w-2xl">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Account &amp; Learning Preferences</p>
          <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">Settings</h1>
        </div>

        {error && <ErrorBanner message={error} />}
        {notice && <SuccessBanner message={notice} />}

        <form onSubmit={handleSave} className="paper-card p-6 space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-[#46423C] mb-1.5">Full Name</label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3.5 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#46423C] mb-1.5">Current Learning Level</label>
              <input
                type="text"
                value={level}
                onChange={(e) => setLevel(e.target.value)}
                className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3.5 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#46423C] mb-1.5">AI Sensei Teaching Level</label>
            <select
              value={tutorLevel}
              onChange={(e) => setTutorLevel(e.target.value as any)}
              className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3.5 py-2 text-sm"
            >
              <option value="beginner">Beginner (GENKI I Lessons 1–6)</option>
              <option value="elementary">Elementary (GENKI I Lessons 7–12)</option>
              <option value="intermediate">Intermediate (GENKI II+)</option>
            </select>
          </div>

          <div className="space-y-3 pt-2">
            <label className="flex items-center gap-3 text-sm text-[#1C1B19] cursor-pointer">
              <input
                type="checkbox"
                checked={showFurigana}
                onChange={(e) => setShowFurigana(e.target.checked)}
                className="accent-[#C83E2B]"
              />
              Display Furigana / Kana readings for kanji by default
            </label>
            <label className="flex items-center gap-3 text-sm text-[#1C1B19] cursor-pointer">
              <input
                type="checkbox"
                checked={showRomaji}
                onChange={(e) => setShowRomaji(e.target.checked)}
                className="accent-[#C83E2B]"
              />
              Show Romaji guides in lessons &amp; AI Sensei replies
            </label>
          </div>

          <button type="submit" className="btn-primary px-5 py-2.5 text-sm inline-flex items-center gap-2">
            <Save className="h-4 w-4" /> Save Changes
          </button>
        </form>

        {aiStatus && (
          <div className="paper-card p-6 space-y-2 text-xs text-[#46423C]">
            <h2 className="font-editorial text-lg text-[#1C1B19]">Backend AI &amp; Speech Integration Status</h2>
            <p>
              <strong>LLM Provider:</strong>{" "}
              {aiStatus.configured ? `${aiStatus.provider} (${aiStatus.model})` : "Not configured (Textbook RAG active)"}
            </p>
            <p><strong>TTS / STT:</strong> {aiStatus.tts_provider} / {aiStatus.stt_provider}</p>
            {aiStatus.setup_hint && <p className="text-[#2B4A6F] pt-1">{aiStatus.setup_hint}</p>}
          </div>
        )}
      </div>
    </AppShell>
  );
}
