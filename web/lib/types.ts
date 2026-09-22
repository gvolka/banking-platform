export type User = {
  id: string;
  email: string;
  role: "customer" | "admin";
  mfa_enabled: boolean;
};

export type KycStatus = "pending" | "approved" | "rejected" | "in_review";

export type Kyc = { full_name: string; kyc_status: KycStatus };

export type Account = {
  id: string;
  customer_id: string;
  name: string;
  currency: string;
  sort_code: string;
  account_number: string;
  status: "active" | "frozen" | "closed";
  ledger_balance: number;
  available_balance: number;
};

export type Transaction = {
  id: number;
  type: string;
  amount_minor: number;
  currency: string;
  description: string;
  created_at: string;
};

export type Payment = {
  id: string;
  kind: string;
  status: string;
  failure_code: string;
  source_account_id: string;
  destination_account_id: string;
  amount_minor: number;
  currency: string;
  description: string;
  created_at: string;
};

export type Payee = {
  id: string;
  name: string;
  sort_code: string;
  account_number: string;
  currency: string;
  name_check: string;
};

export type StandingOrder = {
  id: string;
  payee_name: string;
  amount_minor: number;
  currency: string;
  reference: string;
  frequency: "weekly" | "monthly";
  next_date: string;
  status: "active" | "cancelled";
};

export type TopUp = { id: string; status: "pending" | "succeeded" | "failed" };

export type Quote = {
  id: string;
  sell_currency: string;
  sell_minor: number;
  buy_currency: string;
  buy_minor: number;
  rate: string;
  expires_at: string;
};

export type Page<T> = { next: string | null; previous: string | null; results: T[] };

export type Customer = {
  id: string;
  email: string;
  is_active: boolean;
  kyc_status: KycStatus | null;
  risk_rating: string | null;
  created_at: string;
};

export type CustomerDetail = Customer & {
  full_name: string;
  date_of_birth: string;
  address: string;
  checks: { provider_reference: string; outcome: string; reasons: string[]; created_at: string }[];
};

export type AdminPayment = Payment & {
  customer_id: string;
  events: { from_status: string; to_status: string; reason: string; actor: string; at: string }[];
};

export type Reconciliation = {
  id: number;
  ran_at: string;
  ok: boolean;
  postings_checked: number;
  problems: unknown[];
};

export type AuditEntry = {
  id: number;
  actor_id: string;
  action: string;
  target_id: string;
  reason: string;
  ip_address: string | null;
  at: string;
};
