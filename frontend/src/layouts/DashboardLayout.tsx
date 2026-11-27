import { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  CheckCircle2,
  FileSearch,
  FileText,
  LayoutDashboard,
  LogOut,
  MessageSquareText,
  ShieldCheck,
  Upload,
  Users,
} from "lucide-react";
import type { User } from "../types/api";

interface DashboardLayoutProps {
  user: User;
  onLogout: () => void;
  children: ReactNode;
}

const navItems = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/applicants", label: "Applicants", icon: Users },
  { to: "/upload", label: "Document Upload", icon: Upload },
  { to: "/intelligence", label: "Document Intelligence", icon: FileSearch },
  { to: "/verification", label: "Verification Results", icon: CheckCircle2 },
  { to: "/assistant", label: "AI Assistant (RAG)", icon: MessageSquareText },
  { to: "/reports", label: "Verification Reports", icon: FileText },
  { to: "/monitoring", label: "AI Monitoring", icon: Activity },
];

export function DashboardLayout({ user, onLogout, children }: DashboardLayoutProps) {
  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <aside className="w-64 bg-[#0f2744] text-slate-100 flex flex-col shrink-0">
        <div className="px-5 py-5 border-b border-white/10 flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-blue-600 flex items-center justify-center">
            <ShieldCheck className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight">LoanDoc AI</div>
            <div className="text-[11px] text-slate-300">Verification Suite</div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                    isActive
                      ? "bg-blue-600 text-white"
                      : "text-slate-300 hover:bg-white/10 hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-white/10">
          <div className="text-xs font-medium text-white truncate">{user.full_name}</div>
          <div className="text-[11px] text-slate-400 uppercase tracking-wide mb-3">
            {user.role.replace("_", " ")}
          </div>
          <button
            type="button"
            onClick={onLogout}
            className="w-full flex items-center justify-center gap-2 rounded-lg bg-white/10 hover:bg-white/20 px-3 py-2 text-xs font-medium text-white transition"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 bg-white border-b border-slate-200 px-6 flex items-center justify-between">
          <span className="text-sm font-medium text-slate-600">
            Preliminary Document Verification Assistance Platform
          </span>
          <span className="text-xs px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 font-medium border border-blue-100">
            Human-in-the-Loop Mode
          </span>
        </header>
        <main className="flex-1 p-6 overflow-auto">{children}</main>
      </div>
    </div>
  );
}
