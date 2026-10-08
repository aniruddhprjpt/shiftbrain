import Link from "next/link";
import { AddTemplateForm, CopyDayForm } from "@/components/calendar/TemplateForms";
import { ConfirmButton } from "@/components/staff/ConfirmButton";
import { ButtonLink } from "@/components/ui/Button";
import { listStaff, listTemplates, type BusinessType, type ShiftTemplate } from "@/lib/api";
import { formatTime } from "@/lib/format";
import { requireUser } from "@/lib/session";
import { applyPresetAction, deleteTemplateAction } from "../actions";

export const metadata = { title: "Shift setup" };

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

// Mirrors PRESETS in backend/apps/scheduling/views.py.
const PRESET_LABEL: Record<BusinessType, string> = { cafe: "cafe", restaurant: "restaurant", retail: "shop", salon: "salon", other: "" };
const PRESET_SUMMARY: Record<BusinessType, string> = {
  cafe: "Every day: 7am–3pm × 2 people, 11am–6pm × 1.",
  restaurant: "Tuesday–Sunday: 11am–4pm × 2 people, 5pm–11pm × 3.",
  retail: "Monday–Saturday: 9am–5:30pm × 2 people, noon–6pm × 1. Sunday 10am–4pm × 2.",
  salon: "Tuesday–Saturday: 9am–5:30pm × 2 people.",
  other: "Monday–Friday: 9am–5pm × 2 people.",
};

export default async function ShiftSetupPage() {
  const [templates, staff, me] = await Promise.all([listTemplates(), listStaff(), requireUser()]);
  const roles = Array.from(new Set(staff.flatMap((s) => s.role_tags))).sort();
  const byDay = DAYS.map((_, i) => templates.filter((t) => t.weekday === i));
  const total = templates.reduce((n, t) => n + t.headcount, 0);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link href="/schedule" className="text-sm text-ink-muted transition-colors hover:text-ink">
        ← Rota
      </Link>
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Your usual shifts</h1>
          <p className="mt-1 max-w-xl text-[15px] text-ink-muted">
            Tell ShiftBrain who you need and when. Set up one day, then copy it to the rest — you can tweak any day after.
          </p>
        </div>
        {total > 0 && <ButtonLink href="/schedule">Build the rota →</ButtonLink>}
      </header>

      {templates.length === 0 && (
        <section className="card flex flex-col gap-4 border-l-4 border-accent p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-semibold">In a hurry? Start from a typical {PRESET_LABEL[me.business.type] && `${PRESET_LABEL[me.business.type]} `}week</h2>
            <p className="mt-1 text-sm text-ink-muted">{PRESET_SUMMARY[me.business.type]} You can change anything afterwards.</p>
          </div>
          <form action={applyPresetAction} className="shrink-0">
            <ConfirmButton variant="primary">Use this</ConfirmButton>
          </form>
        </section>
      )}

      <div className="space-y-4">
        {byDay.map((list, weekday) => (
          <section key={weekday} className="card space-y-4 p-5">
            <div className="flex items-baseline justify-between gap-4">
              <h2 className="font-semibold">{DAYS[weekday]}</h2>
              <span className="text-sm text-ink-muted">
                {list.length === 0 ? "Closed / no shifts" : `${list.reduce((n, t) => n + t.headcount, 0)} people`}
              </span>
            </div>
            {list.length > 0 && (
              <ul className="divide-y divide-line">
                {list.map((t) => (
                  <TemplateRow key={t.id} template={t} />
                ))}
              </ul>
            )}
            <AddTemplateForm weekday={weekday} roles={roles} />
            {list.length > 0 && <CopyDayForm weekday={weekday} />}
          </section>
        ))}
      </div>
    </div>
  );
}

function TemplateRow({ template: t }: { template: ShiftTemplate }) {
  const overnight = t.end_time <= t.start_time;
  return (
    <li className="flex items-center gap-3 py-2.5">
      <span className="w-28 shrink-0 font-medium tabular-nums sm:w-36">
        {formatTime(t.start_time)}–{formatTime(t.end_time)}
        {overnight && <span className="ml-1 text-xs font-normal text-ink-muted">(next day)</span>}
      </span>
      <span className="flex-1 text-[15px]">
        {t.headcount} × <span className="capitalize">{t.role || "anyone"}</span>
      </span>
      <form action={deleteTemplateAction.bind(null, t.id)}>
        <ConfirmButton className="px-2 text-sm text-ink-muted transition-colors hover:text-danger">Remove</ConfirmButton>
      </form>
    </li>
  );
}
