"use client";

import { STRINGS } from "@/lib/i18n";
import type { Lang, OfficerRole } from "@/lib/types";

interface GuardrailBannerProps {
  lang: Lang;
  role: OfficerRole;
  roleScope: string;
}

export function GuardrailBanner({ lang, role, roleScope }: GuardrailBannerProps) {
  const s = STRINGS[lang];
  const scopeTag = roleScope ? `${role}: ${roleScope}` : role;

  return (
    <section className="guardrail-banner" aria-label="Shadow mode and data guardrails">
      <div className="btn-row">
        <span className="pill pill-shadow">🛡️ {s.shadowBanner}</span>
      </div>
      <div className="btn-row">
        <span className="pill pill-review">{scopeTag}</span>
        <span className="pill pill-demo">💾 {s.demoModeBadge}</span>
        <span className="pill pill-synth">🧪 {s.syntheticBadge}</span>
      </div>
    </section>
  );
}

export function PriorityBadge({ tier }: { tier: string }) {
  const norm = tier.toLowerCase();
  const cls = norm === "high" ? "badge-high" : norm === "medium" ? "badge-medium" : "badge-low";
  return <span className={`pill ${cls}`}>{tier}</span>;
}
