"use server";

import { revalidatePath } from "next/cache";
import { ApiError, cancelTimeOff, requestTimeOff, savePortalAvailability, type AvailabilitySubmission } from "@/lib/api";
import { runAvailabilitySave, type SaveAvailabilityResult } from "@/lib/save-availability";

const SOMETHING_WRONG = "Couldn't save — check your signal and try again.";

export async function saveAvailabilityAction(token: string, input: AvailabilitySubmission): Promise<SaveAvailabilityResult> {
  return runAvailabilitySave(() => savePortalAvailability(token, input));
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
