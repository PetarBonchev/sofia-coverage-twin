// Number, time and date formats (core/view/usability rule 15).
export type Lang = "en" | "bg";

const MINUS = "\u2212";

function fixed1(x: number, lang: Lang): string {
  const s = x.toFixed(1);
  return lang === "bg" ? s.replace(".", ",") : s;
}

/** 0–1 share → `71.4%` / `71,4 %`. */
export function percent(share: number, lang: Lang): string {
  const v = fixed1(share * 100, lang);
  return lang === "bg" ? `${v} %` : `${v}%`;
}

/** `12,500` / `12 500`. */
export function largeNumber(n: number, lang: Lang): string {
  const sign = n < 0 ? MINUS : "";
  const digits = Math.round(Math.abs(n)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, lang === "bg" ? " " : ",");
  return sign + digits;
}

/** Difference of two shares in percentage points: `+2.1 pp` / `+2,1 п.п.`. */
export function diffPP(diffShare: number, lang: Lang): string {
  const pp = Math.round(diffShare * 1000) / 10;
  const sign = pp > 0 ? "+" : pp < 0 ? MINUS : "";
  return `${sign}${fixed1(Math.abs(pp), lang)} ${lang === "bg" ? "п.п." : "pp"}`;
}

function mss(totalS: number): string {
  const s = Math.round(totalS);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** Seconds → `7:40 min` / `7:40 мин`. */
export function timeTable(seconds: number, lang: Lang): string {
  return `${mss(seconds)} ${lang === "bg" ? "мин" : "min"}`;
}

/** Signed time difference for tables: `−0:18`. */
export function timeDiff(seconds: number): string {
  const sign = seconds > 0 ? "+" : seconds < 0 ? MINUS : "";
  return sign + mss(Math.abs(seconds));
}

/** Seconds → whole minutes on the map: `7 min` / `7 мин` (7:40 shows as 7). */
export function timeMap(seconds: number, lang: Lang): string {
  return `${Math.floor(seconds / 60)} ${lang === "bg" ? "мин" : "min"}`;
}

const EN_DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const EN_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const BG_DAYS = ["нд", "пн", "вт", "ср", "чт", "пт", "сб"];

/** A calendar date (y, m 1–12, d) → `Tue 15 Dec 2026` / `вт, 15.12.2026`. */
export function dateText(y: number, m: number, d: number, lang: Lang): string {
  const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
  if (lang === "bg") return `${BG_DAYS[wd]}, ${String(d).padStart(2, "0")}.${String(m).padStart(2, "0")}.${y}`;
  return `${EN_DAYS[wd]} ${d} ${EN_MONTHS[m - 1]} ${y}`;
}

/** 24-hour clock in both languages. */
export function clock(h: number, min: number): string {
  return `${String(h).padStart(2, "0")}:${String(min).padStart(2, "0")}`;
}
