export const gbp = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP" });

// Dates from the API are plain "YYYY-MM-DD" days — parse as UTC and format as UTC so the
// server's or phone's timezone can never shift them by a day.
const parseDay = (iso: string) => new Date(`${iso}T00:00:00Z`);
const fmt = (opts: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-GB", { ...opts, timeZone: "UTC" });
const dayShort = fmt({ weekday: "short", day: "numeric" });
const dayMonth = fmt({ day: "numeric", month: "short" });
const dayFull = fmt({ weekday: "short", day: "numeric", month: "short" });

/** "Mon 13" */
export const formatDayShort = (iso: string) => dayShort.format(parseDay(iso));
/** "13 Oct" */
export const formatDayMonth = (iso: string) => dayMonth.format(parseDay(iso));
/** "Mon 13 Oct" */
export const formatDayFull = (iso: string) => dayFull.format(parseDay(iso));

/** "13 Oct" or "13–15 Oct" or "30 Oct – 2 Nov" */
export function formatDateRange(start: string, end: string): string {
  if (start === end) return formatDayMonth(start);
  const [s, e] = [parseDay(start), parseDay(end)];
  if (s.getUTCMonth() === e.getUTCMonth()) return `${s.getUTCDate()}–${formatDayMonth(end)}`;
  return `${formatDayMonth(start)} – ${formatDayMonth(end)}`;
}

export function addDays(iso: string, days: number): string {
  const d = parseDay(iso);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** "This week" / "Next week" / "w/c 26 Oct", relative to the first selectable week. */
export function weekLabel(week: string, thisWeek: string): string {
  if (week === thisWeek) return "This week";
  if (week === addDays(thisWeek, 7)) return "Next week";
  return `w/c ${formatDayMonth(week)}`;
}

/** "09:00" → "9am", "17:30" → "5:30pm" */
export function formatTime(hhmm: string): string {
  const [h = 0, m = 0] = hhmm.split(":").map(Number);
  const suffix = h < 12 ? "am" : "pm";
  const h12 = h % 12 || 12;
  return m ? `${h12}:${String(m).padStart(2, "0")}${suffix}` : `${h12}${suffix}`;
}

/** 18 → "6pm", 24 → "midnight" */
export function formatHour(hour: number): string {
  if (hour === 0 || hour === 24) return "midnight";
  if (hour === 12) return "noon";
  return hour < 12 ? `${hour}am` : `${hour - 12}pm`;
}

/** +447700900123 → 07700 900123 (how UK owners write numbers). */
export function formatUkPhone(e164: string): string {
  return e164.startsWith("+44") ? `0${e164.slice(3, 7)} ${e164.slice(7)}` : e164;
}
