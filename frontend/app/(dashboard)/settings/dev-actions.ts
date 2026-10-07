"use server";

import { revalidatePath } from "next/cache";
import { ApiError, simulateIncomingText } from "@/lib/api";

export interface SimulateState {
  result?: string;
  error?: string;
}

/** Dev only: pretend a staff member (or the owner) texted our number. */
export async function simulateTextAction(_: SimulateState, form: FormData): Promise<SimulateState> {
  try {
    const res = await simulateIncomingText(String(form.get("from") ?? ""), String(form.get("body") ?? ""));
    revalidatePath("/", "layout");
    return { result: res.result };
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return { error: "Only available in development with the console SMS backend." };
    return { error: e instanceof ApiError ? Object.values(e.fieldErrors)[0] ?? e.message : "Failed." };
  }
}
