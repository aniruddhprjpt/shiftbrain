import type { Metadata } from "next";
import Link from "next/link";
import { ButtonLink } from "@/components/ui/Button";
import { heat, staffColor } from "@/lib/colors";
import { COMPARISON, PLANS } from "@/lib/plans";
import { BILLING_ENABLED } from "@/lib/site";

export const metadata: Metadata = {
  title: { absolute: "ShiftBrain — AI staff rotas for cafes, restaurants, shops & salons" },
  description:
    "Stop building rotas. ShiftBrain collects your team's availability, builds a fair, legal rota in one click, and finds sick cover by text. From £19/month. 14-day free trial, no card.",
};

const CTA = BILLING_ENABLED ? "Start free — 14 days, no card" : "Start free — early access";

export default function Home() {
  return (
    <div className="bg-canvas">
      <SiteHeader />
      <main>
        <Hero />
        <Steps />
        <Features />
        <Pricing />
        <Faq />
        <FinalCta />
      </main>
      <SiteFooter />
    </div>
  );
}

function SiteHeader() {
  return (
    <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5 sm:px-6">
      <Link href="/" className="text-lg font-bold text-accent">
        ShiftBrain
      </Link>
      <nav className="flex items-center gap-1 text-[15px] sm:gap-3">
        <a href="#pricing" className="hidden rounded-btn px-3 py-2 text-ink-muted transition-colors hover:text-ink sm:inline">
          Pricing
        </a>
        <Link href="/login" className="rounded-btn px-3 py-2 text-ink-muted transition-colors hover:text-ink">
          Log in
        </Link>
        <ButtonLink href="/signup" className="min-h-[40px]">
          Start free
        </ButtonLink>
      </nav>
    </header>
  );
}

function Hero() {
  return (
    <section className="mx-auto grid max-w-6xl items-center gap-12 px-4 pb-20 pt-10 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:pt-16">
      <div>
        <p className="mb-4 inline-flex rounded-full bg-accent-soft px-3 py-1 text-sm font-medium text-accent">For cafes, restaurants, shops & salons</p>
        <h1 className="text-4xl font-bold leading-[1.1] tracking-tight sm:text-5xl lg:text-[3.5rem]">Stop building rotas. Let AI do it.</h1>
        <p className="mt-6 max-w-xl text-lg leading-relaxed text-ink-muted">
          Your team sends availability from their phones. ShiftBrain builds a fair rota that follows UK working-time rules — in one click. When someone calls in
          sick, it finds cover by text while you get on with your day.
        </p>
        <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
          <ButtonLink href="/signup" className="min-h-[52px] px-6 text-base">
            {CTA}
          </ButtonLink>
          <span className="text-sm text-ink-muted">Set up in under 10 minutes</span>
        </div>
      </div>
      <RotaPreview />
    </section>
  );
}

/** A static picture of the product, drawn with the same styles as the real rota. */
function RotaPreview() {
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const rows: { time: string; level: number[]; people: (number | null)[][] }[] = [
    { time: "7am–3pm", level: [0.3, 0.3, 0.35, 0.3, 0.45, 0.8], people: [[1, 2], [3, 1], [2, 4], [3, 2], [1, 4], [2, 3, 5]] },
    { time: "3pm–10pm", level: [0.2, 0.2, 0.25, 0.3, 0.9, 1], people: [[4], [5], [3], [1], [5, 2, null], [4, 1, 3]] },
  ];
  const names = ["", "Priya", "Sam", "Jess", "Tom", "Leo"];
  return (
    <div className="relative" aria-label="Example of a ShiftBrain rota" role="img">
      <div className="card overflow-hidden p-4 sm:p-5">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <p className="font-semibold">Rota · 19 – 24 Oct</p>
            <p className="text-xs text-ink-muted">Generated in 0.1s · all rules met</p>
          </div>
          <span className="rounded-btn bg-accent px-3 py-1.5 text-xs font-medium text-white">Publish</span>
        </div>
        <div className="grid grid-cols-[3.5rem_repeat(6,minmax(0,1fr))] gap-1 text-[11px]">
          <span />
          {days.map((d) => (
            <span key={d} className="pb-1 text-center font-medium text-ink-muted">
              {d}
            </span>
          ))}
          {rows.map((row) => (
            <Row key={row.time} row={row} names={names} />
          ))}
        </div>
      </div>
      <div className="card absolute -bottom-14 right-4 hidden max-w-[15rem] p-3 text-xs shadow-[0_8px_24px_rgba(26,26,46,0.12)] sm:block">
        <p className="font-medium">🤒 Tom can&apos;t make Fri 3pm</p>
        <p className="mt-1 text-ink-muted">Texted Jess, Leo & Sam…</p>
        <p className="mt-1 font-medium text-[#15803D]">✓ Jess is covering</p>
      </div>
    </div>
  );
}

function Row({ row, names }: { row: { time: string; level: number[]; people: (number | null)[][] }; names: string[] }) {
  return (
    <>
      <span className="py-2 pr-1 font-medium leading-tight text-ink-muted">{row.time}</span>
      {row.people.map((cell, i) => (
        <div key={i} className="flex flex-col gap-1 rounded-[6px] p-1" style={{ background: heat(row.level[i] ?? 0) }}>
          {cell.map((id, j) =>
            id === null ? (
              <span key={j} className="truncate rounded-full border border-dashed border-danger/60 bg-white px-1.5 py-0.5 text-danger">
                Open
              </span>
            ) : (
              <span key={j} className={`truncate rounded-full px-1.5 py-0.5 text-center font-medium ring-1 sm:text-left ${staffColor(id)}`}>
                <span className="sm:hidden">{names[id]?.[0]}</span>
                <span className="hidden sm:inline">{names[id]}</span>
              </span>
            ),
          )}
        </div>
      ))}
    </>
  );
}

const STEPS = [
  {
    title: "Your team sends availability",
    body: "Everyone gets a private link — no app, no password. They tap the days they can work. Works on any phone.",
    icon: (
      <svg viewBox="0 0 48 48" className="h-12 w-12" aria-hidden>
        <rect x="12" y="4" width="24" height="40" rx="5" fill="#EFEEFF" stroke="#6C63FF" strokeWidth="2" />
        <rect x="17" y="13" width="14" height="5" rx="2.5" fill="#22C55E" />
        <rect x="17" y="21" width="14" height="5" rx="2.5" fill="#F59E0B" />
        <rect x="17" y="29" width="14" height="5" rx="2.5" fill="#22C55E" />
      </svg>
    ),
  },
  {
    title: "AI builds the rota",
    body: "Matches roles, availability and time off. Keeps everyone under 48 hours with 11 hours' rest, and shares hours out fairly.",
    icon: (
      <svg viewBox="0 0 48 48" className="h-12 w-12" aria-hidden>
        <rect x="4" y="8" width="40" height="32" rx="6" fill="#EFEEFF" stroke="#6C63FF" strokeWidth="2" />
        <rect x="10" y="15" width="10" height="5" rx="2.5" fill="#6C63FF" />
        <rect x="23" y="15" width="15" height="5" rx="2.5" fill="#6C63FF" opacity=".5" />
        <rect x="10" y="24" width="15" height="5" rx="2.5" fill="#6C63FF" opacity=".5" />
        <rect x="28" y="24" width="10" height="5" rx="2.5" fill="#6C63FF" />
        <path d="M37 33l2-4 2 4-4 0z" fill="#F59E0B" />
      </svg>
    ),
  },
  {
    title: "You publish in one click",
    body: "Tweak anything you like, then publish. Everyone gets one text with their shifts — and a reminder the night before.",
    icon: (
      <svg viewBox="0 0 48 48" className="h-12 w-12" aria-hidden>
        <circle cx="24" cy="24" r="19" fill="#E9F9EF" stroke="#22C55E" strokeWidth="2" />
        <path d="M15 24.5l6 6 12-13" fill="none" stroke="#22C55E" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
];

function Steps() {
  return (
    <section className="border-y border-line bg-white py-20">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        <h2 className="text-center text-3xl font-bold tracking-tight">Next week&apos;s rota, done before your coffee&apos;s cold</h2>
        <ol className="mt-14 grid gap-10 md:grid-cols-3">
          {STEPS.map((s, i) => (
            <li key={s.title} className="text-center md:text-left">
              <div className="flex justify-center md:justify-start">{s.icon}</div>
              <p className="mt-5 text-sm font-semibold text-accent">Step {i + 1}</p>
              <h3 className="mt-1 text-lg font-semibold">{s.title}</h3>
              <p className="mt-2 leading-relaxed text-ink-muted">{s.body}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

const FEATURES = [
  ["Sick cover on autopilot", "Someone can't make it? ShiftBrain texts the best people who could legally cover. First YES gets the shift — you just get told."],
  ["Knows when you'll be busy", "Upload past sales and see Friday night coming. It tells you where the rota is thin before it hurts."],
  ["Fair by design", "Hours are shared by how much each person wants to work, not by who shouts loudest. Part-timers stay part-time."],
  ["Legal by default", "UK Working Time Regulations are built in: 48-hour weekly limit and 11 hours between shifts — flagged if you override."],
  ["No app for your team", "Staff use a private link on any phone. Nothing to download, no passwords to forget."],
  ["See the cost before you publish", "Hours and wage cost per person and per week, as you build the rota."],
];

function Features() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6">
      <h2 className="max-w-2xl text-3xl font-bold tracking-tight">Built for the real week, not the perfect one</h2>
      <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map(([title, body]) => (
          <div key={title} className="card p-6">
            <h3 className="font-semibold">{title}</h3>
            <p className="mt-2 text-[15px] leading-relaxed text-ink-muted">{body}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

function Pricing() {
  return (
    <section id="pricing" className="scroll-mt-8 border-t border-line bg-white py-20">
      <div className="mx-auto max-w-5xl px-4 sm:px-6">
        <h2 className="text-center text-3xl font-bold tracking-tight">Simple pricing</h2>
        {BILLING_ENABLED ? (
          <p className="mt-3 text-center text-ink-muted">Every plan starts with 14 days of Pro, free. No card needed. Cancel anytime.</p>
        ) : (
          <p className="mx-auto mt-4 max-w-xl rounded-btn bg-accent-soft px-4 py-3 text-center text-[15px] text-accent">
            <span className="font-semibold">Free during early access.</span> Every feature is included while we&apos;re in early access. Paid plans below are
            coming soon — we&apos;ll give you plenty of notice and never charge without you choosing a plan.
          </p>
        )}
        <div className={`mt-12 grid gap-6 md:grid-cols-2 ${BILLING_ENABLED ? "" : "pointer-events-none select-none opacity-50 grayscale"}`} aria-disabled={!BILLING_ENABLED}>
          {PLANS.map((p) => (
            <div key={p.key} className={`card flex flex-col p-7 ${p.key === "pro" ? "ring-2 ring-accent" : ""}`}>
              <div className="flex items-center justify-between">
                <h3 className="text-xl font-semibold">{p.name}</h3>
                {BILLING_ENABLED ? (
                  p.key === "pro" && <span className="rounded-full bg-accent-soft px-2.5 py-1 text-xs font-medium text-accent">Most popular</span>
                ) : (
                  <span className="rounded-full bg-line px-2.5 py-1 text-xs font-medium text-ink-muted">Coming soon</span>
                )}
              </div>
              <p className="mt-1 text-ink-muted">{p.blurb}</p>
              <p className="mt-6">
                <span className="text-4xl font-bold">£{p.price}</span>
                <span className="text-ink-muted"> / month</span>
              </p>
              <ul className="mt-6 flex-1 space-y-2.5 text-[15px]">
                {p.features.map((f) => (
                  <li key={f} className="flex gap-2.5">
                    <span className="text-success" aria-hidden>
                      ✓
                    </span>
                    {f}
                  </li>
                ))}
              </ul>
              {BILLING_ENABLED ? (
                <ButtonLink href="/signup" variant={p.key === "pro" ? "primary" : "secondary"} className="mt-8 w-full">
                  Start free trial
                </ButtonLink>
              ) : (
                <span className="mt-8 inline-flex min-h-[44px] w-full items-center justify-center rounded-btn border border-line text-[15px] text-ink-muted">
                  Coming soon
                </span>
              )}
            </div>
          ))}
        </div>

        <div className={`mt-14 overflow-x-auto ${BILLING_ENABLED ? "" : "opacity-50"}`}>
          <table className="w-full min-w-[480px] text-left text-[15px]">
            <caption className="sr-only">Plan comparison</caption>
            <thead>
              <tr className="border-b border-line text-sm text-ink-muted">
                <th scope="col" className="py-3 font-medium">
                  Compare plans
                </th>
                <th scope="col" className="w-28 py-3 text-center font-medium">
                  Starter
                </th>
                <th scope="col" className="w-28 py-3 text-center font-medium">
                  Pro
                </th>
              </tr>
            </thead>
            <tbody>
              {COMPARISON.map((row) => (
                <tr key={row.label} className="border-b border-line last:border-0">
                  <th scope="row" className="py-3 font-normal">
                    {row.label}
                  </th>
                  {[row.starter, row.pro].map((v, i) => (
                    <td key={i} className="py-3 text-center">
                      {v === true ? <span className="text-success">✓<span className="sr-only">Included</span></span> : v === false ? <span className="text-ink-faint">—<span className="sr-only">Not included</span></span> : v}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

const FAQ = [
  ["Do my staff need to download an app?", "No. Each person gets a private link that opens in their phone's browser. No account, no password."],
  ...(BILLING_ENABLED
    ? [["What happens when the trial ends?", "You choose Starter or Pro. If you don't, your rotas and team stay safe — you just can't build new rotas until you pick a plan."]]
    : [["Is it really free?", "Yes — everything is free during early access. When paid plans arrive we'll tell you well in advance, and we'll never charge you unless you choose a plan."]]),
  ["Does it follow UK employment rules?", "It enforces the Working Time Regulations limits it can check — 48 hours a week and 11 hours' rest between shifts — and flags any rota you change by hand that breaks them."],
  ["Do I need sales data?", "No. Everything works without it. If you upload past sales, ShiftBrain also predicts your busy times."],
  ...(BILLING_ENABLED ? [["Can I cancel anytime?", "Yes. Monthly billing, no contract. Cancel from your billing page in two clicks."]] : []),
];

function Faq() {
  return (
    <section className="mx-auto max-w-3xl px-4 py-20 sm:px-6">
      <h2 className="text-center text-3xl font-bold tracking-tight">Questions</h2>
      <div className="mt-10 space-y-3">
        {FAQ.map(([q, a]) => (
          <details key={q} className="card group p-5">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium">
              {q}
              <span className="text-ink-faint transition-transform group-open:rotate-45" aria-hidden>
                +
              </span>
            </summary>
            <p className="mt-3 leading-relaxed text-ink-muted">{a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}

function FinalCta() {
  return (
    <section className="px-4 pb-20 sm:px-6">
      <div className="mx-auto max-w-4xl rounded-card bg-ink px-6 py-14 text-center text-white sm:px-12">
        <h2 className="text-3xl font-bold tracking-tight">Get your Sunday evenings back</h2>
        <p className="mx-auto mt-3 max-w-xl text-white/70">Set up your team and shifts in under 10 minutes. Your first rota is one click after that.</p>
        <ButtonLink href="/signup" className="mt-8 min-h-[52px] px-6 text-base">
          {CTA}
        </ButtonLink>
      </div>
    </section>
  );
}

function SiteFooter() {
  return (
    <footer className="border-t border-line bg-white">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-8 text-sm text-ink-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <p>© {new Date().getFullYear()} ShiftBrain</p>
        <nav className="flex flex-wrap gap-x-5 gap-y-2">
          <a href="#pricing" className="hover:text-ink">
            Pricing
          </a>
          <Link href="/privacy" className="hover:text-ink">
            Privacy
          </Link>
          <Link href="/cookies" className="hover:text-ink">
            Cookies
          </Link>
          <Link href="/terms" className="hover:text-ink">
            Terms
          </Link>
          <Link href="/login" className="hover:text-ink">
            Log in
          </Link>
          <Link href="/signup" className="hover:text-ink">
            Start free
          </Link>
        </nav>
      </div>
    </footer>
  );
}
