"use server";

import { redirect } from "next/navigation";
import { ApiError, openBillingPortal, startCheckout } from "@/lib/api";

export interface BillingActionState {
  error?: string;
}

export async function checkoutAction(plan: "starter" | "pro", _: BillingActionState): Promise<BillingActionState> {
  let url: string;
  try {
    url = (await startCheckout(plan)).url;
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "Couldn't start checkout. Please try again." };
  }
  redirect(url); // Stripe Checkout (or straight back here in stub mode)
}

export async function portalAction(_: BillingActionState): Promise<BillingActionState> {
  let url: string;
  try {
    url = (await openBillingPortal()).url;
  } catch (e) {
    return { error: e instanceof ApiError ? e.message : "Couldn't open billing. Please try again." };
  }
  redirect(url);
}
