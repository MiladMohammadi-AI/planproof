import type { ReactNode } from "react";

const TOKENS =
  /(?<comment>\\\*.*|\(\*[\s\S]*?\*\))|(?<string>"[^"\n]*")|(?<define>^[ ]*\w+(?:\([^)\n]*\))?(?=\s*==))|(?<keyword>\b(?:MODULE|EXTENDS|CONSTANTS?|VARIABLES?|ASSUME|IF|THEN|ELSE|LET|IN|CASE|OTHER|EXCEPT|UNCHANGED|CHOOSE|RECURSIVE|BOOLEAN|TRUE|FALSE|SPECIFICATION|INVARIANTS?|PROPERT(?:Y|IES)|CHECK_DEADLOCK|WF_vars)\b)|(?<operator>\\(?:A|E|in|cup|subseteq)\b|\/\\|\\\/|~>|=>|\|->|<-|\[\]|<<|>>|==|#|~)/gm;

const COLORS: Record<string, string> = {
  comment: "text-dim/80 italic",
  string: "text-ok",
  define: "text-ink font-medium",
  keyword: "text-violet",
  operator: "text-cyan",
};

/** Split TLA+ source into coloured spans. The text itself is never changed. */
export function highlight(source: string): ReactNode[] {
  const parts: ReactNode[] = [];
  let position = 0;
  for (const match of source.matchAll(TOKENS)) {
    if (match.index > position) parts.push(source.slice(position, match.index));
    const kind = Object.entries(match.groups ?? {}).find(([, v]) => v !== undefined)?.[0] ?? "";
    parts.push(
      <span key={match.index} className={COLORS[kind]}>
        {match[0]}
      </span>,
    );
    position = match.index + match[0].length;
  }
  parts.push(source.slice(position));
  return parts;
}
