// Typed client for the Django API. Server-side only: tokens live in httpOnly cookies
// and the browser never talks to Django directly.
import { cookies, headers } from "next/headers";
import { ACCESS_COOKIE } from "./cookies";

const API_URL = (process.env.API_URL ?? "http://localhost:8000").replace(/\/$/, "");

// ---------- Types ----------

export type BusinessType = "cafe" | "restaurant" | "retail" | "salon" | "other";
export type SubscriptionTier = "trial" | "starter" | "pro";
export type Channel = "sms" | "whatsapp" | "email";

export interface Business {
  id: number;
  name: string;
  type: BusinessType;
  timezone: string;
  shift_reminders: boolean;
  subscription_tier: SubscriptionTier;
  trial_ends_at: string | null;
  access: Access;
  created_at: string;
}

export type Feature = "sms" | "prediction" | "sick_cover" | "pdf";

/** What the business can use right now (trial = full Pro). */
export interface Access {
  plan: "starter" | "pro" | null; // null = trial over, no subscription
  plan_name: string | null;
  is_trial: boolean;
  days_left_in_trial: number | null;
  active: boolean;
  staff_limit: number;
  features: Feature[];
  early_access: boolean; // billing switched off: everything free, nothing expires
}

export interface Billing extends Access {
  subscription_tier: SubscriptionTier;
  subscription_status: string;
  trial_ends_at: string | null;
  current_period_end: string | null;
  has_subscription: boolean;
  active_staff: number;
  stripe_configured: boolean;
  billing_enabled: boolean;
  plans: { key: "starter" | "pro"; name: string; price_gbp: number; staff_limit: number }[];
}

export interface Onboarding {
  staff: number;
  shifts_set_up: boolean;
  availability_replies: number;
  generated: boolean;
  published: boolean;
}

export interface User {
  id: number;
  email: string;
  phone: string;
  role: "owner" | "manager";
  business: Business | null;
}

export interface AuthTokens {
  access: string;
  refresh: string;
}

export interface StaffMember {
  id: number;
  name: string;
  phone: string;
  email: string;
  role_tags: string[];
  hourly_rate: string; // decimal string, GBP
  max_hours_week: number;
  seniority_level: number;
  preferred_channel: Channel;
  is_active: boolean;
  sms_opt_out: boolean; // texted STOP — we email instead
  magic_link: string;
  created_at: string;
}

export type StaffInput = Pick<
  StaffMember,
  "name" | "phone" | "email" | "role_tags" | "hourly_rate" | "max_hours_week" | "seniority_level" | "preferred_channel"
>;

export interface PortalStaff {
  name: string;
  role_tags: string[];
  business_name: string;
}

export type DayKey = "mon" | "tue" | "wed" | "thu" | "fri" | "sat" | "sun";

/** 1 = rather not, 2 = no answer, 3 = happy to work */
export type Preference = 1 | 2 | 3;

export interface DayAvailability {
  available: boolean;
  start: string | null; // "HH:MM"
  end: string | null;
  preference: Preference;
}

export type WeekDays = Record<DayKey, DayAvailability>;

/** A resolved day for a specific week (adds the date and any time off). */
export interface ResolvedDay extends DayAvailability {
  date: string;
  time_off: TimeOffStatus | null;
}

export type AvailabilitySource = "week" | "pattern" | "none";

export interface PortalWeek {
  week_start: string;
  weeks: string[];
  source: AvailabilitySource;
  days: Record<DayKey, ResolvedDay>;
  notes: string;
  submitted_at: string | null;
  pattern: WeekDays | null;
  pattern_notes: string;
}

export interface AvailabilitySubmission {
  week_start?: string | null;
  recurring?: boolean;
  days: WeekDays;
  notes?: string;
  save_as_pattern?: boolean;
}

export type TimeOffStatus = "pending" | "approved" | "declined";

export interface TimeOffRequest {
  id: number;
  staff_id: number;
  staff_name: string;
  start_date: string;
  end_date: string;
  reason: string;
  status: TimeOffStatus;
  decided_at: string | null;
  created_at: string;
}

export interface TimeOffInput {
  start_date: string;
  end_date: string;
  reason: string;
}

export interface StaffWeekAvailability {
  id: number;
  name: string;
  role_tags: string[];
  magic_link: string;
  source: AvailabilitySource;
  days: Record<DayKey, ResolvedDay>;
  notes: string;
  submitted_at: string | null;
}

export interface AvailabilityOverview {
  week_start: string;
  staff: StaffWeekAvailability[];
}

export interface ShiftTemplate {
  id: number;
  weekday: number; // 0 = Monday
  start_time: string; // "HH:MM"
  end_time: string; // at or before start = past midnight
  role: string; // "" = anyone
  headcount: number;
}

export type ShiftTemplateInput = Omit<ShiftTemplate, "id">;

export interface ScheduleShift {
  id: number;
  date: string;
  start_time: string;
  end_time: string;
  role_required: string;
  staff_id: number | null;
  staff_name: string | null;
  is_override: boolean;
  confidence: number | null;
  hours: number;
  warnings: string[];
}

export interface StaffWeekSummary {
  staff_id: number;
  name: string;
  hours: number;
  max_hours: number;
  shifts: number;
  cost: string; // GBP decimal string
}

export interface Schedule {
  id: number;
  week_start: string;
  status: "draft" | "published";
  generated_by: "ai" | "manual";
  published_at: string | null;
  shifts: ScheduleShift[];
  staff_summary: StaffWeekSummary[];
  totals: { shifts: number; unfilled: number; with_warnings: number; hours: number; cost: string };
}

export interface ScheduleWeek {
  week_start: string;
  has_templates: boolean;
  schedule: Schedule | null;
}

export interface ShiftInput {
  schedule?: number;
  staff?: number | null;
  date?: string;
  start_time?: string;
  end_time?: string;
  role_required?: string;
}

export interface ShiftCandidate {
  staff_id: number;
  name: string;
  problems: string[];
  score: number; // 0–1
  hours_this_week: number;
}

export interface PortalShift {
  id: number;
  date: string;
  start_time: string;
  end_time: string;
  role: string;
  can_call_out: boolean;
}

export interface CalloutShift {
  id: number;
  date: string;
  start_time: string;
  end_time: string;
  role: string;
  week_start: string;
}

export interface CoverRequest {
  id: number;
  shift: CalloutShift;
}

export interface Callout {
  id: number;
  status: "open" | "covering" | "covered" | "escalated";
  reason: string;
  via: "link" | "sms";
  created_at: string;
  escalated_at: string | null;
  resolved_at: string | null;
  shift: CalloutShift;
  staff: { id: number; name: string } | null;
  replacement: { id: number; name: string } | null;
  requests: { staff_id: number; name: string; response: "pending" | "yes" | "no" | "late" | "blocked"; sent_at: string }[];
  options: { id: number; name: string }[];
}

export interface SentMessage {
  id: number;
  staff_id: number | null;
  staff_name: string | null;
  channel: Channel;
  type: "schedule_published" | "schedule_updated" | "reminder" | "cover_request" | "cover_update" | "owner_alert" | "reply";
  to: string;
  content: string;
  status: "queued" | "sending" | "sent" | "delivered" | "failed";
  error: string;
  sent_at: string | null;
  created_at: string;
}

export interface DemandStatus {
  has_data: boolean;
  locked: boolean;
  days_of_data: number;
  first_date: string | null;
  last_date: string | null;
  min_days_for_model: number;
  method: "model" | "average" | null;
  mae_pct: number | null;
  trained_at: string | null;
  training: boolean;
}

export interface DemandUploadResult {
  rows_read: number;
  rows_skipped: number;
  errors: string[];
  hours_imported: number;
  from_date: string;
  to_date: string;
  status: DemandStatus;
}

export interface StaffingTip {
  date: string;
  start_hour: number;
  end_hour: number;
  kind: "under" | "over";
  needed: number;
  scheduled: number;
  source: "rota" | "usual shifts";
}

export interface DemandWeek {
  week_start: string;
  enabled: boolean;
  locked: boolean;
  method: "model" | "average" | null;
  hours: { date: string; hour: number; demand: number; level: number }[];
  recommendations: StaffingTip[];
}

export interface RegisterInput {
  email: string;
  password: string;
  business_name: string;
  business_type: BusinessType;
  phone?: string;
}

// ---------- Errors ----------

type ErrorBody = Record<string, unknown> | null;

export class ApiError extends Error {
  constructor(
    public status: number,
    public body: ErrorBody,
  ) {
    super(ApiError.describe(status, body));
  }

  /** First message per field, for showing under form inputs. */
  get fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    if (!this.body) return out;
    for (const [key, value] of Object.entries(this.body)) {
      const first = Array.isArray(value) ? value[0] : value;
      if (typeof first === "string") out[key] = first;
    }
    return out;
  }

  private static describe(status: number, body: ErrorBody): string {
    const detail = body?.detail ?? (Array.isArray(body?.non_field_errors) ? body.non_field_errors[0] : undefined);
    if (typeof detail === "string") return detail;
    if (status === 429) return "Too many attempts. Please wait a minute and try again.";
    if (status >= 500) return "Something went wrong on our side. Please try again.";
    return `Request failed (${status}).`;
  }
}

// ---------- Core request ----------

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  auth?: boolean;
  token?: string;
}

async function request<T>(path: string, { method = "GET", body, auth = true, token }: RequestOptions = {}): Promise<T> {
  const h: Record<string, string> = { Accept: "application/json" };
  const isForm = body instanceof FormData; // fetch sets the multipart boundary itself
  if (body !== undefined && !isForm) h["Content-Type"] = "application/json";
  const access = token ?? (auth ? cookies().get(ACCESS_COOKIE)?.value : undefined);
  if (access) h.Authorization = `Bearer ${access}`;
  // Forward the real client IP so Django's rate limits apply per visitor, not per Next.js server.
  const clientIp = headers().get("x-forwarded-for")?.split(",")[0]?.trim() || headers().get("x-real-ip");
  if (clientIp) h["X-Forwarded-For"] = clientIp;

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method,
      headers: h,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    throw new ApiError(503, { detail: "Can't reach ShiftBrain right now. Please try again in a moment." });
  }

  if (res.status === 204) return undefined as T;
  const data: unknown = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data && typeof data === "object" ? (data as ErrorBody) : null);
  return data as T;
}

// ---------- Auth ----------

export const register = (input: RegisterInput) =>
  request<AuthTokens & { user: User }>("/api/auth/register/", { method: "POST", body: input, auth: false });

export const login = (email: string, password: string) =>
  request<AuthTokens>("/api/auth/login/", { method: "POST", body: { email, password }, auth: false });

export const logout = (refresh: string) =>
  request<void>("/api/auth/logout/", { method: "POST", body: { refresh }, auth: false });

export const getMe = () => request<User>("/api/auth/me/");

export const updateMe = (input: Partial<Pick<User, "phone">>) =>
  request<User>("/api/auth/me/", { method: "PATCH", body: input });

export const getOnboarding = () => request<Onboarding>("/api/auth/onboarding/");

// ---------- Billing ----------

export const getBilling = () => request<Billing>("/api/billing/");

export const startCheckout = (plan: "starter" | "pro") =>
  request<{ url: string }>("/api/billing/checkout/", { method: "POST", body: { plan } });

export const openBillingPortal = () => request<{ url: string }>("/api/billing/portal/", { method: "POST" });

export const updateBusiness =(input: Partial<Pick<Business, "name" | "type" | "timezone" | "shift_reminders">>) =>
  request<Business>("/api/auth/business/", { method: "PATCH", body: input });

// ---------- Staff ----------

export const listStaff = ({ includeInactive = false } = {}) =>
  request<StaffMember[]>(`/api/staff/${includeInactive ? "?include_inactive=1" : ""}`);

export const getStaff = (id: number) => request<StaffMember>(`/api/staff/${id}/`);

export const createStaff = (input: StaffInput) =>
  request<StaffMember>("/api/staff/", { method: "POST", body: input });

export const updateStaff = (id: number, input: Partial<StaffInput & { is_active: boolean }>) =>
  request<StaffMember>(`/api/staff/${id}/`, { method: "PATCH", body: input });

export const deactivateStaff = (id: number) => request<void>(`/api/staff/${id}/`, { method: "DELETE" });

export const regenerateStaffLink = (id: number) =>
  request<StaffMember>(`/api/staff/${id}/regenerate-link/`, { method: "POST" });

// ---------- Availability (owner) ----------

export const getAvailabilityOverview = (week?: string) =>
  request<AvailabilityOverview>(`/api/availability/${week ? `?week=${encodeURIComponent(week)}` : ""}`);

export const getStaffAvailability = (staffId: number, week?: string) =>
  request<PortalWeek>(`/api/availability/staff/${staffId}/${week ? `?week=${encodeURIComponent(week)}` : ""}`);

export const saveStaffAvailability = (staffId: number, input: AvailabilitySubmission) =>
  request<{ week_start: string | null; recurring: boolean; submitted_at: string }>(`/api/availability/staff/${staffId}/`, {
    method: "PUT",
    body: input,
  });

export const listTimeOff = (status?: TimeOffStatus) =>
  request<TimeOffRequest[]>(`/api/availability/time-off/${status ? `?status=${status}` : ""}`);

export const decideTimeOff = (id: number, approve: boolean) =>
  request<TimeOffRequest>(`/api/availability/time-off/${id}/${approve ? "approve" : "decline"}/`, { method: "POST" });

// ---------- Scheduling (owner) ----------

export const listTemplates = () => request<ShiftTemplate[]>("/api/scheduling/templates/");

export const createTemplate = (input: ShiftTemplateInput) =>
  request<ShiftTemplate>("/api/scheduling/templates/", { method: "POST", body: input });

export const deleteTemplate = (id: number) => request<void>(`/api/scheduling/templates/${id}/`, { method: "DELETE" });

export const applyTemplatePreset = () => request<ShiftTemplate[]>("/api/scheduling/templates/preset/", { method: "POST" });

export const copyTemplateDay =(fromWeekday: number, toWeekdays: number[]) =>
  request<ShiftTemplate[]>("/api/scheduling/templates/copy-day/", {
    method: "POST",
    body: { from_weekday: fromWeekday, to_weekdays: toWeekdays },
  });

export const getScheduleWeek = (week?: string) =>
  request<ScheduleWeek>(`/api/scheduling/schedules/${week ? `?week=${encodeURIComponent(week)}` : ""}`);

export const generateSchedule = (weekStart: string) =>
  request<Schedule>("/api/scheduling/schedules/generate/", { method: "POST", body: { week_start: weekStart } });

export const publishSchedule = (id: number) =>
  request<Schedule & { notified: number; unreachable: string[] }>(`/api/scheduling/schedules/${id}/publish/`, { method: "POST" });

export const getShiftCandidates = (
  scheduleId: number,
  q: { date: string; start: string; end: string; role: string; exclude?: number },
) => {
  const params = new URLSearchParams({ date: q.date, start: q.start, end: q.end, role: q.role });
  if (q.exclude) params.set("exclude", String(q.exclude));
  return request<ShiftCandidate[]>(`/api/scheduling/schedules/${scheduleId}/candidates/?${params}`);
};

export const createShift = (input: ShiftInput) => request<Schedule>("/api/scheduling/shifts/", { method: "POST", body: input });

export const updateShift = (id: number, input: ShiftInput) =>
  request<Schedule>(`/api/scheduling/shifts/${id}/`, { method: "PATCH", body: input });

export const deleteShift = (id: number) => request<Schedule>(`/api/scheduling/shifts/${id}/`, { method: "DELETE" });

// ---------- Demand prediction (owner) ----------

export const getDemandStatus = () => request<DemandStatus>("/api/predict/");

export const deleteDemandData = () => request<DemandStatus>("/api/predict/", { method: "DELETE" });

export const uploadDemandCsv = (file: File) => {
  const form = new FormData();
  form.append("file", file);
  return request<DemandUploadResult>("/api/predict/upload/", { method: "POST", body: form });
};

export const getDemandWeek = (week?: string) =>
  request<DemandWeek>(`/api/predict/week/${week ? `?week=${encodeURIComponent(week)}` : ""}`);

// ---------- Sick cover (owner) ----------

export const listCallouts = () => request<Callout[]>("/api/callouts/");

export const assignCallout = (id: number, staffId: number) =>
  request<Callout>(`/api/callouts/${id}/assign/`, { method: "POST", body: { staff: staffId } });

// ---------- Notifications (owner) ----------

export const listMessages = () => request<SentMessage[]>("/api/notifications/");

/** Dev only (DEBUG + console SMS backend): pretend a text arrived from `from`. */
export const simulateIncomingText = (from: string, body: string) =>
  request<{ result: string }>("/api/notifications/dev/inbound/", { method: "POST", body: { from, body } });

// ---------- Staff portal (magic link, no auth) ----------

export const listPortalShifts = (token: string) => request<PortalShift[]>(portal(token, "shifts/"), { auth: false });

export const callOut = (token: string, shiftId: number, reason: string) =>
  request<{ id: number; status: string; shift: CalloutShift }>(portal(token, "callouts/"), {
    method: "POST",
    body: { shift: shiftId, reason },
    auth: false,
  });

export const listCoverRequests = (token: string) => request<CoverRequest[]>(portal(token, "cover-requests/"), { auth: false });

export const answerCoverRequest = (token: string, id: number, answer: "yes" | "no") =>
  request<{ outcome: string; message: string }>(portal(token, `cover-requests/${id}/`), {
    method: "POST",
    body: { answer },
    auth: false,
  });

const portal = (token: string, path = "") => `/api/portal/${encodeURIComponent(token)}/${path}`;

export const getPortal = (token: string) => request<PortalStaff>(portal(token), { auth: false });

export const getPortalAvailability = (token: string, week?: string) =>
  request<PortalWeek>(portal(token, `availability/${week ? `?week=${encodeURIComponent(week)}` : ""}`), { auth: false });

export const savePortalAvailability = (token: string, input: AvailabilitySubmission) =>
  request<{ week_start: string | null; recurring: boolean; submitted_at: string }>(portal(token, "availability/"), {
    method: "PUT",
    body: input,
    auth: false,
  });

export const listPortalTimeOff = (token: string) =>
  request<TimeOffRequest[]>(portal(token, "time-off/"), { auth: false });

export const requestTimeOff = (token: string, input: TimeOffInput) =>
  request<TimeOffRequest>(portal(token, "time-off/"), { method: "POST", body: input, auth: false });

export const cancelTimeOff = (token: string, id: number) =>
  request<void>(portal(token, `time-off/${id}/`), { method: "DELETE", auth: false });
