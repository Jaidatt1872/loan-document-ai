import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, HelpCircle, Play, XCircle } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiClient } from "../services/api";
import type { Applicant, ApplicantListResponse, VerificationSummary } from "../types/api";

export function VerificationPage() {
  const [applicants, setApplicants] = useState<Applicant[]>([]);
  const [applicantId, setApplicantId] = useState("");
  const [summary, setSummary] = useState<VerificationSummary | null>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    apiClient.get<ApplicantListResponse>("/applicants").then((res) => {
      setApplicants(res.data.items);
      if (res.data.items.length > 0) setApplicantId(res.data.items[0].id);
    });
  }, []);

  useEffect(() => {
    if (!applicantId) return;
    apiClient
      .get<VerificationSummary>(`/applicants/${applicantId}/verification`)
      .then((res) => setSummary(res.data));
  }, [applicantId]);

  async function runVerification() {
    if (!applicantId) return;
    setRunning(true);
    try {
      const { data } = await apiClient.post<VerificationSummary>(
        `/applicants/${applicantId}/verify`
      );
      setSummary(data);
    } finally {
      setRunning(false);
    }
  }

  const bank = summary?.financial_analysis.bank_statement_analysis;
  const salary = summary?.financial_analysis.salary_analysis;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Cross-Document Verification</h1>
          <p className="text-sm text-slate-500">
            Rule-based cross-document consistency checks and deterministic Pandas financial
            analytics.
          </p>
        </div>
        <button
          type="button"
          onClick={runVerification}
          disabled={!applicantId || running}
          className="inline-flex items-center gap-2 rounded-lg bg-[#0f2744] hover:bg-[#173a63] text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          {running ? "Verifying..." : "Run Verification Engine"}
        </button>
      </div>

      <div className="bg-white p-4 rounded-xl border border-slate-200">
        <label className="block text-xs font-medium text-slate-600 mb-1">Applicant</label>
        <select
          value={applicantId}
          onChange={(e) => setApplicantId(e.target.value)}
          className="w-full md:w-96 rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          {applicants.map((a) => (
            <option key={a.id} value={a.id}>
              {a.applicant_code} — {a.full_name}
            </option>
          ))}
        </select>
      </div>

      {summary && (
        <>
          <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-xs text-amber-900">
            <b>Human Reviewer Notice:</b> {summary.decision_disclaimer}
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl border border-emerald-200 p-4">
              <div className="flex items-center gap-2 text-emerald-700 text-xs font-semibold uppercase">
                <CheckCircle2 className="h-4 w-4" /> Passed
              </div>
              <div className="text-2xl font-bold text-emerald-800 mt-1">
                {summary.passed.length}
              </div>
            </div>
            <div className="bg-white rounded-xl border border-red-200 p-4">
              <div className="flex items-center gap-2 text-red-700 text-xs font-semibold uppercase">
                <XCircle className="h-4 w-4" /> Failed
              </div>
              <div className="text-2xl font-bold text-red-800 mt-1">{summary.failed.length}</div>
            </div>
            <div className="bg-white rounded-xl border border-amber-200 p-4">
              <div className="flex items-center gap-2 text-amber-700 text-xs font-semibold uppercase">
                <AlertTriangle className="h-4 w-4" /> Warnings
              </div>
              <div className="text-2xl font-bold text-amber-800 mt-1">
                {summary.warnings.length}
              </div>
            </div>
            <div className="bg-white rounded-xl border border-slate-200 p-4">
              <div className="flex items-center gap-2 text-slate-600 text-xs font-semibold uppercase">
                <HelpCircle className="h-4 w-4" /> Missing Info
              </div>
              <div className="text-2xl font-bold text-slate-800 mt-1">
                {summary.missing_info.length}
              </div>
            </div>
          </div>

          <div className="space-y-3">
            {[...summary.failed, ...summary.warnings, ...summary.missing_info, ...summary.passed].map(
              (item) => (
                <div
                  key={item.id}
                  className="bg-white rounded-xl border border-slate-200 p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                        {item.rule_id}
                      </span>
                      <span className="font-medium text-sm text-slate-900">{item.rule_name}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs px-2 py-0.5 rounded bg-slate-100 uppercase">
                        {item.severity}
                      </span>
                      <span
                        className={`text-xs px-2.5 py-0.5 rounded-full font-medium uppercase ${
                          item.status === "passed"
                            ? "bg-emerald-50 text-emerald-700"
                            : item.status === "failed"
                              ? "bg-red-50 text-red-700"
                              : item.status === "warning"
                                ? "bg-amber-50 text-amber-700"
                                : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {item.status.replace("_", " ")}
                      </span>
                    </div>
                  </div>
                  <p className="text-sm text-slate-700">{item.explanation}</p>
                  {item.recommended_action && (
                    <p className="text-xs text-blue-800 bg-blue-50 rounded px-3 py-1.5">
                      <b>Recommended Manual Action:</b> {item.recommended_action}
                    </p>
                  )}
                </div>
              )
            )}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-800">
                Deterministic Financial Metrics (Pandas)
              </h2>
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div className="p-3 bg-slate-50 rounded-lg">
                  <div className="text-xs text-slate-500">Avg Monthly Balance</div>
                  <div className="font-semibold">
                    {bank?.average_monthly_balance !== null &&
                    bank?.average_monthly_balance !== undefined
                      ? `INR ${bank.average_monthly_balance.toLocaleString()}`
                      : "N/A"}
                  </div>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg">
                  <div className="text-xs text-slate-500">Avg Bank Salary Credit</div>
                  <div className="font-semibold">
                    {bank?.average_salary_credit !== null &&
                    bank?.average_salary_credit !== undefined
                      ? `INR ${bank.average_salary_credit.toLocaleString()}`
                      : "N/A"}
                  </div>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg">
                  <div className="text-xs text-slate-500">Avg Salary Slip Net</div>
                  <div className="font-semibold">
                    {salary?.average_net_monthly_salary !== null &&
                    salary?.average_net_monthly_salary !== undefined
                      ? `INR ${salary.average_net_monthly_salary.toLocaleString()}`
                      : "N/A"}
                  </div>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg">
                  <div className="text-xs text-slate-500">Salary Credit Consistency</div>
                  <div className="font-semibold">
                    {bank?.salary_credit_consistency_pct !== null &&
                    bank?.salary_credit_consistency_pct !== undefined
                      ? `${bank.salary_credit_consistency_pct}%`
                      : "N/A"}
                  </div>
                </div>
              </div>
              <p className="text-[11px] text-slate-500">{summary.financial_analysis.disclaimer}</p>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h2 className="text-sm font-semibold text-slate-800 mb-3">
                Monthly Cashflow & Salary Trend
              </h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={bank?.monthly_trends ?? []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="credits" stroke="#1d4ed8" name="Credits" />
                    <Line type="monotone" dataKey="debits" stroke="#dc2626" name="Debits" />
                    <Line
                      type="monotone"
                      dataKey="salary_credits"
                      stroke="#059669"
                      name="Salary Credits"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
