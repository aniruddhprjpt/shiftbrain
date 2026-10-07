"use server";

import { revalidatePath } from "next/cache";
import { ApiError, cancelTimeOff, requestTimeOff, savePortalAvailability, type AvailabilitySubmission } from "@/lib/api";

const SOMETHING_WRONG = "Couldn't save — check your signal and try again.";

export type SaveAvailabilityResult =
  | { ok: true; submittedAt: string }
  | { ok: false; error: string; dayErrors?: Record<string, string> };

export async function saveAvailabilityAction(token: string, input: AvailabilitySubmission): Promise<SaveAvailabilityResult> {
  try {
    const res = await savePortalAvailability(token, input);
    return { ok: true, submittedAt: res.submitted_at };
  } catch (e) {
    if (!(e instanceof ApiError)) return { ok: false, error: SOMETHING_WRONG };
    if (e.status === 400) {
      const days = e.body?.days;
      const dayErrors =
        days && typeof days === "object" && !Array.isArray(days)
          ? Object.fromEntries(Object.entries(days).map(([k, v]) => [k, Array.isArray(v) ? String(v[0]) : String(v)]))
          : undefined;
      const fields = e.fieldErrors;
      return {
        ok: false,
        error: fields.week_start ?? fields.notes ?? (Array.isArray(days) ? String(days[0]) : "Some days need fixing — see below."),
        dayErrors,
      };
    }
    if (e.status === 404) return { ok: false, error: "This link no longer works. Ask your manager for a new one." };
    return { ok: false, error: e.status >= 500 || e.status === 503 ? SOMETHING_WRONG : e.message };
  }
}

export interface TimeOffFormState {
  ok?: boolean;
  error?: string;
  fieldErrors?: Record<string, string>;
}

export async function requestTimeOffAction(token: string, _: TimeOffFormState, form: FormData): Promise<TimeOffFormState> {
  const s = (k: string) => String(form.get(k) ?? "").trim();
  const start = s("start_date");
  const end = s("end_date") || start;
  if (!start) return { fieldErrors: { start_date: "Pick the first day you need off." } };
  try {
    await requestTimeOff(token, { start_date: start, end_date: end, reason: s("reason") });
  } catch (e) {
    if (e instanceof ApiError && e.status === 400) return { fieldErrors: e.fieldErrors };
    return { error: e instanceof ApiError && e.status < 500 ? e.message : SOMETHING_WRONG };
  }
  revalidatePath(`/s/${token}`);
  return { ok: true };
}

export async function cancelTimeOffAction(token: string, id: number) {
  try {
    await cancelTimeOff(token, id);
  } catch (e) {
    // 409: the manager answered in the meantime — the refreshed list will show that.
    if (!(e instanceof ApiError && (e.status === 409 || e.status === 404))) throw e;
  }
  revalidatePath(`/s/${token}`);
}
