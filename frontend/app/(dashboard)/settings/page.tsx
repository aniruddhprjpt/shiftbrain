import Link from "next/link";
import { SettingsForm } from "@/components/layout/SettingsForm";
import { TextSimulator } from "@/components/layout/TextSimulator";
import { listMessages, type SentMessage } from "@/lib/api";
import { requireUser } from "@/lib/session";

export const metadata = { title: "Settings" };

const TYPE_LABEL: Record<SentMessage["type"], string> = {
  schedule_published: "Rota",
  schedule_updated: "Rota change",
  reminder: "Reminder",
  cover_request: "Cover request",
  cover_update: "Cover update",
  owner_alert: "To you",
  reply: "Reply",
};

const STATUS_STYLE: Record<SentMessage["status"], string> = {
  queued: "bg-line text-ink-muted",
  sending: "bg-line text-ink-muted",
  sent: "bg-accent-soft text-accent",
  delivered: "bg-success-soft text-[#15803D]",
  failed: "bg-danger-soft text-danger",
};

const when = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: "Europe/London" });

export default async function SettingsPage() {
  const [me, messages] = await Promise.all([requireUser(), listMessages()]);
  return (
    <div className="mx-auto max-w-3xl space-y-10">
      <section className="space-y-4">
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <SettingsForm me={me} />
        <Link href="/settings/billing" className="card flex items-center justify-between px-6 py-4 transition-colors hover:bg-canvas">
          <span>
            <span className="block font-medium">Plan & billing</span>
            <span className="text-sm text-ink-muted">
              {me.business.access.early_access ? "Early access — free" : me.business.access.is_trial ? "Free trial" : (me.business.access.plan_name ?? "No active plan")}
            </span>
          </span>
          <span className="text-ink-faint" aria-hidden>
            →
          </span>
        </Link>
      </section>

      {process.env.NODE_ENV !== "production" && <TextSimulator />}

      <section id="messages" className="space-y-4" aria-labelledby="messages-heading">
        <div>
          <h2 id="messages-heading" className="text-lg font-semibold">
            Messages sent
          </h2>
          <p className="text-sm text-ink-muted">The last 50 texts and emails sent to your team.</p>
        </div>
        {messages.length === 0 ? (
          <div className="card px-6 py-10 text-center text-[15px] text-ink-muted">
            Nothing sent yet. When you publish a rota, everyone on it gets one message with their shifts.
          </div>
        ) : (
          <ul className="card divide-y divide-line">
            {messages.map((m) => (
              <li key={m.id} className="flex flex-col gap-1 px-5 py-3.5 sm:flex-row sm:items-start sm:gap-4">
                <div className="w-40 shrink-0 text-sm">
                  <p className="font-medium">{m.staff_name ?? m.to}</p>
                  <p className="text-xs text-ink-muted">{when.format(new Date(m.created_at))}</p>
                </div>
                <p className="min-w-0 flex-1 truncate text-sm text-ink-muted" title={m.content}>
                  <span className="mr-1.5 font-medium text-ink">{TYPE_LABEL[m.type]}</span>
                  {m.content.split("\n").slice(0, 2).join(" · ")}
                </p>
                <div className="flex shrink-0 items-center gap-2 text-xs">
                  <span className="uppercase text-ink-faint">{m.channel}</span>
                  <span className={`rounded-full px-2 py-0.5 font-medium capitalize ${STATUS_STYLE[m.status]}`} title={m.error || undefined}>
                    {m.status}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
