import { useState } from "react";
import { useI18n } from "../i18n";
import { data } from "../store";
import { errorText } from "../useAsync";

/** «Очистить всё»: свои дни и ответы. Вернуть нельзя, поэтому вторая кнопка и точный список. */
export default function ClearCard({ onCleared }: { onCleared: () => void }) {
  const { t } = useI18n();
  const [asking, setAsking] = useState(false);
  const [achievements, setAchievements] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  function ask(open: boolean) {
    setAsking(open);
    setAchievements(false);
    setMsg("");
    setError("");
  }

  async function clear() {
    setBusy(true);
    setError("");
    try {
      const c = await data.clearStatistics(achievements);
      ask(false);
      const parts = [t.clear.days(String(c.days)), t.clear.answers(String(c.answers))];
      if (achievements) parts.push(t.clear.count(String(c.achievements)));
      setMsg(`${t.clear.done} ${parts.join(", ")}`);
      onCleared();
    } catch (e) {
      setError(errorText(t, e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card stack">
      <h3>{t.clear.title}</h3>
      {!asking && (
        <>
          <p className="muted small">{t.clear.about}</p>
          <button className="danger" onClick={() => ask(true)}>
            {t.clear.open}
          </button>
        </>
      )}
      {asking && (
        <>
          <p>{t.clear.warning}</p>
          <label className="row">
            <input type="checkbox" checked={achievements} onChange={(e) => setAchievements(e.target.checked)} />
            {t.clear.withAchievements}
          </label>
          <div className="row">
            <button className="danger" disabled={busy} onClick={() => void clear()}>
              {t.clear.confirm}
            </button>
            <button className="link" disabled={busy} onClick={() => ask(false)}>
              {t.cancel}
            </button>
          </div>
        </>
      )}
      {msg && <p className="small">{msg}</p>}
      {error && <div className="error">{error}</div>}
    </div>
  );
}
