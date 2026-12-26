import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

/** Кладёт в dist/sw.js список файлов сборки. Версия — хэш содержимого: поменялся файл, обновится и кэш. */
function serviceWorker(): Plugin {
  return {
    name: "whoami-service-worker",
    apply: "build",
    enforce: "post",
    generateBundle(_options, bundle) {
      const hash = createHash("sha256");
      const template = readFileSync("sw.js", "utf8");
      hash.update(template);
      const files = ["/"];
      for (const [name, file] of Object.entries(bundle).sort(([a], [b]) => a.localeCompare(b))) {
        hash.update(name).update(file.type === "chunk" ? file.code : file.source);
        if (name !== "index.html") files.push(`/${name}`);
      }
      for (const name of readdirSync("public").sort()) {
        hash.update(name).update(readFileSync(`public/${name}`));
        files.push(`/${name}`);
      }
      this.emitFile({
        type: "asset",
        fileName: "sw.js",
        source: template
          .replace("__VERSION__", hash.digest("hex").slice(0, 12))
          .replace("__FILES__", JSON.stringify(files)),
      });
    },
  };
}

// В dev-режиме /api проксируется на локальный API (как nginx в проде).
export default defineConfig({
  plugins: [react(), serviceWorker()],
  server: {
    proxy: {
      "/api": {
        target: process.env.API_URL ?? "http://localhost:8000",
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
    },
  },
});
