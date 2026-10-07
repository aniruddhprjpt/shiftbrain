"use client";

import { useFormState } from "react-dom";
import { checkoutAction, portalAction, type BillingActionState } from "@/app/(dashboard)/settings/billing/actions";
import { SubmitButton } from "@/components/ui/SubmitButton";

export function CheckoutButton({ plan, label, primary }: { plan: "starter" | "pro"; label: string; primary?: boolean }) {
  const [state, action] = useFormState<BillingActionState, FormData>(checkoutAction.bind(null, plan), {});
  return (
    <form action={action} className="space-y-2">
      <SubmitButton pendingText="Opening checkout…" className="w-full" variant={primary ? "primary" : "secondary"}>
        {label}
      </SubmitButton>
      {state.error && <p className="text-sm text-danger">{state.error}</p>}
    </form>
  );
}

export function PortalButton() {
  const [state, action] = useFormState<BillingActionState, FormData>(portalAction, {});
  return (
    <form action={action} className="space-y-2">
      <SubmitButton pendingText="Opening…">Manage subscription</SubmitButton>
      {state.error && <p className="text-sm text-danger">{state.error}</p>}
    </form>
  );
}
