import { describe, expect, it } from "vitest";
import { CATEGORY_EMOJI, ROLE_EMOJI, roleEmojis, type EmojiRole } from "./emoji";
import type { RoleCategory } from "./types";

const role = (id: number, name: string, category: RoleCategory = "other", more: Partial<EmojiRole> = {}): EmojiRole =>
  ({ id, name, category, ...more });
const list = (roles: EmojiRole[]) => { const m = roleEmojis(roles); return roles.map((r) => m.get(r.id)); };

describe("roleEmojis", () => {
  it("understands role names", () => {
    expect(list([
      role(1, "Сон", "sleep"), role(2, "Домашние Дела", "home"), role(3, "Claude", "work"), role(4, "VideoContent", "work"),
      role(5, "Время с Женой", "life"), role(6, "Спорт", "body"), role(7, "Время С Детьми", "life"),
    ])).toEqual(["😴", "🧹", "🤖", "🎬", "❤️", "🏋️", "🧸"]);
  });

  it("knows English and Italian, and does not mix up similar words", () => {
    expect(list([role(1, "Sleep"), role(2, "My son"), role(3, "Reading"), role(4, "DevOps")])).toEqual(["😴", "🧸", "📖", "⚙️"]);
    expect(list([role(1, "Sonno"), role(2, "Moglie"), role(3, "Lavoro")])).toEqual(["😴", "❤️", "👔"]);
    expect(list([role(1, "Автор", "growth")])).not.toContain("🚗");
  });

  it("never repeats, even when names and categories do", () => {
    const many = Array.from({ length: 40 }, (_, i) => role(i + 1, i % 2 ? `Спорт ${i}` : `Абв ${i}`, "body"));
    expect(new Set(list(many)).size).toBe(40);
  });

  it("keeps the chosen one and steps aside for it", () => {
    expect(list([role(1, "Спорт", "body"), role(2, "Абв", "other", { emoji: "🏋️" })])).toEqual(["🤸", "🏋️"]);
  });

  it("gives the wheel the same emoji as the roles page", () => {
    const all = [role(1, "Бег", "body", { status: "off" }), role(2, "Бег утром", "body", { status: "on" })];
    expect(roleEmojis(all).get(2)).toBe(roleEmojis([all[1]]).get(2));
  });

  it("leaves category emoji to categories and lists each emoji once", () => {
    const flat = Object.values(ROLE_EMOJI).flat();
    expect(new Set(flat).size).toBe(flat.length);
    const own = new Set(Object.values(CATEGORY_EMOJI));
    expect(list(flat.map((_, i) => role(i + 1, "Абв"))).slice(0, 60).some((e) => own.has(e!))).toBe(false);
  });
});
