"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  BookOpen,
  Calendar,
  CheckSquare,
  FileSearch,
  GraduationCap,
  Headphones,
  Home,
  Languages,
  LogOut,
  Menu,
  MessageCircle,
  PenTool,
  RotateCw,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { LoadingState } from "@/components/StateViews";

const NAV_GROUPS = [
  {
    label: "Curriculum",
    items: [
      { href: "/", label: "Dashboard", icon: Home },
      { href: "/library", label: "GENKI Library", icon: BookOpen },
      { href: "/sensei", label: "AI Sensei", icon: MessageCircle },
    ],
  },
  {
    label: "Study Studios",
    items: [
      { href: "/vocabulary", label: "Vocabulary", icon: Languages },
      { href: "/grammar", label: "Grammar", icon: GraduationCap },
      { href: "/kana-kanji", label: "Kana & Kanji (N5)", icon: PenTool },
      { href: "/kana-kanji/n4", label: "JLPT N4 Kanji Studio", icon: Sparkles },
      { href: "/practice", label: "Practice Centre", icon: CheckSquare },
      { href: "/speaking-listening", label: "Speaking & Listening", icon: Headphones },
    ],
  },
  {
    label: "Mastery & Tools",
    items: [
      { href: "/revision", label: "Smart Revision", icon: RotateCw },
      { href: "/analytics", label: "Progress & Analytics", icon: BarChart3 },
      { href: "/planner", label: "Study Planner", icon: Calendar },
      { href: "/admin/verification", label: "OCR Verification", icon: FileSearch },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#FAF7F2]">
        <LoadingState message="Preparing your Kotoba AI study space..." />
      </div>
    );
  }

  const handleLogout = async () => {
    await logout();
    router.replace("/login");
  };

  const renderNav = () => (
    <div className="flex flex-col h-full">
      <div className="px-5 py-6 border-b border-[#E5DDD0]">
        <Link href="/" className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-[#C83E2B] text-white flex items-center justify-center font-editorial text-lg font-semibold shadow-xs">
            言
          </div>
          <div>
            <p className="font-editorial text-lg font-semibold tracking-tight text-[#1C1B19] leading-none">
              Kotoba AI
            </p>
            <p className="text-[11px] text-[#5F5A52] mt-1 tracking-wide uppercase">
              GENKI I · 3rd Ed.
            </p>
          </div>
        </Link>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-6">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <p className="px-3 mb-2 text-[11px] font-medium uppercase tracking-wider text-[#8B857B]">
              {group.label}
            </p>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : item.href === "/kana-kanji"
                    ? pathname === "/kana-kanji"
                    : pathname.startsWith(item.href);
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
                      active
                        ? "bg-[#C83E2B]/10 text-[#A63121] font-medium"
                        : "text-[#46423C] hover:bg-[#F2ECE2] hover:text-[#1C1B19]"
                    }`}
                  >
                    <Icon className={`h-4 w-4 ${active ? "text-[#C83E2B]" : "text-[#7A746B]"}`} />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-4 border-t border-[#E5DDD0] bg-[#F5F0E8]/60">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-sm font-medium text-[#1C1B19] truncate">{user.full_name}</p>
            <p className="text-xs text-[#5F5A52] truncate">{user.current_level}</p>
          </div>
          <button
            onClick={handleLogout}
            className="p-2 rounded-lg text-[#5F5A52] hover:bg-[#E5DDD0]/60 hover:text-[#1C1B19]"
            title="Log out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#FAF7F2] flex flex-col lg:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block lg:w-64 lg:shrink-0 lg:sticky lg:top-0 lg:h-screen bg-[#FFFFFF] border-r border-[#E5DDD0]">
        {renderNav()}
      </aside>

      {/* Mobile & Tablet Header */}
      <header className="lg:hidden sticky top-0 z-30 bg-[#FFFFFF]/95 backdrop-blur border-b border-[#E5DDD0] px-4 py-3 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-md bg-[#C83E2B] text-white flex items-center justify-center font-editorial font-semibold">
            言
          </div>
          <span className="font-editorial text-base font-semibold text-[#1C1B19]">Kotoba AI</span>
        </Link>
        <button
          onClick={() => setMobileOpen(!mobileOpen)}
          className="p-2 rounded-lg border border-[#E5DDD0] text-[#1C1B19]"
          aria-label="Toggle Menu"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-40 flex">
          <div className="w-72 max-w-[85vw] bg-[#FFFFFF] h-full shadow-xl border-r border-[#E5DDD0]">
            {renderNav()}
          </div>
          <div className="flex-1 bg-black/30" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 min-w-0">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-10 py-6 lg:py-9">
          {children}
        </div>
      </main>
    </div>
  );
}
