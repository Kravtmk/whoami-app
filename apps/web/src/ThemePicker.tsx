import { useEffect, useRef, useState } from "react";
import { useI18n } from "./i18n";
import { applyTheme, savedTheme, THEMES } from "./themes";

export default function ThemePicker() {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState(savedTheme);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  function pick(id: string) {
    applyTheme(id, true);
    setCurrent(id);
    setOpen(false);
  }

  return (
    <div className="theme-picker" ref={ref}>
      <button className="icon-btn" onClick={() => setOpen(!open)} aria-label={t.theme} aria-expanded={open}>
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <path
            fill="currentColor"
            d="M12 3a9 9 0 0 0 0 18c.83 0 1.5-.67 1.5-1.5 0-.39-.15-.74-.39-1.01-.23-.26-.38-.61-.38-.99 0-.83.67-1.5 1.5-1.5H16a5 5 0 0 0 5-5c0-4.42-4.03-8-9-8Zm-5.5 9a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3Zm3-4a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3Zm5 0a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3Zm3 4a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3Z"
          />
        </svg>
      </button>
      {open && (
        <div className="theme-menu" role="menu">
          {THEMES.map((theme) => (
            <button
              key={theme.id}
              role="menuitemradio"
              aria-checked={theme.id === current}
              className={theme.id === current ? "theme-item active" : "theme-item"}
              onClick={() => pick(theme.id)}
            >
              <span className="swatch" aria-hidden="true">
                {theme.swatch.map((c, i) => (
                  <span key={i} style={{ background: c }} />
                ))}
              </span>
              {t.themes[theme.id]}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
