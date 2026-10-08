import Link from "next/link";
import { CheckoutButton, PortalButton } from "@/components/layout/BillingButtons";
import { getBilling, type Billing } from "@/lib/api";
import { PLANS } from "@/lib/plans";

export const metadata = { title: "Billing" };

const longDate = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "Europe/London" });

export default async function BillingPage({ searchParams }: { searchParams: { checkout?: string; stub?: string } }) {
  const b = await getBilling();
  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <Link href="/settings" className="text-sm text-ink-muted transition-colors hover:text-ink">
        ← Settings
      </Link>
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Plan & billing</h1>
        <p className="mt-1 text-[15px] text-ink-muted">
          {b.active_staff} of {b.staff_limit} staff places used.
        </p>
      </header>

      {searchParams.checkout === "success" && (
        <div role="status" className="card border-l-4 border-success px-5 py-4">
          <p className="font-medium">You&apos;re subscribed — thank you!</p>
          {searchParams.stub && <p className="mt-1 text-sm text-ink-muted">Development mode: no payment was taken (Stripe isn&apos;t configured).</p>}
        </div>
      )}
      {searchParams.checkout === "cancelled" && (
        <div role="status" className="card border-l-4 border-warning px-5 py-4 text-[15px]">
          Checkout cancelled — nothing was charged.
        </div>
      )}

      <CurrentPlan b={b} />

      {!b.billing_enabled && <ComingSoonPlans />}

      {b.billing_enabled && (b.is_trial || !b.active) && (
        <section aria-labelledby="choose-heading" className="space-y-4">
          <h2 id="choose-heading" className="text-lg font-semibold">
            {b.active ? "Choose your plan" : "Choose a plan to keep going"}
          </h2>
          {b.is_trial && (
            <p className="text-[15px] text-ink-muted">Subscribe now and your first payment still waits until your free trial ends.</p>
          )}
          <div className="grid gap-5 md:grid-cols-2">
            {PLANS.map((p) => {
              const tooMany = b.active_staff > (b.plans.find((x) => x.key === p.key)?.staff_limit ?? Infinity);
              return (
                <div key={p.key} className={`card flex flex-col p-6 ${p.key === "pro" ? "ring-2 ring-accent" : ""}`}>
                  <h3 className="text-lg font-semibold">{p.name}</h3>
                  <p className="mt-2">
                    <span className="text-3xl font-bold">£{p.price}</span>
                    <span className="text-ink-muted"> / month</span>
                  </p>
                  <ul className="mt-4 flex-1 space-y-2 text-sm">
                    {p.features.map((f) => (
                      <li key={f} className="flex gap-2">
                        <span className="text-success" aria-hidden>
                          ✓
                        </span>
                        {f}
                      </li>
                    ))}
                  </ul>
                  <div className="mt-6">
                    {tooMany ? (
                      <p className="text-sm text-[#B45309]">You have {b.active_staff} active staff — remove some first, or choose Pro.</p>
                    ) : (
                      <CheckoutButton plan={p.key} label={`Choose ${p.name}`} primary={p.key === "pro"} />
                    )}
                  </div>
                </div>
              );
            })}
          </div>
          <p className="text-xs text-ink-muted">Billed monthly through Stripe. Cancel anytime.</p>
        </section>
      )}
    </div>
  );
}

function ComingSoonPlans() {
  return (
    <section aria-labelledby="soon-heading" className="space-y-4">
      <h2 id="soon-heading" className="text-lg font-semibold">
        Paid plans <span className="ml-1 rounded-full bg-line px-2 py-0.5 align-middle text-xs font-medium text-ink-muted">Coming soon</span>
      </h2>
      <div className="pointer-events-none grid select-none gap-5 opacity-50 grayscale md:grid-cols-2" aria-disabled>
        {PLANS.map((p) => (
          <div key={p.key} className="card flex flex-col p-6">
            <h3 className="text-lg font-semibold">{p.name}</h3>
            <p className="mt-2">
              <span className="text-3xl font-bold">£{p.price}</span>
              <span className="text-ink-muted"> / month</span>
            </p>
            <ul className="mt-4 flex-1 space-y-2 text-sm">
              {p.features.map((f) => (
                <li key={f}>✓ {f}</li>
              ))}
            </ul>
            <span className="mt-6 inline-flex min-h-[44px] items-center justify-center rounded-btn border border-line text-ink-muted">Coming soon</span>
          </div>
        ))}
      </div>
      <p className="text-sm text-ink-muted">We&apos;ll email you well before paid plans start, and we&apos;ll never charge you unless you choose one.</p>
    </section>
  );
}

function CurrentPlan({ b }: { b: Billing }) {
  let title: string;
  let detail: string;
  if (b.early_access) {
    title = "Early access — everything included";
    detail = "ShiftBrain is free while we're in early access. Every feature, up to 50 staff.";
  } else if (b.is_trial) {
    title = "Free trial — everything in Pro";
    detail = `${b.days_left_in_trial} day${b.days_left_in_trial === 1 ? "" : "s"} left${b.trial_ends_at ? ` (ends ${longDate.format(new Date(b.trial_ends_at))})` : ""}.`;
  } else if (b.active) {
    title = `${b.plan_name} plan`;
    detail =
      b.subscription_status === "past_due"
        ? "Your last payment didn't go through. Please update your card to avoid interruption."
        : b.current_period_end
          ? `Renews ${longDate.format(new Date(b.current_period_end))}.`
          : "Active.";
  } else {
    title = "No active plan";
    detail = "Your team, rotas and history are safe. Choose a plan to build and publish rotas again.";
  }
  return (
    <section className={`card flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between ${b.active ? "" : "border-l-4 border-danger"}`}>
      <div>
        <h2 className="font-semibold">{title}</h2>
        <p className={`mt-1 text-[15px] ${b.subscription_status === "past_due" ? "text-danger" : "text-ink-muted"}`}>{detail}</p>
      </div>
      {b.has_subscription && b.stripe_configured && <PortalButton />}
    </section>
  );
}
