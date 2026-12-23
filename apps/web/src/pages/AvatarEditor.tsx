import { useEffect, useRef, useState, type PointerEvent } from "react";
import { api } from "../api";
import Avatar from "../Avatar";
import { useI18n } from "../i18n";
import { crop, MAX_ZOOM, readPhoto, saveJpeg } from "../photo";
import { holdSwipes } from "../telegram";
import type { User } from "../types";
import { errorText } from "../useAsync";

interface Props {
  person: User;
  /** нет — профиль чужой, менять нельзя */
  onSaved?: (user: User) => void;
}

/** Лицо и имя в профиле. В своём здесь же ставят, меняют и убирают фото. */
export default function AvatarEditor({ person, onSaved }: Props) {
  const { t } = useI18n();
  const [photo, setPhoto] = useState<HTMLCanvasElement | null>(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  async function pick(file: File | undefined) {
    if (!file) return;
    setMsg("");
    setBusy(true);
    const canvas = await readPhoto(file);
    setPhoto(canvas);
    if (!canvas) setMsg(t.achievements.badPhoto);
    setBusy(false);
  }

  async function run(change: () => Promise<User>) {
    setMsg("");
    setBusy(true);
    try {
      onSaved?.(await change());
      setPhoto(null);
    } catch (e) {
      setMsg(errorText(t, e));
    } finally {
      setBusy(false);
    }
  }

  const remove = async () => {
    await api.deleteAvatar();
    return { ...person, avatar_at: null };
  };

  return (
    <>
      <div className="row">
        <Avatar person={person} big />
        <div className="grow">
          <h2>{person.name}</h2>
          {onSaved && !photo && (
            <div className="row wrap-row">
              <label className="link file-link">
                {person.avatar_at ? t.avatar.change : t.avatar.add}
                <input
                  type="file"
                  accept="image/*"
                  disabled={busy}
                  onChange={(e) => {
                    void pick(e.target.files?.[0]);
                    e.target.value = ""; // чтобы можно было выбрать тот же снимок ещё раз
                  }}
                />
              </label>
              {person.avatar_at && (
                <button className="link small" disabled={busy} onClick={() => void run(remove)}>
                  {t.avatar.remove}
                </button>
              )}
            </div>
          )}
        </div>
      </div>
      {msg && <div className="error">{msg}</div>}
      {photo && (
        <Crop photo={photo} busy={busy} onSave={(jpeg) => void run(() => api.putAvatar(jpeg))} onCancel={() => setPhoto(null)} />
      )}
    </>
  );
}

interface CropProps {
  photo: HTMLCanvasElement;
  busy: boolean;
  onSave: (jpeg: Blob) => void;
  onCancel: () => void;
}

const SIZE = 512;

/** Кадр: снимок двигают пальцем, приближают двумя или ползунком. Что видно, то и сохранится. */
function Crop({ photo, busy, onSave, onCancel }: CropProps) {
  const { t } = useI18n();
  const canvas = useRef<HTMLCanvasElement>(null);
  const fingers = useRef(new Map<number, { x: number; y: number }>());
  // лицо на снимке в рост обычно выше середины
  const [view, setView] = useState({ zoom: 1, x: photo.width / 2, y: photo.height * 0.4 });
  const frame = crop(photo.width, photo.height, view.zoom, view.x, view.y);

  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    ctx?.drawImage(photo, frame.left, frame.top, frame.side, frame.side, 0, 0, SIZE, SIZE);
  }, [photo, frame.left, frame.top, frame.side]);

  // иначе движение пальца вниз свернёт приложение в Telegram
  useEffect(() => {
    holdSwipes(true);
    return () => holdSwipes(false);
  }, []);

  // от прошлого значения, а не от view: два пальца сдвигаются между перерисовками оба
  function zoomBy(change: (zoom: number) => number) {
    setView((v) => ({ ...v, zoom: Math.min(MAX_ZOOM, Math.max(1, change(v.zoom))) }));
  }

  function move(e: PointerEvent<HTMLCanvasElement>) {
    const old = fingers.current.get(e.pointerId);
    if (!old) return;
    const other = [...fingers.current].find(([id]) => id !== e.pointerId)?.[1];
    fingers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (other) {
      const before = Math.hypot(old.x - other.x, old.y - other.y);
      const now = Math.hypot(e.clientX - other.x, e.clientY - other.y);
      if (before > 0) zoomBy((zoom) => (zoom * now) / before);
      return;
    }
    const width = e.currentTarget.clientWidth;
    const [dx, dy] = [e.clientX - old.x, e.clientY - old.y];
    setView((v) => {
      const f = crop(photo.width, photo.height, v.zoom, v.x, v.y);
      const k = f.side / width; // пикселей снимка в одном пикселе экрана
      // считаем от показанного кадра: за край он не выходит
      return { zoom: v.zoom, x: f.left + f.side / 2 - dx * k, y: f.top + f.side / 2 - dy * k };
    });
  }

  const lift = (e: PointerEvent) => fingers.current.delete(e.pointerId);

  async function save() {
    const jpeg = canvas.current && (await saveJpeg(canvas.current));
    if (jpeg) onSave(jpeg);
  }

  return (
    <div className="card stack crop">
      <canvas
        ref={canvas}
        width={SIZE}
        height={SIZE}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          fingers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
        }}
        onPointerMove={move}
        onPointerUp={lift}
        onPointerCancel={lift}
      />
      <p className="muted small">{t.avatar.hint}</p>
      <label>
        {t.avatar.zoom}
        <input type="range" min={1} max={MAX_ZOOM} step={0.01} value={view.zoom} onChange={(e) => zoomBy(() => Number(e.target.value))} />
      </label>
      <p className="muted small">{t.avatar.who}</p>
      <div className="row">
        <button className="primary" disabled={busy} onClick={() => void save()}>
          {t.achievements.save}
        </button>
        <button className="link" disabled={busy} onClick={onCancel}>
          {t.cancel}
        </button>
      </div>
    </div>
  );
}
