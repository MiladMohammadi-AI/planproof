import { useState } from "react";
import { call } from "../lib/api";

/** The simulated clock, so that expiry can be tried out without waiting. */
export function TimeControls({ onChange }: { onChange: () => void }) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const run = async (path: string, body: unknown, done: string) => {
    setBusy(true);
    try {
      await call(path, body);
      setNote(done);
      onChange();
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span role="status" className="text-dim">{note}</span>
      <button type="button" className="button" disabled={busy} onClick={() => run("/time/advance", { seconds: 900 }, "Clock moved 15 minutes.")}>
        Advance 15 min
      </button>
      <button type="button" className="button" disabled={busy} onClick={() => run("/time/advance", { seconds: 3600 }, "Clock moved 1 hour.")}>
        Advance 1 h
      </button>
      <button type="button" className="button" disabled={busy} onClick={() => run("/demo/reset", {}, "Demo data recreated.")}>
        Reset demo data
      </button>
    </div>
  );
}
