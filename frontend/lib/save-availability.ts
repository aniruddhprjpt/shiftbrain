// Server-side helper shared by the staff and owner "save availability" actions.
import { ApiError } from "./api";

export type SaveAvailabilityResult =
  | { ok: true; submittedAt: string }
  | { ok: false; error: string; dayErrors?: Record<string, string> };

const SOMETHING_WRONG = "Couldn't save — check your connection and try again.";

export async function runAvailabilitySave(call: () => Promise<{ submitted_at: string }>): Promise<SaveAvailabilityResult> {
  try {
    const res = await call();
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
    return { ok: false, error: e.status >= 500 ? SOMETHING_WRONG : e.message };
  }
}
