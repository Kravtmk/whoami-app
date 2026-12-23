import { describe, expect, it } from "vitest";
import { DICTS, LANGS } from "./i18n";

/** Все строки словаря; функции вызываем с заметными значениями. */
function strings(node: unknown, path = ""): [string, string][] {
  if (typeof node === "string") return [[path, node]];
  if (typeof node === "function") {
    const args = ["<1>", "<2>"].slice(0, node.length);
    const text = String(node(...args));
    for (const a of args) expect(text, path).toContain(a);
    return [[path, text]];
  }
  return Object.entries(node as object).flatMap(([k, v]) => strings(v, `${path}.${k}`));
}

describe("dictionaries", () => {
  // лишние и пропущенные ключи ловит tsc: у всех словарей тип Dict
  it.each(LANGS)("%s has no empty or foreign strings", (lang) => {
    for (const [path, text] of strings(DICTS[lang])) {
      expect(text, path).not.toBe("");
      if (lang !== "ru") expect(text, path).not.toMatch(/[а-яё]/i);
    }
  });
});
