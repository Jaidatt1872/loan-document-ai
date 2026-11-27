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
