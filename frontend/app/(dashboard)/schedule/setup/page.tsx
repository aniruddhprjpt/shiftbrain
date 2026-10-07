import Link from "next/link";
import { AddTemplateForm, CopyDayForm } from "@/components/calendar/TemplateForms";
import { ConfirmButton } from "@/components/staff/ConfirmButton";
import { ButtonLink } from "@/components/ui/Button";
import { listStaff, listTemplates, type ShiftTemplate } from "@/lib/api";
import { formatTime } from "@/lib/format";
import { deleteTemplateAction } from "../actions";

export const metadata = { title: "Shift setup" };

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default async function ShiftSetupPage() {
  const [templates, staff] = await Promise.all([listTemplates(), listStaff()]);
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
      <span className="w-36 font-medium tabular-nums">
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
