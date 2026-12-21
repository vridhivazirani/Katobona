"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Flag, RefreshCw, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { VerificationBadge } from "@/components/SourceBadge";
import { ErrorBanner, LoadingState, SuccessBanner } from "@/components/StateViews";
import { useAuth } from "@/context/AuthContext";
import { apiFetch, fetchAuthorizedImageBlobUrl } from "@/lib/api";

export default function OcrVerificationPage() {
  const { user, loading: authLoading } = useAuth();
  const [pages, setPages] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("needs_verification");
  const [selected, setSelected] = useState<any>(null);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [ocrText, setOcrText] = useState("");
  const [bookLabel, setBookLabel] = useState("");
  const [ocrPageInput, setOcrPageInput] = useState("90,91,92");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (imageUrl) URL.revokeObjectURL(imageUrl);
    };
  }, [imageUrl]);

  const loadPages = async (st = statusFilter) => {
    setLoading(true);
    setError(null);
    try {
      const qs = st ? `?verification_status=${st}&limit=60` : "?limit=60";
      const res = await apiFetch(`/library/pages${qs}`);
      const list = res.pages || [];
      setPages(list);
      if (list[0]) {
        selectPage(list[0]);
      } else {
        setSelected(null);
        setImageUrl(null);
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (authLoading || !user) return;
    loadPages(statusFilter);
  }, [statusFilter, authLoading, user]);

  const selectPage = async (page: any) => {
    setSelected(page);
    setOcrText(page.ocr_text || "");
    setBookLabel(page.book_page_label || "");
    setImageUrl(null);
    try {
      const url = await fetchAuthorizedImageBlobUrl(`/library/pages/${page.id}/image`);
      setImageUrl(url);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const saveVerification = async (newStatus: "verified" | "flagged" | "needs_verification") => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/library/admin/pages/${selected.id}/verify`, {
        method: "PATCH",
        body: JSON.stringify({
          ocr_text: ocrText,
          book_page_label: bookLabel || null,
          verification_status: newStatus,
        }),
      });
      setNotice(`PDF p.${selected.pdf_page_number} marked as '${newStatus}' and pgvector embedding updated.`);
      loadPages(statusFilter);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const runBatchOcr = async () => {
    const nums = ocrPageInput
      .split(",")
      .map((s) => parseInt(s.trim(), 10))
      .filter((n) => !Number.isNaN(n) && n >= 1 && n <= 392);
    if (nums.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      const res = await apiFetch("/library/admin/ocr-pages", {
        method: "POST",
        body: JSON.stringify({ page_numbers: nums, dpi: 220, force_reprocess: true }),
      });
      setNotice(`OCR complete for ${res.processed_count} page(s). Review them under 'Needs Verification'.`);
      setStatusFilter("needs_verification");
      loadPages("needs_verification");
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleWorkbookUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await apiFetch("/library/admin/upload-pdf?volume_type=workbook", {
        method: "POST",
        body: form,
      });
      setNotice(`Workbook PDF uploaded privately (${res.page_count} pages). Ready for OCR inspection.`);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-[#C83E2B]">Content Quality &amp; Copyright Control</p>
            <h1 className="font-editorial text-3xl text-[#1C1B19] mt-1">OCR Verification Workbench</h1>
            <p className="text-sm text-[#5F5A52] mt-1">
              Inspect private GENKI scans side-by-side with Apple Vision OCR output before publishing authoritative textbook records.
            </p>
          </div>
          <label className="btn-secondary px-4 py-2 text-xs inline-flex items-center gap-2 cursor-pointer shrink-0">
            <Upload className="h-4 w-4 text-[#C83E2B]" />
            Import GENKI I Workbook PDF
            <input type="file" accept="application/pdf" onChange={handleWorkbookUpload} className="hidden" />
          </label>
        </div>

        {/* Batch OCR Reprocess Tool */}
        <div className="paper-card p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 flex-wrap">
            {["needs_verification", "verified", "flagged", "unprocessed"].map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium ${
                  statusFilter === st ? "bg-[#1C1B19] text-white" : "btn-secondary"
                }`}
              >
                {st.replace("_", " ")}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={ocrPageInput}
              onChange={(e) => setOcrPageInput(e.target.value)}
              placeholder="PDF pages e.g. 90,91,92"
              className="rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-3 py-1.5 text-xs w-44"
            />
            <button onClick={runBatchOcr} disabled={busy} className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1.5">
              <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} /> Run / Reprocess OCR
            </button>
          </div>
        </div>

        {error && <ErrorBanner message={error} />}
        {notice && <SuccessBanner message={notice} />}
        {loading && <LoadingState message="Loading pages..." />}

        {!loading && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* Page List */}
            <div className="lg:col-span-3 paper-card p-3 space-y-1 max-h-[600px] overflow-y-auto">
              {pages.length === 0 ? (
                <p className="text-xs text-[#5F5A52] p-3">No pages in this verification bucket.</p>
              ) : (
                pages.map((p) => (
                  <button
                    key={p.id}
                    onClick={() => selectPage(p)}
                    className={`w-full text-left px-3 py-2.5 rounded-lg text-xs flex items-center justify-between ${
                      selected?.id === p.id ? "bg-[#C83E2B]/10 text-[#A63121] font-medium" : "hover:bg-[#FAF7F2]"
                    }`}
                  >
                    <span>PDF p.{p.pdf_page_number} (Bk {p.book_page_label || "?"})</span>
                    {p.ocr_confidence != null && (
                      <span className="text-[10px] text-[#8B857B]">{Math.round(p.ocr_confidence * 100)}%</span>
                    )}
                  </button>
                ))
              )}
            </div>

            {/* Side-by-side Scan + Editable OCR */}
            {selected && (
              <>
                <div className="lg:col-span-5 paper-card p-4 bg-[#FAF7F2] flex flex-col items-center justify-center min-h-[480px]">
                  {imageUrl ? (
                    <img src={imageUrl} alt={`PDF page ${selected.pdf_page_number}`} className="max-h-[580px] w-auto rounded border border-[#E5DDD0]" />
                  ) : (
                    <LoadingState message="Rendering private page scan..." />
                  )}
                </div>

                <div className="lg:col-span-4 paper-card p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <p className="font-editorial text-lg text-[#1C1B19]">PDF Page {selected.pdf_page_number}</p>
                    <VerificationBadge status={selected.verification_status} />
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <label className="text-[#5F5A52] block mb-1">Printed Book Page</label>
                      <input
                        type="text"
                        value={bookLabel}
                        onChange={(e) => setBookLabel(e.target.value)}
                        className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] px-2.5 py-1.5"
                      />
                    </div>
                    <div>
                      <label className="text-[#5F5A52] block mb-1">OCR Confidence</label>
                      <p className="py-1.5 font-medium text-[#1C1B19]">
                        {selected.ocr_confidence != null ? `${(selected.ocr_confidence * 100).toFixed(1)}% (${selected.ocr_engine})` : "Not OCR'd"}
                      </p>
                    </div>
                  </div>
                  <div>
                    <label className="text-xs text-[#5F5A52] block mb-1">Extracted Japanese &amp; English Text</label>
                    <textarea
                      rows={14}
                      value={ocrText}
                      onChange={(e) => setOcrText(e.target.value)}
                      className="w-full rounded-lg border border-[#E5DDD0] bg-[#FAF7F2] p-3 text-xs jp-text leading-relaxed"
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      disabled={busy}
                      onClick={() => saveVerification("verified")}
                      className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Approve &amp; Verify
                    </button>
                    <button
                      disabled={busy}
                      onClick={() => saveVerification("flagged")}
                      className="btn-secondary px-3 py-2 text-xs text-[#C83E2B] inline-flex items-center gap-1"
                    >
                      <Flag className="h-3.5 w-3.5" /> Flag OCR
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
