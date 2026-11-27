import { useEffect, useState } from "react";
import { Check, Save } from "lucide-react";
import { apiClient } from "../services/api";
import type { Applicant, ApplicantListResponse, DocumentDetail, DocumentSummary } from "../types/api";

export function DocumentIntelligencePage() {
  const [applicants, setApplicants] = useState<Applicant[]>([]);
  const [applicantId, setApplicantId] = useState("");
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [docId, setDocId] = useState("");
  const [detail, setDetail] = useState<DocumentDetail | null>(null);
  const [editValues, setEditValues] = useState<Record<string, string>>({});
  const [savedField, setSavedField] = useState<string | null>(null);

  useEffect(() => {
    apiClient.get<ApplicantListResponse>("/applicants").then((res) => {
      setApplicants(res.data.items);
      if (res.data.items.length > 0) setApplicantId(res.data.items[0].id);
    });
  }, []);

  useEffect(() => {
    if (!applicantId) return;
    apiClient.get<DocumentSummary[]>(`/applicants/${applicantId}/documents`).then((res) => {
      setDocs(res.data);
      setDocId(res.data[0]?.id ?? "");
    });
  }, [applicantId]);

  useEffect(() => {
    if (!docId) {
      setDetail(null);
      return;
    }
    apiClient.get<DocumentDetail>(`/documents/${docId}`).then((res) => {
      setDetail(res.data);
      const map: Record<string, string> = {};
      res.data.extracted_fields.forEach((f) => {
        map[f.id] = f.extracted_value ?? "";
      });
      setEditValues(map);
    });
  }, [docId]);

  async function saveField(fieldId: string, status?: string) {
    await apiClient.patch(`/extracted-fields/${fieldId}`, {
      extracted_value: editValues[fieldId] || null,
      validation_status: status,
    });
    setSavedField(fieldId);
    setTimeout(() => setSavedField(null), 1500);
    if (docId) {
      const { data } = await apiClient.get<DocumentDetail>(`/documents/${docId}`);
      setDetail(data);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Document Intelligence</h1>
        <p className="text-sm text-slate-500">
          Inspect OCR text, evidence snippets, confidence scores, and manually verify or edit
          extracted fields.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 bg-white p-4 rounded-xl border border-slate-200">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Applicant</label>
          <select
            value={applicantId}
            onChange={(e) => setApplicantId(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {applicants.map((a) => (
              <option key={a.id} value={a.id}>
                {a.applicant_code} — {a.full_name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Document</label>
          <select
            value={docId}
            onChange={(e) => setDocId(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {docs.map((d) => (
              <option key={d.id} value={d.id}>
                {d.original_filename} ({d.detected_type})
              </option>
            ))}
          </select>
        </div>
      </div>

      {detail && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-800">Extracted Text & OCR Pages</h2>
              <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                {detail.detected_type} (
                {((detail.classification_confidence ?? 0) * 100).toFixed(1)}%)
              </span>
            </div>
            {detail.pages.map((p) => (
              <div key={p.id} className="border border-slate-200 rounded-lg p-3 bg-slate-50">
                <div className="flex items-center justify-between text-xs text-slate-500 mb-2">
                  <span>
                    Page {p.page_number} — Method: <b>{p.extraction_method}</b>
                  </span>
                  <span>
                    Confidence:{" "}
                    {p.ocr_confidence !== null ? `${(p.ocr_confidence * 100).toFixed(1)}%` : "N/A"}
                  </span>
                </div>
                <pre className="text-xs whitespace-pre-wrap font-mono text-slate-800 max-h-72 overflow-auto">
                  {p.raw_text || "(No text extracted)"}
                </pre>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-800">
              Structured Extracted Fields (Editable)
            </h2>
            {detail.extracted_fields.length === 0 ? (
              <p className="text-sm text-slate-500">
                No extracted fields yet. Process this document first.
              </p>
            ) : (
              detail.extracted_fields.map((f) => (
                <div key={f.id} className="border border-slate-200 rounded-lg p-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-700 uppercase">
                      {f.field_name.replace(/_/g, " ")}
                    </span>
                    <div className="flex items-center gap-2 text-[11px]">
                      {f.page_number && (
                        <span className="text-slate-500">p.{f.page_number}</span>
                      )}
                      <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 capitalize">
                        {f.validation_status}
                      </span>
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <input
                      value={editValues[f.id] ?? ""}
                      onChange={(e) =>
                        setEditValues((prev) => ({ ...prev, [f.id]: e.target.value }))
                      }
                      placeholder="null (not present in document)"
                      className="flex-1 rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
                    />
                    <button
                      type="button"
                      onClick={() => saveField(f.id, "verified")}
                      className="inline-flex items-center gap-1 rounded-md bg-[#0f2744] text-white px-3 py-1.5 text-xs font-medium"
                    >
                      {savedField === f.id ? (
                        <Check className="h-3.5 w-3.5" />
                      ) : (
                        <Save className="h-3.5 w-3.5" />
                      )}
                      Verify
                    </button>
                  </div>
                  {f.evidence_snippet && (
                    <div className="text-[11px] text-slate-500 bg-slate-50 rounded px-2 py-1 font-mono truncate">
                      Evidence: {f.evidence_snippet}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
