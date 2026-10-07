"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import {
  ApiError,
  answerCoverRequest,
  callOut,
  cancelTimeOff,
  requestTimeOff,
  savePortalAvailability,
  type AvailabilitySubmission,
} from "@/lib/api";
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

export interface SimpleState {
  ok?: boolean;
  message?: string;
  error?: string;
}

export async function callOutAction(token: string, shiftId: number, _: SimpleState, form: FormData): Promise<SimpleState> {
  try {
    await callOut(token, shiftId, String(form.get("reason") ?? "").trim());
  } catch (e) {
    return { error: e instanceof ApiError && e.status < 500 ? e.message : SOMETHING_WRONG };
  }
  // The shift leaves their list, so confirm at page level rather than inside the (now gone) row.
  redirect(`/s/${token}?called_out=1`);
}

export async function answerCoverAction(token: string, requestId: number, answer: "yes" | "no"): Promise<SimpleState> {
  try {
    const res = await answerCoverRequest(token, requestId, answer);
    // No revalidate: the card stays to show the answer; the shift list updates on next visit.
    return { ok: res.outcome === "yes" || res.outcome === "no", message: res.message };
  } catch (e) {
    return { error: e instanceof ApiError && e.status < 500 ? e.message : SOMETHING_WRONG };
  }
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
