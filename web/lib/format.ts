/** Amounts are whole pennies everywhere. Only the text on screen has a decimal point. */
export function money(minor: number, currency: string, signed = false) {
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency,
    signDisplay: signed ? "exceptZero" : "auto",
  }).format(`${minor < 0 ? "-" : ""}${pounds(Math.abs(minor))}` as `${number}`);
}

const pounds = (minor: number) =>
  `${Math.floor(minor / 100)}.${String(minor % 100).padStart(2, "0")}`;

/** "12.5" to 1250, digit by digit so no floating point number ever holds money. */
export function toMinor(text: string): number | null {
  const match = /^(\d{1,9})(?:\.(\d{1,2}))?$/.exec(text.replace(/[\s,£€$]/g, ""));
  if (!match) return null;
  const minor = Number(match[1] + (match[2] ?? "").padEnd(2, "0"));
  return minor > 0 ? minor : null;
}

export const sortCode = (digits: string) => digits.replace(/(\d{2})(?=\d)/g, "$1-");

const format = (options: Intl.DateTimeFormatOptions) => {
  const formatter = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/London", ...options });
  return (iso: string) => formatter.format(new Date(iso));
};

export const day = format({ weekday: "short", day: "numeric", month: "long", year: "numeric" });
export const shortDay = format({ day: "numeric", month: "short", year: "numeric" });
export const time = format({ hour: "2-digit", minute: "2-digit" });
export const dateTime = format({ dateStyle: "medium", timeStyle: "short" });

export const words = (code: string) => {
  const text = code.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
};
