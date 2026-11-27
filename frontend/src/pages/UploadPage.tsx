import { ChangeEvent, DragEvent, useEffect, useState } from "react";
import { Cpu, UploadCloud } from "lucide-react";
import { apiClient } from "../services/api";
import type { Applicant, ApplicantListResponse, DocumentSummary } from "../types/api";

const CATEGORIES = [
  "pan_card",
  "aadhaar_card",
  "salary_slip",
  "bank_statement",
  "form_16",
  "itr",
  "employment_letter",
  "property_document",
  "loan_application_form",
];

export function UploadPage() {
  const [applicants, setApplicants] = useState<Applicant[]>([]);
  const [selectedApplicant, setSelectedApplicant] = useState("");
  const [category, setCategory] = useState("");
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [uploading, setUploading] = useState(false);
  const [processingId, setProcessingId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    apiClient.get<ApplicantListResponse>("/applicants").then((res) => {
      setApplicants(res.data.items);
      if (res.data.items.length > 0) {
        setSelectedApplicant(res.data.items[0].id);
      }
    });
  }, []);

  async function refreshDocs(appId: string) {
    if (!appId) return;
    const { data } = await apiClient.get<DocumentSummary[]>(`/applicants/${appId}/documents`);
    setDocs(data);
  }

  useEffect(() => {
    if (selectedApplicant) refreshDocs(selectedApplicant);
  }, [selectedApplicant]);

  async function uploadFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0 || !selectedApplicant) return;
    setUploading(true);
    setMessage(null);
    try {
      const formData = new FormData();
      Array.from(fileList).forEach((file) => formData.append("files", file));
      if (category) formData.append("declared_category", category);

      await apiClient.post(`/applicants/${selectedApplicant}/documents`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setMessage(`Uploaded ${fileList.length} document(s) successfully.`);
      await refreshDocs(selectedApplicant);
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Upload failed.";
      setMessage(`Error: ${detail}`);
    } finally {
      setUploading(false);
    }
  }

  async function handleProcess(docId: string) {
    setProcessingId(docId);
    setMessage(null);
    try {
      const { data } = await apiClient.post(`/documents/${docId}/process`);
      setMessage(
        `Processed document: detected as ${data.classification.document_type} (${(
          data.classification.confidence * 100
        ).toFixed(1)}% confidence), ${data.extracted_fields_count} fields extracted.`
      );
      await refreshDocs(selectedApplicant);
    } finally {
      setProcessingId(null);
    }
  }

  function handleDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    uploadFiles(e.dataTransfer.files);
  }

  function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    uploadFiles(e.target.files);
    e.target.value = "";
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Document Upload & Processing</h1>
        <p className="text-sm text-slate-500">
          Upload synthetic PDF, PNG, or JPG financial documents for OCR, classification, extraction,
          and RAG indexing.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 bg-white p-5 rounded-xl border border-slate-200">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Select Applicant</label>
          <select
            value={selectedApplicant}
            onChange={(e) => setSelectedApplicant(e.target.value)}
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
          <label className="block text-xs font-medium text-slate-600 mb-1">
            Document Category (Optional)
          </label>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">Auto-Detect via AI Classifier</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c.replace(/_/g, " ")}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={handleDrop}
        className="border-2 border-dashed border-slate-300 hover:border-blue-500 bg-white rounded-xl p-10 text-center transition"
      >
        <UploadCloud className="h-10 w-10 text-blue-600 mx-auto mb-3" />
        <p className="text-sm font-medium text-slate-800">
          Drag and drop PDF, PNG, or JPG documents here
        </p>
        <p className="text-xs text-slate-500 mt-1 mb-4">
          SHA-256 deduplication and magic-byte validation active
        </p>
        <label className="inline-flex cursor-pointer rounded-lg bg-[#0f2744] hover:bg-[#173a63] text-white px-4 py-2 text-sm font-medium">
          {uploading ? "Uploading..." : "Select Files"}
          <input
            type="file"
            multiple
            accept=".pdf,.png,.jpg,.jpeg"
            onChange={handleFileChange}
            className="hidden"
          />
        </label>
      </div>

      {message && (
        <div className="rounded-lg bg-blue-50 border border-blue-200 px-4 py-3 text-sm text-blue-900">
          {message}
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Filename</th>
              <th className="px-4 py-3">Detected Type</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Review Flag</th>
              <th className="px-4 py-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {docs.map((d) => (
              <tr key={d.id}>
                <td className="px-4 py-3 font-medium text-slate-900">{d.original_filename}</td>
                <td className="px-4 py-3 capitalize">{d.detected_type.replace(/_/g, " ")}</td>
                <td className="px-4 py-3 capitalize">{d.status}</td>
                <td className="px-4 py-3">
                  {d.requires_manual_review ? (
                    <span className="text-xs px-2 py-0.5 rounded bg-amber-100 text-amber-800">
                      Manual Review
                    </span>
                  ) : (
                    <span className="text-xs text-slate-400">Clear</span>
                  )}
                </td>
                <td className="px-4 py-3">
                  <button
                    type="button"
                    disabled={processingId === d.id}
                    onClick={() => handleProcess(d.id)}
                    className="inline-flex items-center gap-1.5 rounded-md bg-blue-700 hover:bg-blue-800 text-white px-3 py-1.5 text-xs font-medium disabled:opacity-50"
                  >
                    <Cpu className="h-3.5 w-3.5" />
                    {processingId === d.id ? "Processing..." : "Process AI"}
                  </button>
                </td>
              </tr>
            ))}
            {docs.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                  No documents uploaded for this applicant yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
