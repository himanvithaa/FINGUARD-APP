import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Award,
  Bell,
  BrainCircuit,
  Building2,
  CheckCheck,
  FileText,
  GitCompare,
  Home,
  Menu,
  Newspaper,
  Settings,
  Shield,
  X,
} from "lucide-react";
import { api } from "../services/api";
import type { AlertItem } from "../types/finguard";
import { SeverityBadge } from "../components/ui";

const NAV_ITEMS = [
  { to: "/", label: "Home", icon: Home, end: true },
  { to: "/explore", label: "Explore Banks", icon: Building2 },
  { to: "/health", label: "Bank Health", icon: Activity },
  { to: "/predictions", label: "AI Predictions", icon: BrainCircuit },
  { to: "/compare", label: "Compare Banks", icon: GitCompare },
  { to: "/rankings", label: "Bank Rankings", icon: Award },
  { to: "/news", label: "News & Sentiment", icon: Newspaper },
  { to: "/warnings", label: "Early Warnings", icon: AlertTriangle },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const navigate = useNavigate();

  const refreshNotifs = async () => {
    try {
      const res = await api.getAlerts();
      setUnreadCount(res.unread_count);
      setAlerts(res.alerts.slice(0, 8));
    } catch {
      // Keep topbar resilient if backend is starting
    }
  };

  useEffect(() => {
    refreshNotifs();
    const timer = setInterval(refreshNotifs, 45000);
    return () => clearInterval(timer);
  }, []);

  const handleMarkRead = async (alert: AlertItem) => {
    try {
      if (!alert.is_read) {
        await api.markAlertRead(alert.id);
        await refreshNotifs();
      }
      setNotifOpen(false);
      navigate(`/health/${encodeURIComponent(alert.bank_name)}`);
    } catch {
      setNotifOpen(false);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await api.markAllAlertsRead();
      await refreshNotifs();
    } catch {
      // ignore
    }
  };

  const SidebarContent = (
    <div className="flex flex-col h-full bg-slate-950 text-slate-100">
      <div className="px-5 py-5 border-b border-slate-800/80 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-teal-600/20 border border-teal-500/40 flex items-center justify-center">
            <Shield className="w-5 h-5 text-teal-400" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-white">FinGuard</div>
            <div className="text-[11px] text-slate-400">Bank Health Intelligence</div>
          </div>
        </div>
        <button
          className="lg:hidden p-1.5 text-slate-400 hover:text-white"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? "bg-teal-600 text-white shadow-sm"
                  : "text-slate-300 hover:bg-slate-900 hover:text-white"
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            <span className="truncate">{label}</span>
            {to === "/warnings" && unreadCount > 0 && (
              <span className="ml-auto px-2 py-0.5 text-[11px] font-bold rounded-full bg-rose-500 text-white">
                {unreadCount}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="px-4 py-3.5 border-t border-slate-800/80 text-[11px] text-slate-400 leading-relaxed">
        Scores are FinGuard project benchmarks derived from annual RBI disclosures — not official RBI ratings.
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">{SidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-72 h-full shadow-2xl">{SidebarContent}</div>
          <div className="flex-1 bg-slate-900/50" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 h-16 bg-white/90 backdrop-blur border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="hidden sm:block text-xs font-medium text-slate-500">
              Indian Banking Sector Intelligence · Annual RBI Ratios (FY 2004-05 to 2024-25)
            </div>
          </div>

          {/* Notification Center */}
          <div className="relative">
            <button
              onClick={() => {
                setNotifOpen((v) => !v);
                refreshNotifs();
              }}
              className="relative inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-sm font-medium text-slate-700 transition"
              aria-label="Open notification center"
            >
              <Bell className="w-4 h-4 text-slate-700" />
              <span className="hidden sm:inline">Alerts</span>
              {unreadCount > 0 && (
                <span className="px-1.5 py-0.5 text-[11px] font-bold rounded-full bg-rose-600 text-white leading-none">
                  {unreadCount}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white rounded-xl border border-slate-200 shadow-xl z-40 overflow-hidden">
                <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between bg-slate-50">
                  <div>
                    <div className="text-sm font-semibold text-slate-900">Early-Warning Center</div>
                    <div className="text-xs text-slate-500">{unreadCount} unread alert(s)</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={handleMarkAllRead}
                      className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:underline"
                    >
                      <CheckCheck className="w-3.5 h-3.5" />
                      Mark all read
                    </button>
                  </div>
                </div>
                <div className="max-h-96 overflow-y-auto divide-y divide-slate-100">
                  {alerts.length === 0 ? (
                    <div className="p-6 text-center text-xs text-slate-500">No alerts recorded.</div>
                  ) : (
                    alerts.map((a) => (
                      <button
                        key={a.id}
                        onClick={() => handleMarkRead(a)}
                        className={`w-full text-left px-4 py-3 hover:bg-slate-50 transition ${
                          !a.is_read ? "bg-sky-50/40" : ""
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <SeverityBadge severity={a.severity} />
                          <span className="text-[11px] text-slate-400">{a.financial_year}</span>
                        </div>
                        <div className="text-xs font-semibold text-slate-900 line-clamp-1">{a.bank_name}</div>
                        <div className="text-xs text-slate-600 line-clamp-2 mt-0.5">{a.explanation}</div>
                      </button>
                    ))
                  )}
                </div>
                <div className="px-4 py-2.5 border-t border-slate-100 bg-slate-50 text-center">
                  <button
                    onClick={() => {
                      setNotifOpen(false);
                      navigate("/warnings");
                    }}
                    className="text-xs font-semibold text-teal-700 hover:underline"
                  >
                    Open Full Early-Warning Console →
                  </button>
                </div>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

