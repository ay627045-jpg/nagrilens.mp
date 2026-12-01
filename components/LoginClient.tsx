"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { DemoAccountHint } from "@/lib/authAccounts";
import type { Lang } from "@/lib/types";

export function LoginClient({ demoAccounts }: { demoAccounts: DemoAccountHint[] }) {
  const router = useRouter();
  const [lang, setLang] = useState<Lang>("en");
  const [email, setEmail] = useState("officer@demo");
  const [password, setPassword] = useState("officer123");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = (await res.json()) as { ok?: boolean; redirectTo?: string; error?: string };
      if (!res.ok || !data.ok) {
        setError(data.error ?? "Login failed");
        setLoading(false);
        return;
      }
      router.push(data.redirectTo ?? "/officer");
      router.refresh();
    } catch {
      setError("Network error while signing in.");
      setLoading(false);
    }
  }

  async function handleGuestDemo() {
    setError(null);
    setLoading(true);
    try {
      const res = await fetch("/api/auth/guest", { method: "POST" });
      const data = (await res.json()) as { ok?: boolean; redirectTo?: string };
      if (!res.ok || !data.ok) {
        setError("Failed to start Guest Demo session.");
        setLoading(false);
        return;
      }
      router.push(data.redirectTo ?? "/officer");
      router.refresh();
    } catch {
      setError("Network error starting Guest Demo.");
      setLoading(false);
    }
  }

  return (
    <main id="main-content" className="main-area" style={{ maxWidth: "960px", margin: "0 auto" }}>
      <header
        style={{
          marginBottom: "1rem",
          display: "flex",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "0.75rem",
          alignItems: "center",
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "1.6rem" }}>
            {lang === "hi"
              ? "नागरीलेंस म.प्र. — भूमिका-आधारित लॉगिन"
              : "Nagrilens MP — Role-Based Sign In"}
          </h1>
          <p className="muted-text" style={{ margin: "0.25rem 0 0" }}>
            {lang === "hi"
              ? "अधिकारी डैशबोर्ड (/officer) और नागरिक क्षेत्र स्थिति (/user) के लिए डेमो लॉगिन।"
              : "Demo authentication with separate Officer Command (/officer) and Citizen Area Status (/user) views."}
          </p>
        </div>
        <div className="btn-row" role="group" aria-label="Language and public links">
          <button
            type="button"
            className={`btn ${lang === "en" ? "btn-primary" : ""}`}
            aria-pressed={lang === "en"}
            onClick={() => setLang("en")}
          >
            English
          </button>
          <button
            type="button"
            className={`btn ${lang === "hi" ? "btn-primary" : ""}`}
            aria-pressed={lang === "hi"}
            onClick={() => setLang("hi")}
          >
            हिन्दी
          </button>
          <Link href="/" className="btn" style={{ textDecoration: "none" }}>
            {lang === "hi" ? "मुख्य डैशबोर्ड" : "Public Overview"}
          </Link>
          <Link href="/scorecard" className="btn" style={{ textDecoration: "none" }}>
            {lang === "hi" ? "स्कोरकार्ड" : "Scorecard"}
          </Link>
        </div>
      </header>

      <div className="grid-2">
        <section className="card" aria-label="Sign in form">
          <h2 style={{ marginTop: 0 }}>
            {lang === "hi" ? "खाते से साइन इन करें" : "Sign In with Demo Account"}
          </h2>
          <form onSubmit={handleLogin}>
            <div style={{ marginBottom: "0.75rem" }}>
              <label htmlFor="login-email" className="field-label">
                {lang === "hi" ? "ईमेल" : "Email"}
              </label>
              <input
                id="login-email"
                type="email"
                required
                className="input-control"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="username"
              />
            </div>

            <div style={{ marginBottom: "0.85rem" }}>
              <label htmlFor="login-password" className="field-label">
                {lang === "hi" ? "पासवर्ड" : "Password"}
              </label>
              <input
                id="login-password"
                type="password"
                required
                className="input-control"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
              />
            </div>

            {error && (
              <div
                role="alert"
                className="card"
                style={{
                  background: "rgba(225, 29, 72, 0.16)",
                  borderColor: "#fb7185",
                  color: "#fecdd3",
                  padding: "0.6rem 0.75rem",
                }}
              >
                {error}
              </div>
            )}

            <div className="btn-row">
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading
                  ? lang === "hi"
                    ? "साइन इन हो रहा है..."
                    : "Signing in..."
                  : lang === "hi"
                    ? "साइन इन"
                    : "Sign In"}
              </button>
              <button
                type="button"
                className="btn"
                disabled={loading}
                onClick={handleGuestDemo}
              >
                {lang === "hi"
                  ? "अतिथि / जज डेमो के रूप में जारी रखें"
                  : "Continue as Guest / Judge Demo"}
              </button>
            </div>
          </form>

          <p className="muted-text" style={{ marginTop: "0.85rem", marginBottom: 0 }}>
            {lang === "hi"
              ? "/scorecard, /statistics और सार्वजनिक ओवरव्यू बिना लॉगिन के खुले हैं।"
              : "Public evaluator routes (/, /scorecard, /statistics, /api/health) remain open without login."}
          </p>
        </section>

        <section className="card" aria-label="Visible demo credentials for judges">
          <h2 style={{ marginTop: 0 }}>
            {lang === "hi" ? "जज और डेमो खाते (तुरंत भरें)" : "Demo Accounts (Click to Autofill)"}
          </h2>
          <p className="muted-text" style={{ marginTop: 0 }}>
            {lang === "hi"
              ? "पासवर्ड सर्वर पर नमकीन scrypt हैश के रूप में सत्यापित होते हैं और httpOnly कुकी सेट होती है।"
              : "Passwords are verified via salted scrypt hashes and issue a signed httpOnly session cookie."}
          </p>
          {demoAccounts.map((acc) => (
            <div
              key={acc.email}
              className="card"
              style={{
                background: "#0b0f19",
                marginBottom: "0.55rem",
                padding: "0.65rem 0.8rem",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: "0.5rem",
                flexWrap: "wrap",
              }}
            >
              <div>
                <strong>{acc.role}</strong> &middot; <code>{acc.email}</code> /{" "}
                <code>{acc.demoPassword}</code>
                <div className="muted-text">{acc.scopeLabel}</div>
              </div>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(acc.demoPassword);
                  setError(null);
                }}
              >
                {lang === "hi" ? "चुनें" : "Use Account"}
              </button>
            </div>
          ))}
        </section>
      </div>

      <footer
        role="contentinfo"
        className="card"
        style={{
          marginBottom: 0,
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          gap: "0.5rem",
          fontSize: "0.8rem",
        }}
      >
        <span>
          <strong>Demo data - synthetic</strong> | Zero real citizen PII; non-production demo auth
        </span>
        <span className="muted-text">
          <Link href="/">Overview</Link> &middot; <Link href="/statistics">Statistics</Link> &middot;{" "}
          <Link href="/scorecard">Scorecard</Link>
        </span>
      </footer>
    </main>
  );
}
