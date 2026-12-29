import {
  Activity, Bug, ChartColumn, FileCode2, FlaskConical, Gauge, Link2, ShieldCheck, UserCheck, Workflow as WorkflowIcon,
} from "lucide-react";
import { NavLink, Navigate, Route, Routes } from "react-router";
import { Approvals } from "./pages/Approvals";
import { Benchmarks } from "./pages/Benchmarks";
import { Counterexamples } from "./pages/Counterexamples";
import { Explorer } from "./pages/Explorer";
import { ModelChecking } from "./pages/ModelChecking";
import { Monitor } from "./pages/Monitor";
import { Overview } from "./pages/Overview";
import { Playground } from "./pages/Playground";
import { Specifications } from "./pages/Specifications";
import { Traceability } from "./pages/Traceability";

const SECTIONS = [
  {
    title: "Runtime",
    links: [
      ["/", "Overview", Gauge],
      ["/explorer", "Workflow explorer", WorkflowIcon],
      ["/playground", "Playground", FlaskConical],
      ["/approvals", "Approvals", UserCheck],
      ["/monitor", "Runtime monitor", Activity],
    ],
  },
  {
    title: "Evidence",
    links: [
      ["/specifications", "Specifications", FileCode2],
      ["/model-checking", "Model checking", ShieldCheck],
      ["/counterexamples", "Counterexamples", Bug],
      ["/traceability", "Traceability", Link2],
      ["/benchmarks", "Benchmarks", ChartColumn],
    ],
  },
] as const;

export function Logo() {
  return (
    <svg viewBox="6 6 52 52" className="size-8" aria-hidden>
      <path d="M17 13v38" stroke="#8b5cf6" strokeWidth="7" strokeLinecap="round" />
      <path d="M17 32h17" stroke="#22d3ee" strokeWidth="7" strokeLinecap="round" />
      <circle cx="44" cy="32" r="9.5" fill="none" stroke="#34d399" strokeWidth="6" />
    </svg>
  );
}

export function App() {
  return (
    <div className="lg:grid lg:min-h-screen lg:grid-cols-[232px_1fr]">
      <nav
        aria-label="Main"
        className="border-b border-line bg-panel px-3 py-3 lg:sticky lg:top-0 lg:h-screen lg:overflow-y-auto lg:border-r lg:border-b-0 lg:py-5"
      >
        <div className="flex items-center gap-2 px-2">
          <Logo />
          <span className="text-lg font-semibold tracking-tight">PlanProof</span>
        </div>
        <div className="mt-3 flex gap-1 overflow-x-auto lg:mt-6 lg:block">
          {SECTIONS.map((section) => (
            <div key={section.title} className="flex gap-1 lg:mb-6 lg:block">
              <p className="hidden px-2 pb-1 text-sm text-dim lg:block">{section.title}</p>
              {section.links.map(([to, label, Icon]) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/"}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 rounded-md px-2 py-1.5 whitespace-nowrap ${isActive ? "bg-raised font-medium text-ink" : "text-dim hover:text-ink"}`
                  }
                >
                  <Icon size={17} aria-hidden />
                  {label}
                </NavLink>
              ))}
            </div>
          ))}
        </div>
        <p className="mt-2 hidden px-2 text-sm text-dim lg:block">
          All workflows and people are synthetic. Nothing here moves money or touches equipment.
        </p>
      </nav>
      <div className="min-w-0">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/explorer" element={<Explorer />} />
          <Route path="/playground" element={<Playground />} />
          <Route path="/approvals" element={<Approvals />} />
          <Route path="/monitor" element={<Monitor />} />
          <Route path="/specifications" element={<Specifications />} />
          <Route path="/model-checking" element={<ModelChecking />} />
          <Route path="/counterexamples" element={<Counterexamples />} />
          <Route path="/traceability" element={<Traceability />} />
          <Route path="/benchmarks" element={<Benchmarks />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </div>
    </div>
  );
}
