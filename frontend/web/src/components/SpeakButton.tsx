"use client";

import React, { useState } from "react";
import { Volume2 } from "lucide-react";

export function speakJapanese(text: string, rate = 1.0) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = "ja-JP";
  utter.rate = rate;
  const voices = window.speechSynthesis.getVoices();
  const jaVoice = voices.find((v) => v.lang.toLowerCase().startsWith("ja"));
  if (jaVoice) utter.voice = jaVoice;
  window.speechSynthesis.speak(utter);
}

export function SpeakButton({
  text,
  slow = false,
  label,
}: {
  text: string;
  slow?: boolean;
  label?: string;
}) {
  const [playing, setPlaying] = useState(false);

  const handleClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    setPlaying(true);
    speakJapanese(text, slow ? 0.7 : 1.0);
    setTimeout(() => setPlaying(false), 1200);
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      className="inline-flex items-center gap-1.5 rounded-md border border-[#E5DDD0] bg-[#FAF7F2] px-2.5 py-1 text-xs font-medium text-[#1C1B19] hover:bg-[#F2ECE2] transition"
      title={slow ? "Play slow Japanese TTS" : "Play Japanese TTS"}
    >
      <Volume2 className={`h-3.5 w-3.5 ${playing ? "text-[#C83E2B]" : "text-[#5F5A52]"}`} />
      {label || (slow ? "Slow" : "Listen")}
    </button>
  );
}
