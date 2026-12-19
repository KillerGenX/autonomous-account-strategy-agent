import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AccountPilot — Account Intelligence & Pitch Studio",
  description:
    "AI account research, corporate KYC, interactive deal sizing, and client-ready executive pitch decks.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
