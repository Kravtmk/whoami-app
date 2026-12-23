import { describe, expect, it } from "vitest";
import { initDataFrom, telegramLang } from "./telegram";

const data = "auth_date=1&user=" + encodeURIComponent('{"id":7,"language_code":"it-IT"}') + "&hash=ab";

describe("telegram launch", () => {
  it("takes the signed string from the address untouched", () => {
    const hash = `#tgWebAppData=${encodeURIComponent(data)}&tgWebAppVersion=9.1`;
    expect(initDataFrom(hash)).toBe(data);
    expect(initDataFrom("")).toBe("");
    expect(initDataFrom("#anchor")).toBe("");
  });

  it("guesses the language, and survives junk", () => {
    expect(telegramLang(["en", "ru", "it"], data)).toBe("it");
    expect(telegramLang(["en", "ru"], data)).toBeUndefined();
    expect(telegramLang(["en"], "user=%7B")).toBeUndefined();
    expect(telegramLang(["en"], "")).toBeUndefined();
  });
});
