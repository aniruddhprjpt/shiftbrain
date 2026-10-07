import { assignCoverAction } from "@/app/(dashboard)/schedule/actions";
import { ConfirmButton } from "@/components/staff/ConfirmButton";
import type { Callout } from "@/lib/api";
import { formatDayShort, formatTime } from "@/lib/format";

const ANSWER: Record<Callout["requests"][number]["response"], string> = {
  pending: "waiting",
  yes: "yes",
  no: "no",
  late: "too late",
  blocked: "can't (rules)",
};

function ago(iso: string): string {
  const mins = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60_000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.round(mins / 60);
  return `${hours} hour${hours === 1 ? "" : "s"} ago`;
}

/** Sick calls the agent is working on (or just finished). Shown above the rota. */
export function SickCoverPanel({ callouts }: { callouts: Callout[] }) {
  if (callouts.length === 0) return null;
  return (
    <section aria-labelledby="cover-heading" className="space-y-3">
      <h2 id="cover-heading" className="sr-only">
        Sick cover
      </h2>
      {callouts.map((c) => {
        const who = c.staff?.name.split(" ")[0] ?? "Someone";
        const when = `${formatDayShort(c.shift.date)} ${formatTime(c.shift.start_time)}–${formatTime(c.shift.end_time)}`;
        const tone =
          c.status === "covered" ? "border-success" : c.status === "escalated" ? "border-danger" : "border-warning";
        return (
          <article key={c.id} className={`card border-l-4 p-5 ${tone}`}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p className="font-medium">
                {who} can&apos;t make {when}
                {c.shift.role && <span className="capitalize text-ink-muted"> · {c.shift.role}</span>}
                {c.reason && <span className="font-normal text-ink-muted"> — “{c.reason}”</span>}
              </p>
              <span className="text-xs text-ink-muted">
                {c.via === "sms" ? "by text" : "via their link"} · {ago(c.created_at)}
              </span>
            </div>

            {c.status === "covered" ? (
              <p className="mt-2 text-sm text-[#15803D]">✓ {c.replacement?.name ?? "Someone"} is covering. Rota updated.</p>
            ) : (
              <>
                <p className="mt-2 text-sm text-ink-muted">
                  {c.status === "escalated" ? (
                    <span className="font-medium text-danger">No cover yet — over to you. </span>
                  ) : (
                    <span className="font-medium text-[#B45309]">Finding cover… </span>
                  )}
                  {c.requests.length > 0
                    ? `Asked ${c.requests.map((r) => `${r.name.split(" ")[0]} (${ANSWER[r.response]})`).join(", ")}.`
                    : "Nobody else can take it without breaking hours or rest rules."}
                </p>
                {c.status === "escalated" && c.options.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {c.options.map((o) => (
                      <form key={o.id} action={assignCoverAction.bind(null, c.id, o.id)}>
                        <ConfirmButton variant="secondary" message={`Put ${o.name} on ${when}? We'll text them.`}>
                          Put {o.name.split(" ")[0]} on it
                        </ConfirmButton>
                      </form>
                    ))}
                  </div>
                )}
              </>
            )}
          </article>
        );
      })}
    </section>
  );
}
