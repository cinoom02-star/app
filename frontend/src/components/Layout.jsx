import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useEffect, useState } from "react";
import {
  LayoutDashboard, Terminal, ListChecks, Bot, Package, Layers, Calculator, Pin, Plug, Database, ScrollText, Map, Sun, Moon, LogOut,
} from "lucide-react";

const NAV = [
  { to: "/", label: "Ana Panel", icon: LayoutDashboard, id: "dashboard" },
  { to: "/komut", label: "AI Komut Merkezi", icon: Terminal, id: "command" },
  { to: "/gorevler", label: "Görev Kuyruğu", icon: ListChecks, id: "jobs" },
  { to: "/ajanlar", label: "Ajanlar", icon: Bot, id: "agents" },
  { to: "/printify", label: "Printify & Katalog", icon: Package, id: "printify" },
  { to: "/sablonlar", label: "Ürün Şablonları", icon: Layers, id: "templates" },
  { to: "/kar", label: "Kâr Merkezi", icon: Calculator, id: "pricing" },
  { to: "/pazarlama", label: "Pinterest & Sosyal", icon: Pin, id: "marketing" },
  { to: "/veri", label: "Veri & Performans", icon: Database, id: "data" },
  { to: "/baglantilar", label: "Bağlantılar & Bütçe", icon: Plug, id: "connections" },
  { to: "/loglar", label: "Sistem Logları", icon: ScrollText, id: "logs" },
  { to: "/yol-haritasi", label: "Yol Haritası", icon: Map, id: "roadmap" },
];

export default function Layout() {
  const [dark, setDark] = useState(localStorage.getItem("kzly_theme") !== "light");
  const nav = useNavigate();
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("kzly_theme", dark ? "dark" : "light");
  }, [dark]);
  const logout = () => {
    localStorage.removeItem("kzly_token");
    nav("/giris");
  };
  return (
    <div className="grain flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r bg-card/60 px-3 py-6 backdrop-blur-xl md:flex">
        <div className="mb-8 px-3">
          <div className="font-display text-2xl font-extrabold"><span className="text-primary">KZLY</span> POD AI</div>
          <div className="mt-1 text-[11px] uppercase tracking-[0.2em] text-muted-foreground">KzlyStore · Etsy × Printify</div>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto">
          {NAV.map(({ to, label, icon: I, id }) => (
            <NavLink key={to} to={to} end={to === "/"} data-testid={`nav-${id}`}
              className={({ isActive }) => `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${isActive ? "bg-primary/12 font-semibold text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground"}`}>
              <I size={16} strokeWidth={2} /> {label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-4 flex gap-2 px-2">
          <button data-testid="theme-toggle" onClick={() => setDark(!dark)} className="flex flex-1 items-center justify-center gap-2 rounded-md border py-2 text-xs hover:bg-muted">
            {dark ? <Sun size={14} /> : <Moon size={14} />} {dark ? "Açık" : "Koyu"}
          </button>
          <button data-testid="logout-btn" onClick={logout} className="flex items-center justify-center rounded-md border px-3 py-2 text-xs hover:bg-muted" title="Çıkış">
            <LogOut size={14} />
          </button>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex gap-1 overflow-x-auto border-b bg-card px-2 py-2 md:hidden">
          {NAV.map(({ to, label, id }) => (
            <NavLink key={to} to={to} end={to === "/"} data-testid={`mnav-${id}`} className={({ isActive }) => `whitespace-nowrap rounded px-2 py-1 text-xs ${isActive ? "bg-primary text-primary-foreground" : ""}`}>{label}</NavLink>
          ))}
        </div>
        <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-8 md:px-10 md:py-12">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
