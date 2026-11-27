export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "admin" | "loan_officer";
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface LoanApplication {
  id: string;
  applicant_id: string;
  loan_type: string;
  loan_amount_requested: string;
  status: string;
  assigned_officer_id: string | null;
  review_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentSummary {
  id: string;
  original_filename: string;
  declared_category: string | null;
  detected_type: string;
  status: string;
  requires_manual_review: boolean;
  created_at: string;
}

export interface Applicant {
  id: string;
  applicant_code: string;
  full_name: string;
  date_of_birth: string | null;
  email: string | null;
  phone: string | null;
  address: string | null;
  employment_type: string;
  employer_name: string | null;
  monthly_income: string;
  created_at: string;
  updated_at: string;
  loan_applications: LoanApplication[];
  documents: DocumentSummary[];
}

export interface ApplicantListResponse {
  items: Applicant[];
  total: number;
  skip: number;
  limit: number;
}

export interface DocumentPage {
  id: string;
  page_number: number;
  extraction_method: string;
  raw_text: string;
  ocr_confidence: number | null;
  processing_duration_ms: number | null;
}

export interface ExtractedField {
  id: string;
  field_name: string;
  extracted_value: string | null;
  normalized_value: string | null;
  page_number: number | null;
  evidence_snippet: string | null;
  ocr_confidence: number | null;
  validation_status: string;
  is_manually_edited: boolean;
}

export interface DocumentDetail extends DocumentSummary {
  applicant_id: string;
  mime_type: string;
  file_size_bytes: number;
  file_hash: string;
  classification_confidence: number | null;
  classification_reason: string | null;
  page_count: number;
  processing_duration_ms: number | null;
  error_message: string | null;
  pages: DocumentPage[];
  extracted_fields: ExtractedField[];
}

export interface ValidationResultItem {
  id: string;
  rule_id: string;
  rule_name: string;
  category: string;
  status: string;
  severity: string;
  explanation: string;
  evidence: Record<string, unknown> | unknown[] | null;
  recommended_action: string | null;
  created_at: string;
}

export interface VerificationSummary {
  applicant_id: string;
  passed: ValidationResultItem[];
  failed: ValidationResultItem[];
  warnings: ValidationResultItem[];
  missing_info: ValidationResultItem[];
  financial_analysis: {
    bank_statement_analysis: {
      transaction_count: number;
      average_monthly_balance: number | null;
      average_monthly_credits: number | null;
      average_monthly_debits: number | null;
      salary_credit_count: number;
      average_salary_credit: number | null;
      salary_credit_consistency_pct: number | null;
      insufficient_balance_periods: number;
      large_unusual_transactions: Array<Record<string, unknown>>;
      duplicate_transactions: Array<Record<string, unknown>>;
      monthly_trends: Array<{
        month: string;
        credits: number;
        debits: number;
        salary_credits: number;
        closing_balance: number | null;
      }>;
    };
    salary_analysis: {
      salary_slips_count: number;
      average_net_monthly_salary: number | null;
      average_gross_salary: number | null;
      average_deductions: number | null;
      income_variation_pct: number | null;
    };
    disclaimer: string;
  };
  decision_disclaimer: string;
}

export interface CitationItem {
  document_id: string | null;
  document_name: string | null;
  document_type: string | null;
  page_number: number;
  similarity: number;
  snippet: string;
}

export interface ChatQueryResponse {
  session_id: string;
  message_id: string;
  answer: string;
  citations: CitationItem[];
  prompt_injection_detected: boolean;
  latency_ms: number;
}

export interface DashboardMetrics {
  summary: {
    total_loan_applications: number;
    total_documents: number;
    documents_processed: number;
    documents_pending_review: number;
    verification_failures: number;
    average_processing_time_ms: number;
    failed_processing_jobs: number;
    ai_extraction_accuracy: number | null;
    classification_accuracy: number | null;
    ocr_accuracy: number | null;
    rag_retrieval_relevance: number | null;
    total_llm_tokens: number;
    estimated_api_cost_usd: number;
    avg_llm_latency_ms: number;
    total_llm_calls: number;
  };
  charts: {
    applications_by_status: Array<{ status: string; count: number }>;
    failures_by_category: Array<{ category: string; count: number }>;
    documents_by_type: Array<{ document_type: string; count: number }>;
    latency_by_operation: Array<{
      operation: string;
      avg_latency_ms: number;
      total_tokens: number;
      calls: number;
    }>;
  };
}

export interface EvaluationRun {
  id: string;
  dataset_name: string;
  model_name: string;
  ocr_char_accuracy: number | null;
  classification_accuracy: number | null;
  extraction_precision: number | null;
  extraction_recall: number | null;
  extraction_f1: number | null;
  validation_accuracy: number | null;
  rag_retrieval_relevance: number | null;
  rag_answer_faithfulness: number | null;
  hallucination_rate: number | null;
  avg_latency_ms: number | null;
  total_tokens: number;
  estimated_cost_usd: number;
  details: Record<string, unknown> | null;
  created_at: string;
}
