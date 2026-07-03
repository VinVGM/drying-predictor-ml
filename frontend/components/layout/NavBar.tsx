"use client";
import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Home, Clock, BarChart2, Table2, Activity, Sun, Moon } from "lucide-react";
import { useTheme } from "next-themes";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { id: "hero",        icon: Home,      label: "Status"      },
  { id: "prediction",  icon: Clock,     label: "Prediction"  },
  { id: "charts",      icon: BarChart2, label: "Charts"      },
  { id: "session",     icon: Table2,    label: "Session"     },
  { id: "diagnostics", icon: Activity,  label: "Diagnostics" },
];

export function NavBar() {
  const [active, setActive] = useState("hero");
  const [mounted, setMounted] = useState(false);
  const { theme, setTheme, resolvedTheme } = useTheme();

  useEffect(() => {
    setMounted(true);
    const observers: IntersectionObserver[] = [];
    const visible = new Map<string, number>();

    NAV_ITEMS.forEach(({ id }) => {
      const el = document.getElementById(id);
      if (!el) return;
      const obs = new IntersectionObserver(
        ([entry]) => {
          if (entry.isIntersecting) {
            visible.set(id, entry.intersectionRatio);
          } else {
            visible.delete(id);
          }
          if (visible.size > 0) {
            const best = [...visible.entries()].sort((a, b) => b[1] - a[1])[0][0];
            setActive(best);
          }
        },
        { threshold: [0.3] }
      );
      obs.observe(el);
      observers.push(obs);
    });

    return () => observers.forEach((o) => o.disconnect());
  }, []);

  const scrollTo = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
  };

  const toggleTheme = () => setTheme(resolvedTheme === "dark" ? "light" : "dark");

  return (
    <motion.nav
      initial={{ y: 80, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: "spring", stiffness: 300, damping: 30, delay: 0.5 }}
      className="fixed bottom-6 left-1/2 z-50 -translate-x-1/2"
    >
      <div className="flex items-center gap-1 rounded-full border border-white/10 px-2 py-2 shadow-2xl backdrop-blur-xl bg-[rgba(15,22,41,0.85)]">
        {NAV_ITEMS.map(({ id, icon: Icon, label }) => {
          const isActive = active === id;
          return (
            <button
              key={id}
              onClick={() => scrollTo(id)}
              className="relative flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition-colors"
            >
              {isActive && (
                <motion.div
                  layoutId="nav-highlight"
                  className="absolute inset-0 rounded-full bg-white/10"
                  transition={{ type: "spring", stiffness: 400, damping: 30 }}
                />
              )}
              <Icon
                className={cn(
                  "relative z-10 w-4 h-4 flex-shrink-0 transition-colors",
                  isActive ? "text-white" : "text-slate-500"
                )}
              />
              <span
                className={cn(
                  "relative z-10 hidden sm:inline font-medium transition-colors",
                  isActive ? "text-white" : "text-slate-500"
                )}
              >
                {label}
              </span>
            </button>
          );
        })}

        <div className="w-px h-5 bg-white/10 mx-1" />

        {mounted && (
          <motion.button
            onClick={toggleTheme}
            whileTap={{ scale: 0.9 }}
            className="flex items-center justify-center w-8 h-8 rounded-full text-slate-400 hover:text-white hover:bg-white/10 transition-colors"
            aria-label="Toggle theme"
          >
            <AnimatePresence mode="wait">
              {resolvedTheme === "dark" ? (
                <motion.span key="sun" initial={{ rotate: -90, opacity: 0 }} animate={{ rotate: 0, opacity: 1 }} exit={{ rotate: 90, opacity: 0 }} transition={{ duration: 0.2 }}>
                  <Sun className="w-4 h-4" />
                </motion.span>
              ) : (
                <motion.span key="moon" initial={{ rotate: 90, opacity: 0 }} animate={{ rotate: 0, opacity: 1 }} exit={{ rotate: -90, opacity: 0 }} transition={{ duration: 0.2 }}>
                  <Moon className="w-4 h-4" />
                </motion.span>
              )}
            </AnimatePresence>
          </motion.button>
        )}
      </div>
    </motion.nav>
  );
}
