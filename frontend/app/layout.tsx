import type { Metadata } from "next";
import type { ReactNode } from "react";
import Sidebar from "@/components/Sidebar";
import "./globals.css";

export const metadata: Metadata = {
  title: "UrbanOps AI — Marketplace Operations Intelligence",
  description: "Portfolio demo: demand forecasting, supply gaps, scenario simulation and an operations copilot on synthetic data.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans">
        <div className="lg:flex">
          <Sidebar />
          <main className="min-w-0 flex-1 px-4 py-5 lg:px-8 lg:py-7">
            <div className="mx-auto max-w-7xl">
              {children}
              <footer className="mt-8 text-xs text-slate-500 lg:hidden">
                Independent portfolio project on simulated data. Not affiliated with Urban Company or any marketplace.
              </footer>
            </div>
          </main>
        </div>
      </body>
    </html>
  );
}
