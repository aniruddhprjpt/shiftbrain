// Marketing copy for the two plans. Prices and limits mirror backend/apps/billing/plans.py.
export const PLANS = [
  {
    key: "starter" as const,
    name: "Starter",
    price: 19,
    blurb: "For small teams getting off spreadsheets.",
    features: ["Up to 15 staff", "AI rota in one click", "Staff availability via a private link", "Fair hours & UK working-time rules", "Email notifications"],
  },
  {
    key: "pro" as const,
    name: "Pro",
    price: 49,
    blurb: "For busy sites where every shift counts.",
    features: [
      "Up to 50 staff",
      "Everything in Starter",
      "Texts & WhatsApp to your team",
      "Sick cover agent — finds replacements for you",
      "Busy-time predictions from your sales",
      "Print / PDF rotas",
    ],
  },
];

export const COMPARISON: { label: string; starter: boolean | string; pro: boolean | string }[] = [
  { label: "Staff", starter: "Up to 15", pro: "Up to 50" },
  { label: "One-click AI rota", starter: true, pro: true },
  { label: "Availability & time-off requests", starter: true, pro: true },
  { label: "UK Working Time rules (48h, 11h rest)", starter: true, pro: true },
  { label: "Email notifications", starter: true, pro: true },
  { label: "Text & WhatsApp notifications", starter: false, pro: true },
  { label: "Sick cover agent", starter: false, pro: true },
  { label: "Busy-time predictions", starter: false, pro: true },
  { label: "Print / PDF rotas", starter: false, pro: true },
];
