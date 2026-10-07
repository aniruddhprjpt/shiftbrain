import Link from "next/link";
import type { Onboarding } from "@/lib/api";

/** Signup → first published rota in under 10 minutes. Disappears once a rota is published. */
export function GettingStarted({ progress: p, week }: { progress: Onboarding; week: string }) {
  if (p.published) return null;
  const steps = [
    { done: p.staff > 0, label: "Add your team", href: "/staff/new", hint: "Name, mobile and roles — a minute each." },
    { done: p.shifts_set_up, label: "Set up your usual shifts", href: "/schedule/setup", hint: "Or start from a typical week in one click." },
    {
      done: p.availability_replies > 0,
      label: "Send your team their links",
      href: `/availability?week=${week}`,
      hint: "Optional — anyone who doesn't reply is treated as free.",
      optional: true,
    },
    { done: p.generated, label: "Generate your first rota", href: `/schedule?week=${week}`, hint: "One click. Takes about a second." },
    { done: p.published, label: "Publish it", href: `/schedule?week=${week}`, hint: "Everyone gets their shifts by text." },
  ];
  const required = steps.filter((s) => !s.optional);
  const doneCount = required.filter((s) => s.done).length;
  const next = steps.find((s) => !s.done && !s.optional) ?? steps.find((s) => !s.done);

  return (
    <section className="card p-5 sm:p-6" aria-labelledby="getting-started">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="getting-started" className="font-semibold">
          Getting started
        </h2>
        <span className="text-sm text-ink-muted">
          {doneCount} of {required.length} done
        </span>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-line" aria-hidden>
        <div className="h-full rounded-full bg-accent transition-[width]" style={{ width: `${(doneCount / required.length) * 100}%` }} />
      </div>
      <ol className="mt-4 grid gap-2 sm:grid-cols-5">
        {steps.map((s, i) => {
          const isNext = s === next;
          return (
            <li key={s.label}>
              <Link
                href={s.href}
                className={`block h-full rounded-btn p-3 text-sm transition-colors ${isNext ? "bg-accent-soft ring-1 ring-accent" : "hover:bg-canvas"}`}
                aria-current={isNext ? "step" : undefined}
              >
                <span className={`mb-1 flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${s.done ? "bg-success text-white" : isNext ? "bg-accent text-white" : "bg-line text-ink-muted"}`}>
                  {s.done ? "✓" : i + 1}
                </span>
                <span className={`block font-medium ${s.done ? "text-ink-muted line-through decoration-ink-faint" : ""}`}>{s.label}</span>
                <span className="mt-0.5 block text-xs text-ink-muted">{s.hint}</span>
              </Link>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
