// Эмодзи ролей. Выбранное человеком не трогаем, остальным подбираем по названию на трёх языках,
// а если слово незнакомое, то по категории. У одного человека эмодзи не повторяются, пока хватает запаса.

import type { RoleCategory, RoleStatus } from "./types";

/** Эмодзи самих категорий. Ролям по умолчанию не достаются, чтобы «без роли» не путать с ролью. */
export const CATEGORY_EMOJI: Record<RoleCategory, string> = {
  work: "💼", growth: "🌱", life: "🏡", body: "💪", sleep: "🌙", leisure: "🎲", home: "🧺", other: "⭐",
};

/** Из чего выбирают на странице «Роли», по группам. */
export const ROLE_EMOJI: Record<RoleCategory, string[]> = {
  life: ["❤️", "💑", "💞", "👨‍👩‍👧‍👦", "👨‍👧‍👦", "👩‍👧‍👦", "🧸", "👶", "🎈", "👵", "👴", "🤝", "🤗", "🎉", "🎁", "🐶", "🐱", "🐹", "🏡"],
  home: ["🧹", "🧽", "🧺", "🍳", "🍲", "🛒", "🔧", "🔨", "🔑", "🪴", "🌻", "🚗", "📦"],
  work: ["💼", "👔", "🏢", "💻", "⌨️", "⚙️", "🤖", "✨", "📊", "📈", "💰", "🗂️", "📌", "📞", "🎤", "🚚"],
  growth: ["📚", "📖", "🎓", "🎒", "✏️", "✍️", "🧠", "💬", "🌍", "🚀", "🔭", "🧪", "💡", "🌱"],
  body: ["🏋️", "💪", "🤸", "🏃", "🚴", "🏊", "🚶", "🧘", "⚽", "🏀", "🎾", "🥊", "⛷️", "🥾", "🥗", "🩺"],
  leisure: ["🎮", "🕹️", "🎬", "🎥", "📷", "🎨", "🎧", "🎸", "🎹", "📺", "🍿", "🎲", "♟️", "🎣", "✈️", "🏕️", "🏖️", "🛋️", "☕"],
  sleep: ["😴", "🛌", "🌙", "💤"],
  other: ["⭐", "🎯", "🧩", "🧭", "🌈", "🔥", "⏳", "🙏", "🕊️", "🚌", "🍀", "🐝", "🦊", "🦉", "🐢"],
};

// Начала слов; «=» — слово целиком. Первое совпавшее правило решает, поэтому частное стоит выше общего.
const RULES: [words: string, emoji: string][] = [
  ["=сон =сна спать спан sleep sonn dorm", "😴 🛌 💤"],
  ["жен муж супруг любим wife husband spouse mogli marit partner", "❤️ 💞 💑"],
  ["внук внуч бабуш =баба grandm grandk nonna nipot", "👵"],
  ["дедуш =дед grandf grandp nonn", "👴"],
  ["=папа =отец отцов =dad father papà =papa =padre", "👨‍👧‍👦 🧸 🎈"],
  ["=мама материн =mom =mum mother mamma =madre", "👩‍👧‍👦 🧸 🎈"],
  ["дет ребен ребён малыш дочк дочер =дочь сын kid child daughter =son =sons figli bambin", "🧸 🎈 👶"],
  ["семь family famigl родител parent genitor", "👨‍👩‍👧‍👦 🤗"],
  ["друз =друг друга дружб friend amic", "🤝 🎉"],
  ["собак =пес =пёс =dog dogs =cane =cani", "🐶"],
  ["=кот коты кошк =cat =cats gatt", "🐱"],
  ["готовк готовить кухн повар cook kitchen cucin", "🍳 🍲"],
  ["покупк магазин shop grocer spesa", "🛒"],
  ["ремонт почин repair =diy riparaz", "🔧 🔨"],
  ["огород садовод =сад garden giardin", "🌻 🪴"],
  ["машин =авто водител =car driver driving =auto macchin", "🚗"],
  ["домашн уборк =быт =дом chore clean housew casaling faccend puliz =casa", "🧹 🧽 🔑"],
  ["=бег бега =run running =corsa correre jogg", "🏃"],
  ["плав бассейн swim nuot piscin", "🏊"],
  ["велос bike cycl bici", "🚴"],
  ["йог медит yoga meditat meditaz", "🧘"],
  ["футбол football soccer calcio", "⚽"],
  ["=бокс boxing борьб единобор карате дзюдо karate judo", "🥊"],
  ["прогул ходьб поход walk hik passeggi cammin", "🚶 🥾"],
  ["здоров врач лечен health doctor salute medic", "🩺 🥗"],
  ["спорт спорц трен фитнес =зал sport gym workout training fitness palestr allen", "🏋️ 🤸 🏃"],
  ["claude chatgpt gpt =ии =ai нейро", "🤖 ✨"],
  ["devops девопс админ сервер server sysadmin sistemist", "⚙️ 💻"],
  ["=код кодинг програм разраб =it =айти code coding coder develop programm svilupp", "💻 ⌨️"],
  ["видео video ютуб youtube монтаж", "🎬 🎥"],
  ["фото photo", "📷"],
  ["музык гитар песн music guitar chitarr", "🎧 🎸 🎹"],
  ["рисов рисун =рисую живопис дизайн draw paint design disegn pittur", "🎨"],
  ["чита чтен книг =read reading book lettur legger libr", "📖 📚"],
  ["писат блог writ blog scriv", "✍️"],
  ["язык англ итальян украин english italian language inglese lingu", "💬 🌍"],
  ["школ school scuol", "🎒 ✏️"],
  ["учеб учёб учен учён учит студен универ курс stud learn cours univers corso", "🎓 📚 ✏️"],
  ["финанс деньг инвест money financ invest =soldi", "💰 📈"],
  ["бизнес business startup стартап", "📈 📊"],
  ["игр гейм game gami gioc", "🎮 🕹️"],
  ["кино сериал телев movie series =tv film", "🍿 📺"],
  ["путеш travel trip viagg", "✈️ 🏕️"],
  ["рыбал fish pesca", "🎣"],
  ["церк молит вера church pray faith chies preghier", "🙏 🕊️"],
  ["дорог commut traspor", "🚌"],
  ["отдых релакс =rest relax ripos", "🛋️ ☕"],
  ["работ офис work office =job lavor uffici", "👔 🏢 📊"],
];

/** Запас по категории, когда название ничего не подсказало. */
const SPARE: Record<RoleCategory, string> = {
  work: "👔 📊 🗂️ 🏢 📌", growth: "📚 🧠 🚀 🔭 💡", life: "🤗 🎁 💞 🎉", body: "🤸 🏃 🚴 🥗",
  sleep: "😴 🛌 💤", leisure: "🎨 🎧 🎮 🛋️ 🍿", home: "🪴 🔑 🧽 📦", other: "🎯 🧩 🧭 🌈 🔥 🍀",
};

const split = (s: string) => s.split(" ");
const OWN_BY_CATEGORY = new Set(Object.values(CATEGORY_EMOJI));
const ANY = Object.values(ROLE_EMOJI).flat().filter((e) => !OWN_BY_CATEGORY.has(e));

function byName(name: string): string[] {
  // «VideoContent» — это два слова, но «DevOps» — одно, поэтому смотрим оба вида
  const words = `${name} ${name.replace(/(\p{Ll})(\p{Lu})/gu, "$1 $2")}`.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];
  const fits = (rule: string) =>
    split(rule).some((x) => words.some((w) => (x.startsWith("=") ? w === x.slice(1) : w.startsWith(x))));
  const found = RULES.find(([rule]) => fits(rule));
  return found ? split(found[1]) : [];
}

export interface EmojiRole {
  id: number;
  name: string;
  category: RoleCategory;
  emoji?: string | null;
  /** нет — роль из колеса, там только включённые */
  status?: RoleStatus;
}

/** Эмодзи каждой роли человека: id → эмодзи. */
export function roleEmojis(roles: EmojiRole[]): Map<number, string> {
  const out = new Map<number, string>();
  const used = new Set<string>();
  // Включённые первыми: колесо знает только их, и там эмодзи должны быть те же, что на «Ролях».
  const on = (r: EmojiRole) => (r.status ?? "on") === "on";
  for (const group of [roles.filter(on), roles.filter((r) => !on(r))]) {
    const rest: EmojiRole[] = [];
    for (const r of [...group].sort((a, b) => a.id - b.id)) {
      if (r.emoji) {
        out.set(r.id, r.emoji);
        used.add(r.emoji);
      } else rest.push(r);
    }
    // Сначала роли с понятным названием, чтобы запас категории не занял их эмодзи.
    const named = rest.filter((r) => byName(r.name).length);
    for (const r of [...named, ...rest.filter((x) => !named.includes(x))]) {
      const wish = [...byName(r.name), ...split(SPARE[r.category])];
      const e = [...wish, ...ANY].find((x) => !used.has(x)) ?? wish[0];
      out.set(r.id, e);
      used.add(e);
    }
  }
  return out;
}
