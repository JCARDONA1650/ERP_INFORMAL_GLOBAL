export type SubscriptionStatus = 'trial' | 'active' | 'suspended' | 'cancelled';
export type Interval = 'monthly' | 'yearly';

/** Un tope del plan y cuánto lleva usado la empresa. `allowed` nulo = sin tope. */
export interface PlanLimit {
  limit: string;
  label: string;
  used: number;
  allowed: number | null;
}

export interface PlanSummary {
  code: string;
  name: string;
  description: string;
  regimes: string[];
  features: Record<string, boolean>;
}

export interface SubscriptionSummary {
  status: SubscriptionStatus;
  start_date: string;
  end_date: string;
  grace_days: number;
  /** Días hasta el vencimiento. Negativo si ya pasó. */
  days_left: number;
  in_grace: boolean;
  is_live: boolean;
  /** Solo lo recibe el Administrador. */
  price_amount?: string;
  price_currency?: string;
  interval?: Interval;
}

export interface BillingStatus {
  has_plan: boolean;
  company: string;
  plan?: PlanSummary;
  subscription?: SubscriptionSummary;
  limits?: PlanLimit[];
}

/** Respuesta del servidor cuando una acción pasa del tope del plan (HTTP 409). */
export interface PlanLimitError {
  code: 'plan_limit';
  detail: string;
  limit: string;
  label: string;
  allowed: number;
  current: number;
  plan: string;
}

// ── panel de la plataforma ──

export interface PlanPrice {
  id: number;
  currency: string;
  interval: Interval;
  amount: string;
}

export interface Plan {
  id: number;
  code: string;
  name: string;
  country: 'CO' | 'US' | 'ALL';
  description: string;
  max_projects: number | null;
  max_supervisors: number | null;
  max_admins: number | null;
  max_hr_users: number | null;
  max_employees_total: number | null;
  max_employees_per_project: number | null;
  max_payrolls_per_month: number | null;
  allowed_regimes: string[];
  features: Record<string, boolean>;
  trial_days: number;
  active: boolean;
  sort_order: number;
  prices: PlanPrice[];
  companies: number;
}

export interface AdminSubscription {
  id: number;
  company_slug: string;
  plan: number;
  plan_code: string;
  plan_name: string;
  status: SubscriptionStatus;
  start_date: string;
  end_date: string;
  grace_days: number;
  price_amount: string;
  price_currency: string;
  interval: Interval;
  notes: string;
  days_left: number;
  is_live: boolean;
}

export interface AdminCompany {
  id: number;
  name: string;
  slug: string;
  country: 'CO' | 'US';
  currency: string;
  timezone: string;
  language: 'es' | 'en';
  tax_id: string;
  contact_email: string;
  active: boolean;
  created_at: string;
  subscription: AdminSubscription | null;
  usage: Record<string, number>;
  members: number;
  /** Cuántos Administradores activos tiene. En 0, nadie puede entrar. */
  admins: number;
}

/** Administrador de una empresa, visto desde el panel de la plataforma. */
export interface AdminUser {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  is_active: boolean;
  must_change_password: boolean;
  /** Solo viene al crearlo o al restablecer la clave; se muestra una vez. */
  temp_password?: string;
}

export interface Overview {
  companies: { total: number; active: number; by_country: Record<string, number> };
  plans: { total: number; active: number };
  subscriptions: {
    live: number;
    expiring_soon: AdminSubscription[];
    expired: AdminSubscription[];
  };
}
