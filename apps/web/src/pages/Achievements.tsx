import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useI18n, type Dict } from "../i18n";
import { toJpeg } from "../photo";
import type { Achievement } from "../types";
import { ask } from "../telegram";
import { errorText, useAsync } from "../useAsync";

/** Кубок. Рисунок собственный. */
function Cup() {
  return (
    <svg className="cup" viewBox="0 0 48 48" aria-hidden="true">
      <path d="M13 11H6c0 8 3 13 10 14M35 11h7c0 8-3 13-10 14" fill="none" stroke="#c98a1b" strokeWidth="3" strokeLinecap="round" />
      <path d="M12 6h24v11c0 9-5 14-12 14s-12-5-12-14Z" fill="#f2b632" />
      <path d="M16 9h4v9c0 4 1 7 3 9-5-1-7-5-7-10Z" fill="#fff" opacity=".45" />
      <path d="M22 30h4v6h-4z" fill="#c98a1b" />
      <path d="M15 42c0-4 3-6 9-6s9 2 9 6Z" fill="#c98a1b" />
    </svg>
  );
}

function when(t: Dict, a: Achievement): string {
  if (a.year === null) return t.achievements.noYear;
  const now = new Date();
  const date =
    a.month === null
      ? String(a.year)
      : new Date(a.year, a.month - 1, 1).toLocaleDateString(t.locale, { month: "long", year: "numeric" });
  const ago = now.getFullYear() - a.year;
  if (ago === 0) return date;
  return `${date} · ${new Intl.RelativeTimeFormat(t.locale).format(-ago, "year")}`;
}

export default function Achievements() {
  const { t } = useI18n();
  const { data: list, error, reload } = useAsync(() => api.achievements(), []);
  // null — форма закрыта, "new" — новая запись
  const [editing, setEditing] = useState<Achievement | "new" | null>(null);
  const [msg, setMsg] = useState("");

  async function remove(a: Achievement) {
    if (!(await ask(t.achievements.confirmDelete(a.title)))) return;
    setMsg("");
    try {
      await api.deleteAchievement(a.id);
      await reload();
    } catch (e) {
      setMsg(errorText(t, e));
    }
  }

  async function saved(problem: string) {
    setEditing(null);
    setMsg(problem);
    await reload();
  }

  return (
    <section className="stack">
      <div className="row between">
        <h2>{t.tabs.achievements}</h2>
        {editing === null && (
          <button className="primary" onClick={() => setEditing("new")}>
            {t.add}
          </button>
        )}
      </div>
      <p className="muted small">{t.achievements.about}</p>
      {(error || msg) && <div className="error">{error || msg}</div>}
      {editing === "new" && <Form onDone={saved} onCancel={() => setEditing(null)} />}
      {list?.length === 0 && editing === null && <div className="card muted">{t.achievements.empty}</div>}
      {(list ?? []).map((a) =>
        editing !== "new" && editing?.id === a.id ? (
          <Form key={a.id} old={a} onDone={saved} onCancel={() => setEditing(null)} />
        ) : (
          <article key={a.id} className="card trophy">
            <Cup />
            <div className="grow">
              <strong>{a.title}</strong>
              <span className="hint">{when(t, a)}</span>
              {a.note && <p>{a.note}</p>}
              {a.photo_at && <Photo id={a.id} version={a.photo_at} alt={a.title} />}
              <div className="row">
                <button className="link small" onClick={() => setEditing(a)}>
                  {t.achievements.edit}
                </button>
                <button className="link small" onClick={() => void remove(a)}>
                  {t.achievements.delete}
                </button>
              </div>
            </div>
          </article>
        ),
      )}
    </section>
  );
}

function Photo({ id, version, alt }: { id: number; version: string; alt: string }) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    let made = "";
    let gone = false;
    api
      .photo(id)
      .then((blob) => {
        if (!gone) setUrl((made = URL.createObjectURL(blob)));
      })
      .catch(() => undefined); // запись видна и без фото
    return () => {
      gone = true;
      URL.revokeObjectURL(made);
    };
  }, [id, version]);
  return url ? <img className="photo" src={url} alt={alt} /> : null;
}

interface FormProps {
  old?: Achievement;
  /** problem — запись сохранилась, а фото нет */
  onDone: (problem: string) => Promise<void>;
  onCancel: () => void;
}

function Form({ old, onDone, onCancel }: FormProps) {
  const { t } = useI18n();
  const [title, setTitle] = useState(old?.title ?? "");
  const [year, setYear] = useState(old?.year ? String(old.year) : "");
  const [month, setMonth] = useState(old?.month ? String(old.month) : "");
  const [note, setNote] = useState(old?.note ?? "");
  const [photo, setPhoto] = useState<Blob | null>(null);
  const [dropPhoto, setDropPhoto] = useState(false);
  const [msg, setMsg] = useState("");
  const [saving, setSaving] = useState(false);

  async function pick(file: File | undefined) {
    setMsg("");
    const jpeg = file ? await toJpeg(file) : null;
    setPhoto(jpeg);
    if (file && !jpeg) setMsg(t.achievements.badPhoto);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setMsg("");
    setSaving(true);
    const body = {
      title: title.trim(),
      note: note.trim(),
      year: year ? Number(year) : null,
      month: year && month ? Number(month) : null,
    };
    try {
      const a = old ? await api.changeAchievement(old.id, body) : await api.addAchievement(body);
      let problem = "";
      try {
        if (photo) await api.putPhoto(a.id, photo);
        else if (dropPhoto) await api.deletePhoto(a.id);
      } catch (err) {
        problem = t.achievements.photoFailed(errorText(t, err));
      }
      await onDone(problem);
    } catch (err) {
      setMsg(errorText(t, err));
      setSaving(false);
    }
  }

  const months = Array.from({ length: 12 }, (_, i) =>
    new Date(2000, i, 1).toLocaleDateString(t.locale, { month: "long" }),
  );
  return (
    <form className="card stack" onSubmit={(e) => void submit(e)}>
      <label>
        {t.achievements.what}
        <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder={t.achievements.example} maxLength={200} autoFocus />
      </label>
      <div className="row dates">
        <label>
          {t.achievements.year}
          <input
            type="number" inputMode="numeric" min={1900} max={new Date().getFullYear()}
            value={year} onChange={(e) => setYear(e.target.value)} placeholder={t.achievements.forgot}
          />
        </label>
        <label>
          {t.achievements.month}
          <select value={year ? month : ""} onChange={(e) => setMonth(e.target.value)} disabled={!year}>
            <option value="">{t.achievements.forgot}</option>
            {months.map((m, i) => (
              <option key={m} value={i + 1}>
                {m}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label>
        {t.achievements.note}
        <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
      </label>
      <label>
        {old?.photo_at ? t.achievements.newPhoto : t.achievements.photo}
        <input type="file" accept="image/*" onChange={(e) => void pick(e.target.files?.[0])} />
      </label>
      {old?.photo_at && !photo && (
        <label className="row">
          <input type="checkbox" checked={dropPhoto} onChange={(e) => setDropPhoto(e.target.checked)} />
          {t.achievements.dropPhoto}
        </label>
      )}
      {msg && <div className="error">{msg}</div>}
      <div className="row">
        <button className="primary" disabled={saving || !title.trim()}>
          {t.achievements.save}
        </button>
        <button type="button" className="link" onClick={onCancel}>
          {t.cancel}
        </button>
      </div>
    </form>
  );
}
