import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AccountPilot — Autonomous Enterprise Account Strategy Agent",
  description:
    "Stateful LangGraph Multi-Agent Enterprise Account Intelligence, MEDDPICC Strategy, Red-Team Battlecard, Executive POV Pitching Deck & HITL Webhook Automation.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
