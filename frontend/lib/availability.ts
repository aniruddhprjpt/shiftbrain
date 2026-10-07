// Pure helpers shared by server and client components (no server-only imports here).
import type { DayAvailability, DayKey, WeekDays } from "./api";

export const DAY_KEYS: readonly DayKey[] = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

export const DAY_NAMES: Record<DayKey, string> = {
  mon: "Monday",
  tue: "Tuesday",
  wed: "Wednesday",
  thu: "Thursday",
  fri: "Friday",
  sat: "Saturday",
  sun: "Sunday",
};

/** The three taps a staff member can make per day. */
export type DayStatus = "yes" | "rather_not" | "no";

export function dayStatus(day: DayAvailability): DayStatus {
  if (!day.available) return "no";
  return day.preference === 1 ? "rather_not" : "yes";
}

export function withStatus(day: DayAvailability, status: DayStatus): DayAvailability {
  switch (status) {
    case "yes":
      return { ...day, available: true, preference: 3 };
    case "rather_not":
      return { ...day, available: true, preference: 1 };
    case "no":
      return { available: false, start: null, end: null, preference: 2 };
  }
}

export function defaultDays(): WeekDays {
  const day: DayAvailability = { available: true, start: null, end: null, preference: 2 };
  return Object.fromEntries(DAY_KEYS.map((k) => [k, { ...day }])) as WeekDays;
}

/** Strip resolved-week extras (date, time_off) so only the stored shape is sent back. */
export function toWeekDays(days: Record<DayKey, DayAvailability>): WeekDays {
  return Object.fromEntries(
    DAY_KEYS.map((k) => {
      const { available, start, end, preference } = days[k];
      return [k, { available, start, end, preference }];
    }),
  ) as WeekDays;
}
