"use client";

import React, { useEffect, useRef, useState } from "react";
import { CheckCircle2, Eraser, Eye, EyeOff, Info, Play, RotateCcw, StepForward, Undo2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface StrokePath {
  index: number;
  d: string;
  start_x: number;
  start_y: number;
  end_x: number;
  end_y: number;
}

interface StrokeData {
  stroke_count: number;
  view_box: string;
  stroke_paths: StrokePath[];
  source_name: string;
  source_url?: string | null;
  is_verified: boolean;
}

interface Point {
  x: number;
  y: number;
}

export function StrokeAnimatorCanvas({
  kanjiId,
  character,
  strokeData,
  evaluateEndpoint = "/n4-kanji/writing/evaluate",
  onEvaluated,
}: {
  kanjiId: string;
  character: string;
  strokeData: StrokeData | null;
  evaluateEndpoint?: string;
  onEvaluated?: (res: any) => void;
}) {
  const [visibleStrokes, setVisibleStrokes] = useState<number>(strokeData?.stroke_count || 0);
  const [animating, setAnimating] = useState(false);
  const [showGuide, setShowGuide] = useState(true);
  const [showNumbers, setShowNumbers] = useState(true);

  // Drawing state (pointer events for mouse, touch, stylus)
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const strokesRef = useRef<Array<{ points: Point[] }>>([]);
  const drawingRef = useRef(false);
  const [drawnCount, setDrawnCount] = useState(0);
  const [startedAt, setStartedAt] = useState(Date.now());
  const [evaluating, setEvaluating] = useState(false);
  const [evalResult, setEvalResult] = useState<any>(null);

  const CANVAS_SIZE = 260;

  useEffect(() => {
    setVisibleStrokes(strokeData?.stroke_count || 0);
    setAnimating(false);
    clearCanvas();
    setEvalResult(null);
    setStartedAt(Date.now());
  }, [kanjiId]);

  const redrawCanvas = () => {
    const c = canvasRef.current;
    if (!c) return;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.strokeStyle = "#1C1B19";
    ctx.lineWidth = 5;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (const st of strokesRef.current) {
      if (st.points.length < 2) continue;
      ctx.beginPath();
      ctx.moveTo(st.points[0].x, st.points[0].y);
      for (let i = 1; i < st.points.length; i++) {
        ctx.lineTo(st.points[i].x, st.points[i].y);
      }
      ctx.stroke();
    }
  };

  const clearCanvas = () => {
    strokesRef.current = [];
    setDrawnCount(0);
    setEvalResult(null);
    redrawCanvas();
  };

  const undoStroke = () => {
    strokesRef.current.pop();
    setDrawnCount(strokesRef.current.length);
    redrawCanvas();
  };

  const playAnimation = () => {
    if (!strokeData || strokeData.stroke_paths.length === 0) return;
    setAnimating(true);
    setVisibleStrokes(0);
    let step = 0;
    const timer = setInterval(() => {
      step += 1;
      setVisibleStrokes(step);
      if (step >= strokeData.stroke_paths.length) {
        clearInterval(timer);
        setAnimating(false);
      }
    }, 520);
  };

  const stepNextStroke = () => {
    if (!strokeData) return;
    setVisibleStrokes((v) => (v >= strokeData.stroke_paths.length ? 1 : v + 1));
  };

  const getPoint = (e: React.PointerEvent<HTMLCanvasElement>): Point => {
    const rect = e.currentTarget.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * CANVAS_SIZE,
      y: ((e.clientY - rect.top) / rect.height) * CANVAS_SIZE,
    };
  };

  const onPointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    drawingRef.current = true;
    const pt = getPoint(e);
    strokesRef.current.push({ points: [pt] });
    setDrawnCount(strokesRef.current.length);
  };

  const onPointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawingRef.current) return;
    const pt = getPoint(e);
    const cur = strokesRef.current[strokesRef.current.length - 1];
    if (cur) {
      cur.points.push(pt);
      redrawCanvas();
    }
  };

  const onPointerUp = () => {
    drawingRef.current = false;
  };

  const submitEvaluation = async (selfPassed?: boolean) => {
    setEvaluating(true);
    try {
      const res = await apiFetch(evaluateEndpoint, {
        method: "POST",
        body: JSON.stringify({
          kanji_id: kanjiId,
          strokes: strokesRef.current,
          canvas_size: CANVAS_SIZE,
          self_passed: selfPassed ?? null,
          response_time_ms: Math.min(300000, Date.now() - startedAt),
        }),
      });
      setEvalResult(res);
      if (onEvaluated) onEvaluated(res);
    } finally {
      setEvaluating(false);
    }
  };

  const nextStrokeHint =
    strokeData && drawnCount < strokeData.stroke_paths.length
      ? strokeData.stroke_paths[drawnCount]
      : null;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Verified Stroke-Order Demonstration */}
        <div className="rounded-xl border border-[#E5DDD0] bg-[#FAF7F2] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold text-[#1C1B19]">Verified Stroke Order</p>
            {strokeData ? (
              <span className="text-[11px] text-[#3A6B4C] font-medium">
                {visibleStrokes}/{strokeData.stroke_count} strokes
              </span>
            ) : (
              <span className="text-[11px] text-amber-700">Unavailable</span>
            )}
          </div>

          {!strokeData || !strokeData.is_verified ? (
            <div className="h-[240px] flex flex-col items-center justify-center text-center px-4 gap-2 text-xs text-[#5F5A52]">
              <Info className="h-5 w-5 text-[#8B857B]" />
              <p>Verified stroke-order vector data is unavailable for 「{character}」.</p>
              <p className="text-[11px] text-[#8B857B]">Kotoba AI never fabricates stroke sequences.</p>
            </div>
          ) : (
            <>
              <div className="w-[220px] h-[220px] mx-auto bg-white rounded-xl border border-[#E5DDD0] relative flex items-center justify-center">
                <svg viewBox={strokeData.view_box} className="w-full h-full p-2">
                  {/* Editorial crosshair guides */}
                  <line x1="54.5" y1="0" x2="54.5" y2="109" stroke="#EFE9DE" strokeDasharray="3 3" strokeWidth="0.8" />
                  <line x1="0" y1="54.5" x2="109" y2="54.5" stroke="#EFE9DE" strokeDasharray="3 3" strokeWidth="0.8" />
                  {/* Ghost underlay */}
                  {strokeData.stroke_paths.map((s) => (
                    <path key={`g-${s.index}`} d={s.d} fill="none" stroke="#EAE3D7" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
                  ))}
                  {/* Active strokes */}
                  {strokeData.stroke_paths.slice(0, visibleStrokes).map((s, idx) => {
                    const isLatest = idx === visibleStrokes - 1;
                    return (
                      <g key={`a-${s.index}`}>
                        <path
                          d={s.d}
                          fill="none"
                          stroke={isLatest ? "#C83E2B" : "#1C1B19"}
                          strokeWidth="3.5"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                        {showNumbers && (
                          <text
                            x={s.start_x}
                            y={s.start_y}
                            fontSize="6.5"
                            fill={isLatest ? "#C83E2B" : "#2B4A6F"}
                            fontWeight="700"
                          >
                            {s.index}
                          </text>
                        )}
                      </g>
                    );
                  })}
                </svg>
              </div>
              <div className="flex flex-wrap items-center justify-center gap-2">
                <button onClick={playAnimation} disabled={animating} className="btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1">
                  <Play className="h-3.5 w-3.5" /> {animating ? "Playing..." : "Animate"}
                </button>
                <button onClick={stepNextStroke} className="btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1">
                  <StepForward className="h-3.5 w-3.5" /> Step
                </button>
                <button onClick={() => setShowNumbers(!showNumbers)} className="btn-secondary px-2.5 py-1.5 text-xs">
                  {showNumbers ? "Hide #" : "Show #"}
                </button>
              </div>
              <p className="text-[10px] text-center text-[#8B857B]">Source: {strokeData.source_name}</p>
            </>
          )}
        </div>

        {/* Interactive Tracing & Handwriting Canvas */}
        <div className="rounded-xl border border-[#E5DDD0] bg-[#FAF7F2] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold text-[#1C1B19]">Handwriting &amp; Trace Canvas</p>
            <span className="text-[11px] text-[#5F5A52]">
              Drawn: {drawnCount} {strokeData ? `/ ${strokeData.stroke_count}` : "strokes"}
            </span>
          </div>

          <div className="w-[260px] h-[260px] mx-auto relative rounded-xl border border-dashed border-[#CBBFA9] bg-white overflow-hidden">
            {showGuide && strokeData && (
              <svg viewBox={strokeData.view_box} className="absolute inset-0 w-full h-full pointer-events-none">
                <line x1="54.5" y1="0" x2="54.5" y2="109" stroke="#F2ECE2" strokeDasharray="3 3" strokeWidth="0.8" />
                <line x1="0" y1="54.5" x2="109" y2="54.5" stroke="#F2ECE2" strokeDasharray="3 3" strokeWidth="0.8" />
                {strokeData.stroke_paths.map((s) => (
                  <path key={`tr-${s.index}`} d={s.d} fill="none" stroke="#E5DDD0" strokeWidth="3.2" strokeLinecap="round" />
                ))}
                {nextStrokeHint && (
                  <>
                    <path d={nextStrokeHint.d} fill="none" stroke="#C83E2B" strokeOpacity="0.45" strokeWidth="4" strokeLinecap="round" />
                    <circle cx={nextStrokeHint.start_x} cy={nextStrokeHint.start_y} r="3.5" fill="#C83E2B" />
                  </>
                )}
              </svg>
            )}
            <canvas
              ref={canvasRef}
              width={CANVAS_SIZE}
              height={CANVAS_SIZE}
              onPointerDown={onPointerDown}
              onPointerMove={onPointerMove}
              onPointerUp={onPointerUp}
              onPointerLeave={onPointerUp}
              className="relative z-10 w-full h-full touch-none cursor-crosshair"
            />
          </div>

          <div className="flex flex-wrap items-center justify-center gap-2">
            <button onClick={() => setShowGuide(!showGuide)} className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1">
              {showGuide ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              {showGuide ? "Freehand" : "Trace Guide"}
            </button>
            <button onClick={undoStroke} disabled={drawnCount === 0} className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1">
              <Undo2 className="h-3.5 w-3.5" /> Undo
            </button>
            <button onClick={clearCanvas} className="btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1">
              <Eraser className="h-3.5 w-3.5" /> Retry
            </button>
            {strokeData ? (
              <button
                onClick={() => submitEvaluation()}
                disabled={evaluating || drawnCount === 0}
                className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1"
              >
                <CheckCircle2 className="h-3.5 w-3.5" /> {evaluating ? "Checking..." : "Evaluate Writing"}
              </button>
            ) : (
              <button
                onClick={() => submitEvaluation(true)}
                disabled={evaluating || drawnCount === 0}
                className="btn-primary px-3.5 py-1.5 text-xs"
              >
                Save Practice
              </button>
            )}
          </div>
        </div>
      </div>

      {evalResult && (
        <div
          className={`rounded-xl p-4 text-xs border space-y-1.5 ${
            evalResult.passed
              ? "bg-[#3A6B4C]/10 border-[#3A6B4C]/30 text-[#274B35]"
              : "bg-amber-50 border-amber-300 text-amber-900"
          }`}
        >
          <p className="font-semibold">{evalResult.feedback}</p>
          <p>
            Writing Mastery: <strong>{evalResult.writing_score}%</strong> (tracked separately from Recognition Mastery: {evalResult.recognition_score}%)
          </p>
          {evalResult.stroke_feedback?.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {evalResult.stroke_feedback.map((sf: any) => (
                <span
                  key={sf.stroke}
                  className={`px-2 py-0.5 rounded text-[11px] ${
                    sf.status === "good" ? "bg-[#3A6B4C]/15 text-[#274B35]" : "bg-[#C83E2B]/12 text-[#A63121]"
                  }`}
                >
                  #{sf.stroke}: {sf.score}%
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
