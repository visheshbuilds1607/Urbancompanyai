"use client";
import { Activity, Bot, LayoutDashboard, Scale, SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Overview", Icon: LayoutDashboard },
  { href: "/demand", label: "Demand & Supply", Icon: Scale },
  { href: "/simulator", label: "Scenario Simulator", Icon: SlidersHorizontal },
  { href: "/copilot", label: "AI Copilot", Icon: Bot },
];

export default function Sidebar() {
  const path = usePathname();
  return (
    <aside className="border-b border-slate-200 bg-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-60 lg:shrink-0 lg:flex-col lg:border-r lg:border-b-0">
      <div className="flex items-center gap-2 px-4 py-4">
        <span className="grid size-8 place-items-center rounded-lg bg-slate-900 text-white"><Activity className="size-4" aria-hidden /></span>
        <div>
          <div className="font-semibold leading-tight">UrbanOps AI</div>
          <div className="text-xs text-slate-500">Gurugram operations</div>
        </div>
      </div>
      <nav className="flex gap-1 overflow-x-auto px-2 pb-2 lg:flex-col">
        {NAV.map(({ href, label, Icon }) => (
          <Link key={href} href={href} aria-current={path === href ? "page" : undefined}
            className={`flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium ${path === href ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
            <Icon className="size-4" aria-hidden /> {label}
          </Link>
        ))}
      </nav>
      <p className="mt-auto hidden px-4 py-4 text-xs leading-relaxed text-slate-500 lg:block">
        Independent portfolio project. All data and results are <strong>simulated</strong>. Not affiliated with Urban Company
        or any marketplace.
      </p>
    </aside>
  );
}
