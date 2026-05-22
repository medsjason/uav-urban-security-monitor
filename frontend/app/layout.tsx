import "./globals.css";
import Link from "next/link";
import type { ReactNode } from "react";

export const metadata = {
  title: "Urban Security Monitoring",
  description: "UAV monitoring dashboard for detection, tracking, alerts, and events."
};

const navItems = [
  { href: "/", label: "Dashboard Overview" },
  { href: "/upload", label: "Video Upload" },
  { href: "/live", label: "Live Monitoring" },
  { href: "/alerts", label: "Alerts" },
  { href: "/events", label: "Event History" }
];

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="layout">
          <aside className="sidebar">
            <div className="brand">Urban Security</div>
            <div className="subtitle">UAV detection, tracking, events, and alerts</div>
            <nav className="nav">
              {navItems.map((item) => (
                <Link key={item.href} href={item.href}>
                  {item.label}
                </Link>
              ))}
            </nav>
          </aside>
          <main className="main">{children}</main>
        </div>
      </body>
    </html>
  );
}
