import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { apiClient } from "../services/api";
import type { DashboardMetrics, EvaluationRun } from "../types/api";

export function MonitoringPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [evaluations, setEvaluations] = useState<EvaluationRun[]>([]);
  const [runningEval, setRunningEval] = useState(false);

  async function loadAll() {
    const [mRes, eRes] = await Promise.all([
      apiClient.get<DashboardMetrics>("/metrics"),
      apiClient.get<EvaluationRun[]>("/evaluations"),
    ]);
    setMetrics(mRes.data);
    setEvaluations(eRes.data);
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function triggerEval() {
    setRunningEval(true);
    try {
      await apiClient.post("/evaluations/run");
      await loadAll();
    } finally {
      setRunningEval(false);
    }
  }

  const s = metrics?.summary;
  const pct = (v: number | null | undefined) =>
    v !== null && v !== undefined ? `${(v * 100).toFixed(1)}%` : "Not Run";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">AI Evaluation & Monitoring</h1>
          <p className="text-sm text-slate-500">
            Measured ground-truth accuracy, OCR performance, RAG relevance, latency, token usage,
            and API costs.
          </p>
        </div>
        <button
          type="button"
          onClick={triggerEval}
          disabled={runningEval}
          className="inline-flex items-center gap-2 rounded-lg bg-[#0f2744] hover:bg-[#173a63] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${runningEval ? "animate-spin" : ""}`} />
          {runningEval ? "Running Ground-Truth Eval..." : "Run Evaluation Benchmark"}
        </button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs text-slate-500 uppercase">OCR Anchor Accuracy</div>
          <div className="text-2xl font-semibold text-[#0f2744] mt-1">{pct(s?.ocr_accuracy)}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs text-slate-500 uppercase">Classification Accuracy</div>
          <div className="text-2xl font-semibold text-[#0f2744] mt-1">
            {pct(s?.classification_accuracy)}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs text-slate-500 uppercase">Extraction F1 Score</div>
          <div className="text-2xl font-semibold text-[#0f2744] mt-1">
            {pct(s?.ai_extraction_accuracy)}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs text-slate-500 uppercase">RAG Retrieval Relevance</div>
          <div className="text-2xl font-semibold text-[#0f2744] mt-1">
            {pct(s?.rag_retrieval_relevance)}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs text-slate-500 uppercase">Total LLM Tokens</div>
          <div className="text-xl font-semibold mt-1">
            {(s?.total_llm_tokens ?? 0).toLocaleString()}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs text-slate-500 uppercase">Estimated API Cost (USD)</div>
          <div className="text-xl font-semibold mt-1">
            ${(s?.estimated_api_cost_usd ?? 0).toFixed(5)}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4">
          <div className="text-xs text-slate-500 uppercase">Failed Processing Jobs</div>
          <div className="text-xl font-semibold mt-1">{s?.failed_processing_jobs ?? 0}</div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200 text-sm font-semibold text-slate-800">
          Historical Evaluation Runs
        </div>
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Dataset</th>
              <th className="px-4 py-3">OCR Acc</th>
              <th className="px-4 py-3">Cls Acc</th>
              <th className="px-4 py-3">Precision</th>
              <th className="px-4 py-3">Recall</th>
              <th className="px-4 py-3">F1</th>
              <th className="px-4 py-3">RAG Rel</th>
              <th className="px-4 py-3">Avg Latency</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {evaluations.map((ev) => (
              <tr key={ev.id}>
                <td className="px-4 py-3 font-medium">{ev.dataset_name}</td>
                <td className="px-4 py-3">{pct(ev.ocr_char_accuracy)}</td>
                <td className="px-4 py-3">{pct(ev.classification_accuracy)}</td>
                <td className="px-4 py-3">{pct(ev.extraction_precision)}</td>
                <td className="px-4 py-3">{pct(ev.extraction_recall)}</td>
                <td className="px-4 py-3 font-semibold">{pct(ev.extraction_f1)}</td>
                <td className="px-4 py-3">{pct(ev.rag_retrieval_relevance)}</td>
                <td className="px-4 py-3">{ev.avg_latency_ms?.toFixed(0) ?? "-"} ms</td>
              </tr>
            ))}
            {evaluations.length === 0 && (
              <tr>
                <td colSpan={8} className="px-4 py-6 text-center text-slate-500">
                  No evaluation runs recorded yet. Click &ldquo;Run Evaluation Benchmark&rdquo; to
                  measure performance against the ground-truth dataset.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
