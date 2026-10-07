"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import {
  ApiError,
  applyTemplatePreset,
  assignCallout,
  copyTemplateDay,
  createShift,
  createTemplate,
  deleteShift,
  deleteTemplate,
  generateSchedule,
  getShiftCandidates,
  publishSchedule,
  updateShift,
  type ShiftCandidate,
  type ShiftInput,
} from "@/lib/api";

export interface ActionState {
  ok?: boolean;
  error?: string;
  fieldErrors?: Record<string, string>;
}

function toState(e: unknown, fallback: string): ActionState {
  if (e instanceof ApiError && e.status === 400) {
    const fieldErrors = e.fieldErrors;
    return { fieldErrors, error: fieldErrors.detail ?? fieldErrors.non_field_errors };
  }
  if (e instanceof ApiError && e.status < 500) return { error: e.message };
  return { error: fallback };
}

const refresh = () => revalidatePath("/schedule", "layout");

// ---------- Rota ----------

export async function generateAction(week: string, _: ActionState): Promise<ActionState> {
  try {
    await generateSchedule(week);
  } catch (e) {
    return toState(e, "Couldn't build the rota. Please try again.");
  }
  refresh();
  return { ok: true };
}

export async function publishAction(scheduleId: number, week: string) {
  const res = await publishSchedule(scheduleId);
  refresh();
  redirect(`/schedule?week=${week}&sent=${res.notified}&missed=${res.unreachable.length}`);
}

export async function saveShiftAction(shiftId: number | null, input: ShiftInput): Promise<ActionState> {
  try {
    if (shiftId === null) await createShift(input);
    else await updateShift(shiftId, input);
  } catch (e) {
    return toState(e, "Couldn't save that shift. Please try again.");
  }
  refresh();
  return { ok: true };
}

export async function deleteShiftAction(shiftId: number): Promise<ActionState> {
  try {
    await deleteShift(shiftId);
  } catch (e) {
    return toState(e, "Couldn't delete that shift. Please try again.");
  }
  refresh();
  return { ok: true };
}

export async function candidatesAction(
  scheduleId: number,
  q: { date: string; start: string; end: string; role: string; exclude?: number },
): Promise<ShiftCandidate[]> {
  return getShiftCandidates(scheduleId, q);
}

// ---------- Sick cover ----------

export async function assignCoverAction(calloutId: number, staffId: number) {
  await assignCallout(calloutId, staffId);
  refresh();
}

// ---------- Shift setup (templates) ----------

export async function createTemplateAction(weekday: number, _: ActionState, form: FormData): Promise<ActionState> {
  const s = (k: string) => String(form.get(k) ?? "").trim();
  try {
    await createTemplate({
      weekday,
      start_time: s("start_time"),
      end_time: s("end_time"),
      role: s("role"),
      headcount: Number(s("headcount") || 1),
    });
  } catch (e) {
    return toState(e, "Couldn't add that shift. Please try again.");
  }
  refresh();
  return { ok: true };
}

export async function applyPresetAction() {
  await applyTemplatePreset();
  refresh();
}

export async function deleteTemplateAction(id: number) {
  await deleteTemplate(id);
  refresh();
}

export async function copyDayAction(fromWeekday: number, _: ActionState, form: FormData): Promise<ActionState> {
  const to = form.getAll("to").map(Number);
  if (to.length === 0) return { error: "Tick at least one day." };
  try {
    await copyTemplateDay(fromWeekday, to);
  } catch (e) {
    return toState(e, "Couldn't copy. Please try again.");
  }
  refresh();
  return { ok: true };
}
