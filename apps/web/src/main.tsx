import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { I18nProvider } from "./i18n";
import "./styles.css";
import "./decor.css";
import { startTelegram } from "./telegram";
import { applyTheme, savedTheme } from "./themes";

// тема до первого рендера, чтобы не мигало
applyTheme(savedTheme());
startTelegram();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <I18nProvider>
      <App />
    </I18nProvider>
  </StrictMode>,
);
