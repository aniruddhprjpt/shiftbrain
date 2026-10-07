"use server";

import { revalidatePath } from "next/cache";
import { ApiError, deleteDemandData, uploadDemandCsv, type DemandUploadResult } from "@/lib/api";

export interface UploadState {
  result?: DemandUploadResult;
  error?: string;
}

export async function uploadAction(_: UploadState, form: FormData): Promise<UploadState> {
  const file = form.get("file");
  if (!(file instanceof File) || file.size === 0) return { error: "Choose a CSV file first." };
  if (file.size > 5 * 1024 * 1024) return { error: "That file is over 5 MB. Export a shorter date range, or hourly totals." };
  try {
    const result = await uploadDemandCsv(file);
    revalidatePath("/", "layout");
    return { result };
  } catch (e) {
    return { error: e instanceof ApiError && e.status < 500 ? e.message : "Upload failed. Please try again." };
  }
}

export async function deleteDemandAction() {
  await deleteDemandData();
  revalidatePath("/", "layout");
}
