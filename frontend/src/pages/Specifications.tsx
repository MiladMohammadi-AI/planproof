import { useMemo, useState } from "react";
import { Badge, Loading, Page, Panel, WorkflowPicker } from "../components/ui";
import { type Specification, type WorkflowKey, useApi } from "../lib/api";
import { highlight } from "../lib/tla";

export function Specifications() {
  const [key, setKey] = useState<WorkflowKey>("refund");
  const [file, setFile] = useState("");
  const { data, error } = useApi<Specification[]>("/specs");
  const spec = data?.find((s) => s.workflow === key);
  const files = spec
    ? { [spec.module]: spec.source, [`MC${spec.module}`]: spec.model, ...Object.fromEntries(spec.configs.map((c) => [`${c.name}.cfg`, c.source])) }
    : {};
  const name = file in files ? file : (spec?.module ?? "");
  const source = files[name] ?? "";
  const lines = useMemo(() => source.split("\n").length, [source]);
  const code = useMemo(() => highlight(source), [source]);
  return (
    <Page
      title="Formal specifications"
      intro="The TLA+ modules and configurations exactly as TLC reads them."
      tools={<WorkflowPicker value={key} onChange={(k) => { setKey(k); setFile(""); }} />}
    >
      {!spec ? <Loading error={error} /> : (
        <div className="grid items-start gap-6 xl:grid-cols-[1fr_360px]">
          <Panel
            title={name}
            aside={
              <select aria-label="File" className="field w-auto font-mono text-sm" value={name} onChange={(e) => setFile(e.target.value)}>
                {Object.keys(files).map((f) => <option key={f}>{f}</option>)}
              </select>
            }
          >
            <div className="flex max-h-[76vh] overflow-auto font-mono text-[13px] leading-5">
              <pre aria-hidden className="sticky left-0 bg-panel py-3 pr-3 pl-4 text-right text-dim/60 select-none">
                {Array.from({ length: lines }, (_, i) => i + 1).join("\n")}
              </pre>
              <pre className="py-3 pr-4" data-testid="source">{code}</pre>
            </div>
          </Panel>
          <Panel title="Properties">
            <ul className="divide-y divide-line/60">
              {spec.properties.map((p) => (
                <li key={p.name} className="px-4 py-2.5">
                  <p className="flex items-center justify-between gap-2">
                    <span className="font-mono text-sm">{p.name}</span><Badge tone="plain">{p.kind}</Badge>
                  </p>
                  <p className="mt-0.5 text-sm text-dim">{p.description}</p>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      )}
    </Page>
  );
}
