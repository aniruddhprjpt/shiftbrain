import Link from "next/link";
import { DemandHeatmap, HeatLegend } from "@/components/demand/DemandHeatmap";
import { StaffingTips } from "@/components/demand/StaffingTips";
import { UploadForm } from "@/components/demand/UploadForm";
import { ConfirmButton } from "@/components/staff/ConfirmButton";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { getDemandStatus, getDemandWeek, type DemandStatus } from "@/lib/api";
import { addDays, formatDayMonth } from "@/lib/format";
import { deleteDemandAction } from "./actions";

export const metadata = { title: "Busy times" };

export default async function DemandPage({ searchParams }: { searchParams: { week?: string } }) {
  const [status, week] = await Promise.all([getDemandStatus(), getDemandWeek(searchParams.week)]);
  if (status.locked) {
    return (
      <div className="mx-auto max-w-2xl">
        <EmptyState
          title="See your busy times coming"
          body="Upload past sales and ShiftBrain predicts when you'll be busy, tints your rota, and tells you where it's thin. Part of the Pro plan."
          action={<ButtonLink href="/settings/billing">See plans</ButtonLink>}
        />
      </div>
    );
  }
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Busy times</h1>
        <p className="mt-1 max-w-2xl text-[15px] text-ink-muted">
          Upload past sales from your till and ShiftBrain predicts when you&apos;ll be busy — then tells you where your rota is thin or overstaffed.
          Optional: everything else works without it.
        </p>
      </header>

      <section className="card space-y-4 p-6" aria-labelledby="upload-heading">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="upload-heading" className="font-semibold">
            {status.has_data ? "Your sales data" : "Upload your sales"}
          </h2>
          <a href="/sales-template.csv" download className="text-sm text-accent hover:underline">
            Download a template
          </a>
        </div>
        {status.has_data ? <DataStatus status={status} /> : <FormatHelp />}
        <UploadForm hasData={status.has_data} />
      </section>

      {week.enabled && (
        <>
          <section className="card space-y-4 p-6" aria-labelledby="forecast-heading">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="forecast-heading" className="font-semibold">
                Predicted busyness
              </h2>
              <nav aria-label="Week" className="flex items-center gap-1 text-sm">
                <Link href={`/demand?week=${addDays(week.week_start, -7)}`} aria-label="Previous week" className="rounded-btn px-2 py-1 text-ink-muted hover:bg-canvas hover:text-ink">
                  ←
                </Link>
                <span className="min-w-[8rem] text-center font-medium">
                  {formatDayMonth(week.week_start)} – {formatDayMonth(addDays(week.week_start, 6))}
                </span>
                <Link href={`/demand?week=${addDays(week.week_start, 7)}`} aria-label="Next week" className="rounded-btn px-2 py-1 text-ink-muted hover:bg-canvas hover:text-ink">
                  →
                </Link>
              </nav>
            </div>
            <DemandHeatmap week={week} />
            <HeatLegend />
          </section>

          <section className="card space-y-4 p-6" aria-labelledby="tips-heading">
            <div>
              <h2 id="tips-heading" className="font-semibold">
                Staffing suggestions
              </h2>
              <p className="text-sm text-ink-muted">Compared with this week&apos;s rota, or your usual shifts if there isn&apos;t one yet.</p>
            </div>
            <StaffingTips tips={week.recommendations} />
            <Link href="/schedule/setup" className="inline-block text-sm text-accent hover:underline">
              Adjust usual shifts →
            </Link>
          </section>
        </>
      )}

      {status.has_data && (
        <section className="flex flex-col gap-3 rounded-card border border-line p-5 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm text-ink-muted">Uploaded the wrong file? Remove all sales data and start again.</p>
          <form action={deleteDemandAction}>
            <ConfirmButton variant="danger" message="Delete all sales data and predictions? Your rotas aren't affected.">
              Remove sales data
            </ConfirmButton>
          </form>
        </section>
      )}
    </div>
  );
}

function DataStatus({ status: s }: { status: DemandStatus }) {
  const weeksShort = Math.ceil((s.min_days_for_model - s.days_of_data) / 7);
  return (
    <dl className="grid gap-4 sm:grid-cols-3">
      <div>
        <dt className="text-xs text-ink-muted">Data</dt>
        <dd className="font-medium">
          {s.days_of_data} days{s.first_date && s.last_date ? ` · ${formatDayMonth(s.first_date)} – ${formatDayMonth(s.last_date)}` : ""}
        </dd>
      </div>
      <div>
        <dt className="text-xs text-ink-muted">Predictions</dt>
        <dd className="font-medium">
          {s.training
            ? "Learning from your data…"
            : s.method === "model"
              ? "Learning your patterns"
              : s.days_of_data < s.min_days_for_model
                ? `Weekday averages — ${weeksShort} more week${weeksShort === 1 ? "" : "s"} of data for smarter predictions`
                : "Weekday averages (most accurate for your data)"}
        </dd>
      </div>
      <div>
        <dt className="text-xs text-ink-muted">Typical error</dt>
        <dd className="font-medium">{s.mae_pct !== null ? `±${Math.round(s.mae_pct)}%` : "—"}</dd>
      </div>
    </dl>
  );
}

function FormatHelp() {
  return (
    <div className="space-y-2 text-[15px] text-ink-muted">
      <p>Export sales from your till or POS as a CSV. Either works:</p>
      <ul className="list-inside list-disc space-y-1">
        <li>
          Hourly totals — columns like <code className="rounded bg-canvas px-1">date, hour, sales</code>
        </li>
        <li>
          Every sale — columns like <code className="rounded bg-canvas px-1">timestamp, amount</code> (we add them up)
        </li>
      </ul>
      <p>Dates are read UK-style (day first). Four weeks or more gives the best predictions.</p>
    </div>
  );
}
