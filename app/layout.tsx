import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Nagrilens MP — CM Helpline 181 Root-Cause Intelligence",
  description:
    "Shadow-mode decision support for CM Helpline 181 (Madhya Pradesh) to detect recurring service-delivery root causes and reduce repeat citizen complaints.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        {children}
      </body>
    </html>
  );
}
