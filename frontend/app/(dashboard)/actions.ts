"use server";

import { cookies } from "next/headers";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import {
  ApiError,
  createStaff,
  deactivateStaff,
  decideTimeOff,
  logout,
  regenerateStaffLink,
  saveStaffAvailability,
  updateStaff,
  type AvailabilitySubmission,
  type Channel,
  type StaffInput,
} from "@/lib/api";
import { REFRESH_COOKIE } from "@/lib/cookies";
import { runAvailabilitySave, type SaveAvailabilityResult } from "@/lib/save-availability";
import { clearSession } from "@/lib/session";

export async function logoutAction() {
  const refresh = cookies().get(REFRESH_COOKIE)?.value;
  if (refresh) await logout(refresh).catch(() => undefined); // already-expired tokens are fine
  clearSession();
  redirect("/login");
}

export interface StaffFormState {
  error?: string;
  fieldErrors?: Record<string, string>;
}

function parseStaffForm(form: FormData): StaffInput {
  const s = (k: string) => String(form.get(k) ?? "").trim();
  return {
    name: s("name"),
    phone: s("phone"),
    email: s("email"),
    role_tags: s("role_tags").split(",").map((t) => t.trim()).filter(Boolean),
    hourly_rate: s("hourly_rate").replace(/^£/, "") || "0",
    max_hours_week: Number(s("max_hours_week") || 48),
    seniority_level: Number(s("seniority_level") || 1),
    preferred_channel: (s("preferred_channel") || "sms") as Channel,
  };
}

export async function saveStaffAction(id: number | null, _: StaffFormState, form: FormData): Promise<StaffFormState> {
  let savedId: number;
  try {
    const input = parseStaffForm(form);
    savedId = id === null ? (await createStaff(input)).id : (await updateStaff(id, input)).id;
  } catch (e) {
    if (e instanceof ApiError && e.status === 400) return { fieldErrors: e.fieldErrors };
    return { error: e instanceof ApiError ? e.message : "Couldn't save. Please try again." };
  }
  revalidatePath("/staff");
  redirect(id === null ? `/staff/${savedId}?created=1` : "/staff");
}

export async function saveStaffAvailabilityAction(staffId: number, input: AvailabilitySubmission): Promise<SaveAvailabilityResult> {
  const result = await runAvailabilitySave(() => saveStaffAvailability(staffId, input));
  if (result.ok) revalidatePath("/availability");
  return result;
}

export async function decideTimeOffAction(id: number, approve: boolean) {
  await decideTimeOff(id, approve);
  revalidatePath("/availability");
}

export async function regenerateLinkAction(id: number) {
  await regenerateStaffLink(id);
  revalidatePath(`/staff/${id}`);
}

export async function setStaffActiveAction(id: number, active: boolean) {
  if (active) await updateStaff(id, { is_active: true });
  else await deactivateStaff(id);
  revalidatePath("/staff");
  redirect("/staff");
}
