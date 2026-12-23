import { useState, type FormEvent } from "react";
import { api, token } from "../api";
import { useI18n } from "../i18n";
import type { User } from "../types";
import { errorText } from "../useAsync";

interface FieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  /** новый пароль: браузер предложит сохранить его и проверит длину */
  fresh?: boolean;
}

function PasswordField({ label, value, onChange, fresh }: FieldProps) {
  return (
    <input
      type="password"
      placeholder={label}
      aria-label={label}
      autoComplete={fresh ? "new-password" : "current-password"}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      minLength={fresh ? 8 : undefined}
      maxLength={128}
      required
    />
  );
}

/** Чтобы менеджер паролей понял, чей это пароль. Человек поля не видит. */
const Username = ({ login }: { login: string }) => (
  <input type="text" autoComplete="username" value={login} readOnly hidden />
);

/** Общее для форм: отправка, ошибка и «новый пароль дважды». */
function usePasswordForm() {
  const { t } = useI18n();
  const [fresh, setFresh] = useState("");
  const [repeat, setRepeat] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function send(action: () => Promise<void>) {
    setError("");
    setBusy(true);
    try {
      await action();
    } catch (e) {
      setError(errorText(t, e));
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent, action: () => Promise<void>) {
    e.preventDefault();
    if (fresh !== repeat) setError(t.password.mismatch);
    else void send(action);
  }

  const fields = (
    <>
      <PasswordField label={t.password.fresh} value={fresh} onChange={setFresh} fresh />
      <PasswordField label={t.password.repeat} value={repeat} onChange={setRepeat} fresh />
    </>
  );
  return { fresh, busy, error, send, submit, fields };
}

/** Новый пароль по коду, который бот присылает в привязанный Telegram. */
export function ResetByCode({ login: known, onToken, onBack }: { login?: string; onToken: (t: string) => void; onBack: () => void }) {
  const { t } = useI18n();
  const form = usePasswordForm();
  const [login, setLogin] = useState(known ?? "");
  const [code, setCode] = useState("");
  const [asked, setAsked] = useState(false);

  const back = (
    <button type="button" className="link" onClick={onBack}>
      {t.cancel}
    </button>
  );

  if (!asked)
    return (
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          void form.send(async () => {
            await api.passwordCode(login.trim());
            setAsked(true);
          });
        }}
      >
        <p className="muted small">{t.password.codeAbout}</p>
        {known === undefined && (
          <input
            placeholder={t.login.login}
            aria-label={t.login.login}
            autoComplete="username"
            value={login}
            onChange={(e) => setLogin(e.target.value)}
            required
          />
        )}
        {form.error && <div className="error">{form.error}</div>}
        <button className="primary" disabled={form.busy}>
          {t.password.sendCode}
        </button>
        {back}
      </form>
    );

  return (
    <form
      className="stack"
      onSubmit={(e) =>
        form.submit(e, async () => onToken((await api.resetPassword(login.trim(), code.replace(/\s/g, ""), form.fresh)).access_token))
      }
    >
      <p className="muted small">{t.password.codeSent}</p>
      <Username login={login} />
      <input
        placeholder={t.password.code}
        aria-label={t.password.code}
        inputMode="numeric"
        autoComplete="one-time-code"
        value={code}
        onChange={(e) => setCode(e.target.value)}
        required
      />
      {form.fields}
      {form.error && <div className="error">{form.error}</div>}
      <button className="primary" disabled={form.busy}>
        {t.password.save}
      </button>
      {back}
    </form>
  );
}

/** «Пароль» во вкладке «Семья»: старый и новый, а если старый забыт — код в Telegram. */
export function MyPasswordCard({ me }: { me: User }) {
  const { t } = useI18n();
  const [mode, setMode] = useState<"closed" | "change" | "code">("closed");
  const [done, setDone] = useState(false);

  function finish(value: string) {
    token.set(value); // прежний токен этого устройства уже не действует
    setMode("closed");
    setDone(true);
  }

  return (
    <div className="card stack">
      <h3>{t.password.title}</h3>
      {mode === "closed" && (
        <>
          {done && <p className="small">{t.password.done}</p>}
          <button
            className="primary"
            onClick={() => {
              setDone(false);
              setMode("change");
            }}
          >
            {t.password.open}
          </button>
        </>
      )}
      {mode === "change" && (
        <ChangeForm me={me} onToken={finish} onForgot={() => setMode("code")} onBack={() => setMode("closed")} />
      )}
      {mode === "code" && <ResetByCode login={me.login} onToken={finish} onBack={() => setMode("closed")} />}
    </div>
  );
}

interface ChangeProps {
  me: User;
  onToken: (t: string) => void;
  onForgot: () => void;
  onBack: () => void;
}

function ChangeForm({ me, onToken, onForgot, onBack }: ChangeProps) {
  const { t } = useI18n();
  const form = usePasswordForm();
  const [old, setOld] = useState("");
  return (
    <form
      className="stack"
      onSubmit={(e) => form.submit(e, async () => onToken((await api.changePassword(old, form.fresh)).access_token))}
    >
      <p className="muted small">{t.password.about}</p>
      <Username login={me.login} />
      <PasswordField label={t.password.old} value={old} onChange={setOld} />
      {form.fields}
      {form.error && <div className="error">{form.error}</div>}
      <button className="primary" disabled={form.busy}>
        {t.password.save}
      </button>
      {me.telegram_linked ? (
        <button type="button" className="link" onClick={onForgot}>
          {t.password.forgotOld}
        </button>
      ) : (
        <p className="muted small">{t.password.askAdmin}</p>
      )}
      <button type="button" className="link" onClick={onBack}>
        {t.cancel}
      </button>
    </form>
  );
}

/** Админ задаёт новый пароль тому, кто забыл свой. */
export function MemberPasswordCard({ member, onClose }: { member: User; onClose: () => void }) {
  const { t } = useI18n();
  const form = usePasswordForm();
  const [mine, setMine] = useState("");
  const [done, setDone] = useState(false);

  if (done)
    return (
      <div className="card stack">
        <p>{t.password.memberDone(member.name)}</p>
        <button className="link" onClick={onClose}>
          {t.password.close}
        </button>
      </div>
    );

  return (
    <form
      className="card stack"
      onSubmit={(e) =>
        form.submit(e, async () => {
          await api.setMemberPassword(member.id, mine, form.fresh);
          setDone(true);
        })
      }
    >
      <h3>{t.password.memberTitle(member.name)}</h3>
      <p className="muted small">{t.password.memberAbout}</p>
      {form.fields}
      <PasswordField label={t.password.mine} value={mine} onChange={setMine} />
      {form.error && <div className="error">{form.error}</div>}
      <button className="primary" disabled={form.busy}>
        {t.password.save}
      </button>
      <button type="button" className="link" onClick={onClose}>
        {t.cancel}
      </button>
    </form>
  );
}
