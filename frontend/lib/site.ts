// Site-wide switches, read at build time so static pages (landing, legal) can use them.

/** Paid plans on/off. Off = "early access": pricing shown greyed out, everything free. Mirror of BILLING_ENABLED in Django. */
export const BILLING_ENABLED = process.env.NEXT_PUBLIC_BILLING_ENABLED === "1";

/** Who runs ShiftBrain, for the legal pages. Set these before taking real customers. */
export const LEGAL_ENTITY = process.env.NEXT_PUBLIC_LEGAL_ENTITY || "ShiftBrain";
export const CONTACT_EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "";

/** Server-only: is the Django API wired up yet? (On Vercel, before the backend exists, it isn't.) */
export const apiConfigured = () => Boolean(process.env.API_URL);
