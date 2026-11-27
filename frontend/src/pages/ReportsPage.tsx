import { useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { apiClient } from "../services/api";
import type { Applicant, ApplicantListResponse } from "../types/api";

export function ReportsPage() {
  const [applicants, setApplicants] = useState<Applicant[]>([]);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<ApplicantListResponse>("/applicants")
      .then((res) => setApplicants(res.data.items));
  }, []);

  async function downloadPdf(app: Applicant) {
    setDownloadingId(app.id);
    try {
      const response = await apiClient.get<Blob>(`/reports/${app.id}`, {
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(new Blob([response.data], { type: "application/pdf" }));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", `verification_report_${app.applicant_code}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } finally {
      setDownloadingId(null);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Verification Reports</h1>
        <p className="text-sm text-slate-500">
          Generate downloadable PDF verification dossiers containing applicant details, documents,
          validation results, and deterministic financial analysis.
        </p>
      </div>

      <div className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-xs text-red-800">
        <b>Compliance Notice:</b> Generated PDF reports are strictly labeled as preliminary
        verification assistance for human loan officers and do not constitute loan approval or
        rejection decisions.
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {applicants.map((app) => (
          <div
            key={app.id}
            className="bg-white rounded-xl border border-slate-200 p-5 flex items-center justify-between"
          >
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-lg bg-blue-50 text-blue-700 flex items-center justify-center">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <div className="font-medium text-slate-900">{app.full_name}</div>
                <div className="text-xs text-slate-500">
                  {app.applicant_code} • {app.documents.length} document(s)
                </div>
              </div>
            </div>
            <button
              type="button"
              disabled={downloadingId === app.id}
              onClick={() => downloadPdf(app)}
              className="inline-flex items-center gap-2 rounded-lg bg-[#0f2744] hover:bg-[#173a63] text-white px-3.5 py-2 text-xs font-medium disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              {downloadingId === app.id ? "Generating..." : "Download PDF"}
            </button>
          </div>
        ))}
        {applicants.length === 0 && (
          <div className="text-sm text-slate-500">No applicants available yet.</div>
        )}
      </div>
    </div>
  );
}
