"use client";

import type { SessionPayload } from "@/lib/auth";
import { STRINGS } from "@/lib/i18n";
import type { ParsedSearchQuery } from "@/lib/searchParser";
import type { Lang, OfficerRole } from "@/lib/types";

interface SidebarProps {
  lang: Lang;
  onLangChange: (lang: Lang) => void;
  role: OfficerRole;
  onRoleChange: (role: OfficerRole) => void;
  roleScope: string;
  onRoleScopeChange: (scope: string) => void;
  districts: string[];
  departments: string[];
  searchText: string;
  onSearchTextChange: (q: string) => void;
  parsedSearch: ParsedSearchQuery;
  lockedSession?: SessionPayload | null;
}

export function Sidebar({
  lang,
  onLangChange,
  role,
  onRoleChange,
  roleScope,
  onRoleScopeChange,
  districts,
  departments,
  searchText,
  onSearchTextChange,
  parsedSearch,
  lockedSession,
}: SidebarProps) {
  const s = STRINGS[lang];
  const isScopeLocked = Boolean(
    lockedSession && !lockedSession.isGuest && lockedSession.role !== "State Admin",
  );

  return (
    <aside className="sidebar" aria-label="Dashboard filters and officer controls">
      <div>
        <h2 className="brand-title">🏛️ Nagrilens MP</h2>
        <p className="muted-text" style={{ margin: "0.2rem 0 0" }}>
          {s.appSubtitle}
        </p>
      </div>

      <div>
        <span className="field-label" id="lang-toggle-label">
          {s.langLabel}
        </span>
        <div className="btn-row" role="group" aria-labelledby="lang-toggle-label">
          <button
            type="button"
            className={`btn ${lang === "en" ? "btn-primary" : ""}`}
            aria-pressed={lang === "en"}
            onClick={() => onLangChange("en")}
          >
            English
          </button>
          <button
            type="button"
            className={`btn ${lang === "hi" ? "btn-primary" : ""}`}
            aria-pressed={lang === "hi"}
            onClick={() => onLangChange("hi")}
          >
            हिन्दी
          </button>
        </div>
      </div>

      <div>
        <label htmlFor="role-select" className="field-label">
          {s.roleLabel} {isScopeLocked ? "(Locked by Session)" : ""}
        </label>
        <select
          id="role-select"
          className="input-control"
          value={role}
          disabled={isScopeLocked}
          onChange={(e) => onRoleChange(e.target.value as OfficerRole)}
        >
          <option value="State Admin">State Admin (All MP)</option>
          <option value="District Officer">District Officer</option>
          <option value="Department Officer">Department Officer</option>
        </select>
      </div>

      {role !== "State Admin" && (
        <div>
          <label htmlFor="role-scope-select" className="field-label">
            {role === "District Officer" ? "Assigned District" : "Assigned Department"}
          </label>
          <select
            id="role-scope-select"
            className="input-control"
            value={roleScope}
            disabled={isScopeLocked}
            onChange={(e) => onRoleScopeChange(e.target.value)}
          >
            {(role === "District Officer" ? districts : departments).map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
      )}

      <div>
        <label htmlFor="nl-search-input" className="field-label">
          {s.searchLabel}
        </label>
        <input
          id="nl-search-input"
          type="search"
          className="input-control"
          value={searchText}
          placeholder={s.searchPlaceholder}
          onChange={(e) => onSearchTextChange(e.target.value)}
        />
        {parsedSearch.tags.length > 0 && (
          <div className="btn-row" style={{ marginTop: "0.45rem" }} aria-live="polite">
            {parsedSearch.tags.map((tg) => (
              <span key={tg} className="pill pill-shadow">
                {tg}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="card" style={{ marginTop: "auto", fontSize: "0.78rem" }}>
        <div>
          <strong>Mode:</strong> Shadow Mode Only
        </div>
        <div>
          <strong>Privacy:</strong> Aggregated block/ward only
        </div>
        <div>
          <strong>Hosting:</strong> Static Snapshot + localStorage
        </div>
      </div>
    </aside>
  );
}
