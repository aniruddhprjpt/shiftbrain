"use server";

import { revalidatePath } from "next/cache";
import { ApiError, updateBusiness, updateMe } from "@/lib/api";

export interface SettingsState {
  ok?: boolean;
  error?: string;
  fieldErrors?: Record<string, string>;
}

export async function saveSettingsAction(_: SettingsState, form: FormData): Promise<SettingsState> {
  try {
    await updateBusiness({ name: String(form.get("name") ?? "").trim(), shift_reminders: form.get("shift_reminders") === "on" });
    await updateMe({ phone: String(form.get("phone") ?? "").trim() });
  } catch (e) {
    if (e instanceof ApiError && e.status === 400) return { fieldErrors: e.fieldErrors };
    if (e instanceof ApiError && e.status === 403) return { error: "Only the business owner can change these settings." };
    return { error: e instanceof ApiError ? e.message : "Couldn't save. Please try again." };
  }
  revalidatePath("/", "layout");
  return { ok: true };
}
