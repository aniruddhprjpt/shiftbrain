export const gbp = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP" });

/** +447700900123 → 07700 900123 (how UK owners write numbers). */
export function formatUkPhone(e164: string): string {
  return e164.startsWith("+44") ? `0${e164.slice(3, 7)} ${e164.slice(7)}` : e164;
}
