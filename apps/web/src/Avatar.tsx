import { useEffect, useState } from "react";
import { api } from "./api";
import type { User } from "./types";

type Person = Pick<User, "id" | "name" | "avatar_at">;

// Картинки живут только в памяти страницы: на вкладках лица не мигают, а после выхода их нет
const loaded = new Map<string, Promise<string>>();

function load(p: Person): Promise<string> {
  const key = `${p.id} ${p.avatar_at}`;
  let url = loaded.get(key);
  if (!url) {
    url = api.avatar(p.id).then((blob) => URL.createObjectURL(blob));
    url.catch(() => loaded.delete(key)); // в следующий раз попробуем ещё
    loaded.set(key, url);
  }
  return url;
}

export function forgetAvatars(): void {
  for (const url of loaded.values()) url.then(URL.revokeObjectURL, () => undefined);
  loaded.clear();
}

/** Лицо в круге. Нет фото — первая буква имени. Имя всегда написано рядом, поэтому без подписи. */
export default function Avatar({ person, big = false }: { person: Person; big?: boolean }) {
  const { id, name, avatar_at } = person;
  const [url, setUrl] = useState("");
  useEffect(() => {
    let gone = false;
    setUrl("");
    if (avatar_at)
      load({ id, name, avatar_at }).then(
        (u) => !gone && setUrl(u),
        () => undefined, // останется буква
      );
    return () => {
      gone = true;
    };
  }, [id, name, avatar_at]);
  return (
    <span className={big ? "avatar big" : "avatar"} style={{ background: `var(--c${(id % 8) + 1})` }} aria-hidden="true">
      {url ? <img src={url} alt="" /> : [...name.trim()][0]?.toUpperCase()}
    </span>
  );
}
