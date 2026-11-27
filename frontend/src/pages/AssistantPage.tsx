import { FormEvent, useEffect, useState } from "react";
import { Send, ShieldAlert } from "lucide-react";
import { apiClient } from "../services/api";
import type {
  Applicant,
  ApplicantListResponse,
  ChatQueryResponse,
  CitationItem,
} from "../types/api";

interface LocalMessage {
  role: "user" | "assistant";
  content: string;
  citations?: CitationItem[];
  promptInjection?: boolean;
  latencyMs?: number;
}

const SAMPLE_QUESTIONS = [
  "What is the applicant's average monthly salary?",
  "Which employer is mentioned in the salary slips?",
  "What is the closing balance in the latest bank statement?",
  "What is the tax deducted in Form 16?",
];

export function AssistantPage() {
  const [applicants, setApplicants] = useState<Applicant[]>([]);
  const [applicantId, setApplicantId] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<LocalMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);

  useEffect(() => {
    apiClient.get<ApplicantListResponse>("/applicants").then((res) => {
      setApplicants(res.data.items);
      if (res.data.items.length > 0) setApplicantId(res.data.items[0].id);
    });
  }, []);

  useEffect(() => {
    setSessionId(null);
    setMessages([]);
  }, [applicantId]);

  async function ask(text: string) {
    if (!applicantId || !text.trim()) return;
    setSending(true);
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setQuestion("");
    try {
      const { data } = await apiClient.post<ChatQueryResponse>(
        `/applicants/${applicantId}/chat`,
        { question: text, session_id: sessionId }
      );
      setSessionId(data.session_id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.answer,
          citations: data.citations,
          promptInjection: data.prompt_injection_detected,
          latencyMs: data.latency_ms,
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    ask(question);
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">AI Document Assistant (RAG)</h1>
        <p className="text-sm text-slate-500">
          Ask grounded questions restricted strictly to the selected applicant&apos;s uploaded
          documents with inline citations.
        </p>
      </div>

      <div className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap items-center gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Applicant Scope</label>
          <select
            value={applicantId}
            onChange={(e) => setApplicantId(e.target.value)}
            className="w-72 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {applicants.map((a) => (
              <option key={a.id} value={a.id}>
                {a.applicant_code} — {a.full_name}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-wrap gap-2 pt-4">
          {SAMPLE_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => ask(q)}
              className="text-xs px-3 py-1.5 rounded-full bg-slate-100 hover:bg-blue-50 hover:text-blue-700 text-slate-700 transition"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 flex flex-col h-[500px]">
        <div className="flex-1 p-5 overflow-auto space-y-4">
          {messages.length === 0 && (
            <div className="text-sm text-slate-400 text-center mt-24">
              Ask a question about this applicant&apos;s documents to begin.
            </div>
          )}
          {messages.map((m, i) => (
            <div
              key={i}
              className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-2xl rounded-xl px-4 py-3 text-sm whitespace-pre-wrap ${
                  m.role === "user"
                    ? "bg-[#0f2744] text-white"
                    : "bg-slate-100 text-slate-900 border border-slate-200"
                }`}
              >
                {m.content}
              </div>
              {m.promptInjection && (
                <div className="mt-1 inline-flex items-center gap-1 text-xs text-red-700">
                  <ShieldAlert className="h-3.5 w-3.5" /> Prompt-injection pattern sanitized from
                  retrieved document
                </div>
              )}
              {m.citations && m.citations.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-2 max-w-2xl">
                  {m.citations.map((c, idx) => (
                    <span
                      key={idx}
                      className="text-[11px] px-2.5 py-1 rounded-md bg-blue-50 text-blue-800 border border-blue-100"
                      title={c.snippet}
                    >
                      {c.document_name} (p.{c.page_number}) — {(c.similarity * 100).toFixed(0)}%
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="p-4 border-t border-slate-200 flex gap-2">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about salary credits, employer, tax filings, or closing balance..."
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={sending || !question.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            {sending ? "..." : "Ask"}
          </button>
        </form>
      </div>
    </div>
  );
}
