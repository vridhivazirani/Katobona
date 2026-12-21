"use client";

import React, { useEffect, useState } from "react";
import { Eye, EyeOff, Info, Mic, MicOff, Repeat, Volume2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { speakJapanese } from "@/components/SpeakButton";
import { ErrorBanner, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

export default function SpeakingListeningPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any>(null);
  const [revealedIds, setRevealedIds] = useState<Record<string, boolean>>({});
  const [repeatId, setRepeatId] = useState<string | null>(null);
  const [activePrompt, setActivePrompt] = useState<any>(null);
  const [transcript, setTranscript] = useState("");
  const [listeningMic, setListeningMic] = useState(false);
  const [feedback, setFeedback] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch("/speaking-listening/assets");
      setData(res);
      setActivePrompt(res.speaking_prompts?.[0] || null);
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

  const playTrack = (text: string, rate = 1.0, repeat = false) => {
    speakJapanese(text, rate);
    if (repeat) {
      setTimeout(() => speakJapanese(text, rate), 3500);
    }
  };

  const startSpeechRecognition = () => {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setError("Your browser does not support Web Speech Recognition. You can type what you said below to practice sentence checking.");
      return;
    }
    setError(null);
    const rec = new SpeechRec();
    rec.lang = "ja-JP";
    rec.interimResults = false;
    rec.onstart = () => setListeningMic(true);
    rec.onend = () => setListeningMic(false);
    rec.onerror = () => {
      setListeningMic(false);
      setError("Microphone capture was cancelled or unavailable. Check browser microphone permissions.");
    };
    rec.onresult = (ev: any) => {
      const spoken = ev.results?.[0]?.[0]?.transcript || "";
      setTranscript(spoken);
    };
    rec.start();
  };

  const submitSpeaking = async () => {
    if (!activePrompt || !transcript.trim()) return;
    try {
      const res = await apiFetch("/speaking-listening/attempt", {
        method: "POST",
        body: JSON.stringify({
          prompt_jp: activePrompt.target_jp,
          transcript_jp: transcript.trim(),
          duration_seconds: 15,
        }),
      });
      setFeedback(res);
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Audio &amp; Conversation Practice</p>
          <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">
            Speaking &amp; Listening Lab <span className="jp-text text-xl text-[#8B857B] font-normal">聞く・話す</span>
          </h1>
        </div>

        {error && <ErrorBanner message={error} />}
        {loading && <LoadingState message="Preparing Speaking & Listening Lab..." />}

        {data && (
          <>
            <div className="rounded-xl border border-[#2B4A6F]/25 bg-[#2B4A6F]/6 p-4 flex items-start gap-3 text-xs text-[#233954]">
              <Info className="h-5 w-5 text-[#2B4A6F] shrink-0 mt-0.5" />
              <div className="space-y-1">
                <p><strong>Official Textbook Audio:</strong> {data.official_audio_notice}</p>
                <p><strong>Pronunciation Accuracy Notice:</strong> {data.pronunciation_notice}</p>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* LISTENING LAB */}
              <section className="paper-card p-6 space-y-4">
                <div>
                  <h2 className="font-editorial text-xl text-[#1C1B19]">Listening Comprehension</h2>
                  <p className="text-xs text-[#5F5A52] mt-0.5">
                    GENKI I dialogue &amp; vocabulary tracks with normal/slow playback, repeat, and transcript reveal.
                  </p>
                </div>

                <div className="space-y-3">
                  {data.audio_assets.map((asset: any) => {
                    const revealed = !!revealedIds[asset.id];
                    return (
                      <div key={asset.id} className="rounded-xl border border-[#E5DDD0] bg-[#FAF7F2] p-4 space-y-3">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <span className="text-[11px] font-mono text-[#C83E2B]">{asset.track_code}</span>
                            <p className="text-sm font-medium text-[#1C1B19]">{asset.title}</p>
                            <p className="text-[11px] text-[#8B857B]">
                              {asset.source_type === "awaiting_official_audio"
                                ? "Official GENKI MP3 awaiting upload · Practice TTS active"
                                : asset.source_type}
                            </p>
                          </div>
                        </div>

                        <div className="flex flex-wrap gap-2">
                          <button
                            onClick={() => playTrack(asset.transcript_jp || "", 1.0)}
                            className="btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
                          >
                            <Volume2 className="h-3.5 w-3.5" /> Play (1.0x)
                          </button>
                          <button
                            onClick={() => playTrack(asset.transcript_jp || "", 0.68)}
                            className="btn-secondary px-3 py-1.5 text-xs"
                          >
                            Slow (0.7x)
                          </button>
                          <button
                            onClick={() => {
                              setRepeatId(asset.id);
                              playTrack(asset.transcript_jp || "", 0.9, true);
                              setTimeout(() => setRepeatId(null), 5000);
                            }}
                            className={`btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 ${
                              repeatId === asset.id ? "border-[#C83E2B] text-[#C83E2B]" : ""
                            }`}
                          >
                            <Repeat className="h-3.5 w-3.5" /> Repeat 2x
                          </button>
                          <button
                            onClick={() => setRevealedIds((p) => ({ ...p, [asset.id]: !p[asset.id] }))}
                            className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 ml-auto"
                          >
                            {revealed ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                            {revealed ? "Hide Transcript" : "Reveal Transcript"}
                          </button>
                        </div>

                        {revealed && (
                          <div className="pt-2 border-t border-[#E5DDD0] space-y-1">
                            <p className="jp-text text-sm text-[#1C1B19]">{asset.transcript_jp}</p>
                            <p className="text-xs text-[#5F5A52]">{asset.transcript_en}</p>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* SPEAKING LAB */}
              <section className="paper-card p-6 space-y-4">
                <div>
                  <h2 className="font-editorial text-xl text-[#1C1B19]">Speaking Practice</h2>
                  <p className="text-xs text-[#5F5A52] mt-0.5">
                    Respond aloud to GENKI I prompts using Japanese speech recognition.
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
                  {data.speaking_prompts.map((p: any) => (
                    <button
                      key={p.id}
                      onClick={() => {
                        setActivePrompt(p);
                        setTranscript("");
                        setFeedback(null);
                      }}
                      className={`px-3 py-1.5 rounded-lg text-xs border ${
                        activePrompt?.id === p.id ? "border-[#C83E2B] bg-[#C83E2B]/10 text-[#A63121]" : "border-[#E5DDD0] bg-white"
                      }`}
                    >
                      L{p.lesson_number}: {p.prompt_en.slice(0, 26)}...
                    </button>
                  ))}
                </div>

                {activePrompt && (
                  <div className="rounded-xl bg-[#FAF7F2] border border-[#E5DDD0] p-5 space-y-4">
                    <div>
                      <p className="text-[11px] font-medium text-[#C83E2B]">{activePrompt.book_ref}</p>
                      <p className="text-sm font-medium text-[#1C1B19] mt-1">{activePrompt.prompt_en}</p>
                      <p className="jp-text text-base text-[#46423C] mt-2">Model: {activePrompt.target_jp}</p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        onClick={startSpeechRecognition}
                        className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-2 ${
                          listeningMic ? "bg-[#C83E2B] text-white animate-pulse" : "btn-primary"
                        }`}
                      >
                        {listeningMic ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                        {listeningMic ? "Listening (ja-JP)..." : "Speak into Microphone"}
                      </button>
                      <button
                        onClick={() => speakJapanese(activePrompt.target_jp, 0.8)}
                        className="btn-secondary px-3 py-2 text-xs"
                      >
                        Hear Model Slow
                      </button>
                    </div>

                    <textarea
                      rows={2}
                      value={transcript}
                      onChange={(e) => setTranscript(e.target.value)}
                      placeholder="Captured Japanese transcript appears here (or type to test)..."
                      className="w-full rounded-lg border border-[#E5DDD0] bg-white px-3.5 py-2.5 text-sm jp-text"
                    />

                    <button
                      onClick={submitSpeaking}
                      disabled={!transcript.trim()}
                      className="btn-primary px-4 py-2 text-xs"
                    >
                      Check Transcript Match &amp; Log Session
                    </button>

                    {feedback && (
                      <div className="rounded-lg border border-[#E5DDD0] bg-white p-3.5 text-xs space-y-1">
                        <p className="font-semibold text-[#1C1B19]">
                          Lexical Match: {feedback.lexical_match_percent}%
                        </p>
                        <p className="text-[#46423C] leading-relaxed">{feedback.feedback}</p>
                      </div>
                    )}
                  </div>
                )}
              </section>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
