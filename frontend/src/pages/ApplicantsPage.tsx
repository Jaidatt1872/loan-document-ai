import { FormEvent, useEffect, useState } from "react";
import { Plus, Search } from "lucide-react";
import { apiClient } from "../services/api";
import type { Applicant, ApplicantListResponse } from "../types/api";

export function ApplicantsPage() {
  const [applicants, setApplicants] = useState<Applicant[]>([]);
  const [search, setSearch] = useState("");
  const [loanTypeFilter, setLoanTypeFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [loading, setLoading] = useState(true);

  const [fullName, setFullName] = useState("");
  const [employerName, setEmployerName] = useState("");
  const [monthlyIncome, setMonthlyIncome] = useState("110000");
  const [loanType, setLoanType] = useState("home_loan");
  const [loanAmount, setLoanAmount] = useState("3500000");
  const [dob, setDob] = useState("1990-05-14");

  async function fetchApplicants() {
    setLoading(true);
    try {
      const params: Record<string, string> = {};
      if (search.trim()) params.search = search.trim();
      if (loanTypeFilter) params.loan_type = loanTypeFilter;
      const { data } = await apiClient.get<ApplicantListResponse>("/applicants", { params });
      setApplicants(data.items);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchApplicants();
  }, [loanTypeFilter]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    await apiClient.post("/applicants", {
      full_name: fullName,
      date_of_birth: dob || null,
      employer_name: employerName || null,
      employment_type: "salaried",
      monthly_income: monthlyIncome,
      loan_type: loanType,
      loan_amount_requested: loanAmount,
    });
    setFullName("");
    setEmployerName("");
    setShowCreate(false);
    await fetchApplicants();
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Loan Applicants</h1>
          <p className="text-sm text-slate-500">
            Manage applicant profiles, loan requests, and verification status.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(!showCreate)}
          className="inline-flex items-center gap-2 rounded-lg bg-[#0f2744] hover:bg-[#173a63] text-white px-4 py-2 text-sm font-medium"
        >
          <Plus className="h-4 w-4" />
          New Applicant
        </button>
      </div>

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="bg-white rounded-xl border border-slate-200 p-5 grid grid-cols-1 md:grid-cols-3 gap-4"
        >
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Full Name</label>
            <input
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="Aarav Mehta"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Employer Name</label>
            <input
              value={employerName}
              onChange={(e) => setEmployerName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="Acme FinTech Solutions Pvt Ltd"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Date of Birth</label>
            <input
              type="date"
              value={dob}
              onChange={(e) => setDob(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Monthly Income (INR)
            </label>
            <input
              type="number"
              required
              value={monthlyIncome}
              onChange={(e) => setMonthlyIncome(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Loan Type</label>
            <select
              value={loanType}
              onChange={(e) => setLoanType(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="home_loan">Home Loan</option>
              <option value="personal_loan">Personal Loan</option>
              <option value="mortgage">Mortgage</option>
              <option value="business_loan">Business Loan</option>
              <option value="auto_loan">Auto Loan</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Requested Amount (INR)
            </label>
            <input
              type="number"
              required
              value={loanAmount}
              onChange={(e) => setLoanAmount(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="md:col-span-3 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="px-4 py-2 text-sm rounded-lg border border-slate-300 text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 text-sm rounded-lg bg-blue-700 text-white font-medium"
            >
              Save Applicant
            </button>
          </div>
        </form>
      )}

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && fetchApplicants()}
            placeholder="Search by applicant name or code..."
            className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <select
          value={loanTypeFilter}
          onChange={(e) => setLoanTypeFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Loan Types</option>
          <option value="home_loan">Home Loan</option>
          <option value="personal_loan">Personal Loan</option>
          <option value="mortgage">Mortgage</option>
          <option value="business_loan">Business Loan</option>
        </select>
        <button
          type="button"
          onClick={fetchApplicants}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50"
        >
          Search
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Applicant ID</th>
              <th className="px-4 py-3">Applicant Name</th>
              <th className="px-4 py-3">Loan Type</th>
              <th className="px-4 py-3">Requested Amount</th>
              <th className="px-4 py-3">Documents</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  Loading applicants...
                </td>
              </tr>
            ) : applicants.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                  No applicants found. Create one to begin verification.
                </td>
              </tr>
            ) : (
              applicants.map((app) => {
                const loan = app.loan_applications[app.loan_applications.length - 1];
                return (
                  <tr key={app.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">
                      {app.applicant_code}
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">{app.full_name}</td>
                    <td className="px-4 py-3 capitalize">
                      {(loan?.loan_type ?? "-").replace("_", " ")}
                    </td>
                    <td className="px-4 py-3">
                      {loan ? `INR ${Number(loan.loan_amount_requested).toLocaleString()}` : "-"}
                    </td>
                    <td className="px-4 py-3">{app.documents.length}</td>
                    <td className="px-4 py-3">
                      <span className="inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-50 text-blue-700 capitalize">
                        {(loan?.status ?? "pending").replace("_", " ")}
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
