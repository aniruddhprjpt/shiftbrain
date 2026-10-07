"use client";

import { useFormState } from "react-dom";
import { uploadAction, type UploadState } from "@/app/(dashboard)/demand/actions";
import { FormError } from "@/components/ui/Field";
import { SubmitButton } from "@/components/ui/SubmitButton";
import { formatDayMonth } from "@/lib/format";

export function UploadForm({ hasData }: { hasData: boolean }) {
  const [state, action] = useFormState<UploadState, FormData>(uploadAction, {});
  const r = state.result;
  return (
    <form action={action} className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <input
          type="file"
          name="file"
          accept=".csv,text/csv"
          required
          className="block w-full text-sm text-ink-muted file:mr-3 file:min-h-[40px] file:cursor-pointer file:rounded-btn file:border-0 file:bg-accent-soft file:px-4 file:font-medium file:text-accent hover:file:bg-accent/15"
        />
        <SubmitButton pendingText="Reading your sales…" className="shrink-0">
          {hasData ? "Add more data" : "Upload sales"}
        </SubmitButton>
      </div>
      <FormError message={state.error} />
      {r && (
        <div role="status" className="rounded-btn bg-success-soft px-4 py-3 text-sm text-[#15803D]">
          ✓ Imported {r.hours_imported.toLocaleString("en-GB")} hours of sales ({formatDayMonth(r.from_date)} – {formatDayMonth(r.to_date)}).
          {r.rows_skipped > 0 && (
            <span className="mt-1 block text-[#B45309]">
              Skipped {r.rows_skipped} row{r.rows_skipped === 1 ? "" : "s"} we couldn&apos;t read — e.g. {r.errors[0]}
            </span>
          )}
        </div>
      )}
    </form>
  );
}
