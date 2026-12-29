export const number = (n: number | null | undefined) =>
  n === null || n === undefined ? "–" : n.toLocaleString("en-US");

export const ms = (n: number | null | undefined) =>
  n === null || n === undefined
    ? "–"
    : n >= 1000
      ? `${(n / 1000).toFixed(1)} s`
      : `${n.toFixed(n < 0.1 ? 4 : n < 10 ? 1 : 0)} ms`;

export const percent = (n: number | null) => (n === null ? "–" : `${(n * 100).toFixed(1)}%`);

export const words = (name: string) => name.replaceAll("_", " ");

/** Turn nested TLA+ values into short text. */
export function show(value: unknown): string {
  if (value === null || typeof value !== "object") return String(value);
  if (Array.isArray(value)) return `{${value.map(show).join(", ")}}`;
  return Object.entries(value)
    .map(([k, v]) => `${k}: ${typeof v === "object" ? `(${show(v)})` : show(v)}`)
    .join(", ");
}

/** Flatten a state one level, so `status[r1]` becomes its own row. */
export function flatten(state: Record<string, unknown>): Record<string, string> {
  const rows: Record<string, string> = {};
  for (const [name, value] of Object.entries(state)) {
    if (value !== null && typeof value === "object" && !Array.isArray(value)) {
      for (const [key, inner] of Object.entries(value)) rows[`${name}[${key}]`] = show(inner);
    } else rows[name] = show(value);
  }
  return rows;
}
