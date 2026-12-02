import { FormEvent, useEffect, useState } from "react";
import { authApi, type User } from "./api";

type AuthMode = "login" | "bootstrap";

const SESSION_KEY = "kraft3d.access_token";

export default function App() {
  const [mode, setMode] = useState<AuthMode>("login");
  const [token, setToken] = useState(() => sessionStorage.getItem(SESSION_KEY) ?? "");
  const [user, setUser] = useState<User | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!token) return;
    authApi.me(token).then(setUser).catch(() => {
      sessionStorage.removeItem(SESSION_KEY);
      setToken("");
      setUser(null);
    });
  }, [token]);

  async function acceptToken(accessToken: string) {
    sessionStorage.setItem(SESSION_KEY, accessToken);
    setToken(accessToken);
    const currentUser = await authApi.me(accessToken);
    setUser(currentUser);
  }

  async function handleAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const data = new FormData(event.currentTarget);
    const email = String(data.get("email") ?? "").trim();
    const password = String(data.get("password") ?? "");
    try {
      const result = mode === "login"
        ? await authApi.login(email, password)
        : await authApi.bootstrap({
            bootstrap_token: String(data.get("bootstrap_token") ?? ""),
            email,
            password,
            display_name: String(data.get("display_name") ?? "").trim(),
          });
      await acceptToken(result.access_token);
      setNotice(mode === "bootstrap" ? "Первый администратор создан." : "");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось выполнить вход");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setBusy(true);
    setError("");
    setNotice("");
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      const created = await authApi.createUser(token, {
        display_name: String(data.get("display_name") ?? "").trim(),
        email: String(data.get("email") ?? "").trim(),
        password: String(data.get("password") ?? ""),
        role_code: String(data.get("role_code") ?? "operator"),
      });
      setNotice(`Пользователь ${created.email} создан.`);
      form.reset();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось создать пользователя");
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    sessionStorage.removeItem(SESSION_KEY);
    setToken("");
    setUser(null);
    setNotice("");
    setError("");
  }

  if (!user) {
    return (
      <main className="auth-layout">
        <section className="brand-side">
          <div className="brand-mark">K3D</div>
          <p className="eyebrow">KRAFT 3D MANAGER</p>
          <h1>Управление мастерской.<br /><span>Без лишнего шума.</span></h1>
          <p className="brand-copy">Каталог, заказы, склад и производство в одной рабочей системе.</p>
          <div className="brand-footer">KRAFT 3D <span>•</span> MANAGER V2</div>
        </section>
        <section className="auth-side">
          <div className="auth-card">
            <div className="mobile-brand"><div className="brand-mark">K3D</div><span>KRAFT 3D</span></div>
            <p className="eyebrow">{mode === "login" ? "РАБОЧЕЕ ПРОСТРАНСТВО" : "ПЕРВИЧНАЯ НАСТРОЙКА"}</p>
            <h2>{mode === "login" ? "Вход в систему" : "Создать администратора"}</h2>
            <p className="form-hint">
              {mode === "login"
                ? "Войдите с учётной записью, созданной администратором."
                : "Создание доступно только при пустой базе и с секретным токеном сервера."}
            </p>
            <form onSubmit={handleAuth} className="auth-form">
              {mode === "bootstrap" && <Field label="Имя" name="display_name" placeholder="Как к вам обращаться" required />}
              <Field label="Электронная почта" name="email" type="email" placeholder="name@example.com" required />
              <Field label="Пароль" name="password" type="password" placeholder="Не менее 12 символов" minLength={mode === "bootstrap" ? 12 : 1} required />
              {mode === "bootstrap" && <Field label="Токен первичной настройки" name="bootstrap_token" type="password" placeholder="Токен из серверной конфигурации" minLength={24} required />}
              {error && <div className="message error" role="alert">{error}</div>}
              {notice && <div className="message success" role="status">{notice}</div>}
              <button className="primary-button" type="submit" disabled={busy}>
                {busy ? "Подождите…" : mode === "login" ? "Войти" : "Создать администратора"}
              </button>
            </form>
            <button className="text-button" type="button" onClick={() => { setMode(mode === "login" ? "bootstrap" : "login"); setError(""); setNotice(""); }}>
              {mode === "login" ? "Первый запуск? Создать администратора" : "Вернуться ко входу"}
            </button>
            <p className="security-note"><span className="security-dot" /> Защищённое подключение к API</p>
          </div>
        </section>
      </main>
    );
  }

  return (
    <main className="workspace">
      <header className="workspace-header">
        <div className="workspace-brand"><div className="brand-mark small">K3D</div><div><strong>KRAFT 3D</strong><span>MANAGER</span></div></div>
        <div className="account"><div className="account-avatar">{user.display_name.slice(0, 1).toUpperCase()}</div><div className="account-info"><strong>{user.display_name}</strong><span>{user.role_codes.join(" · ")}</span></div><button className="text-button logout" onClick={logout}>Выйти</button></div>
      </header>
      <section className="workspace-content">
        <p className="eyebrow">РАБОЧЕЕ ПРОСТРАНСТВО</p>
        <h1>Добро пожаловать, {user.display_name.split(" ")[0]}.</h1>
        <p className="brand-copy">Основа KRAFT 3D Manager v2 подключена. Следующий этап: рабочие модули.</p>
        {notice && <div className="message success" role="status">{notice}</div>}
        {error && <div className="message error" role="alert">{error}</div>}
        {user.role_codes.includes("admin") && (
          <section className="panel">
            <div className="panel-heading"><div><p className="eyebrow">ДОСТУПЫ</p><h2>Создать пользователя</h2></div><span className="panel-tag">ADMIN</span></div>
            <form className="user-form" onSubmit={handleCreateUser}>
              <Field label="Имя" name="display_name" placeholder="Имя сотрудника" required />
              <Field label="Электронная почта" name="email" type="email" placeholder="user@example.com" required />
              <Field label="Временный пароль" name="password" type="password" placeholder="Минимум 12 символов" minLength={12} required />
              <label className="field"><span>Роль</span><select name="role_code" defaultValue="operator"><option value="manager">Менеджер</option><option value="operator">Оператор</option><option value="viewer">Просмотр</option><option value="admin">Администратор</option></select></label>
              <button className="primary-button" type="submit" disabled={busy}>Создать пользователя</button>
            </form>
            <p className="form-hint">Пользователь создаётся с выбранной ролью. Список и изменение ролей добавим отдельным шагом.</p>
          </section>
        )}
        <section className="module-grid">
          <ModuleCard number="01" title="Каталог" description="Товары, категории и файлы" />
          <ModuleCard number="02" title="Заказы" description="Клиенты, позиции и оплаты" />
          <ModuleCard number="03" title="Склад" description="Материалы и движения" />
          <ModuleCard number="04" title="Производство" description="Задания и печатные сессии" />
        </section>
      </section>
    </main>
  );
}

function Field(props: { label: string; name: string; type?: string; placeholder?: string; required?: boolean; minLength?: number }) {
  return <label className="field"><span>{props.label}</span><input name={props.name} type={props.type ?? "text"} placeholder={props.placeholder} required={props.required} minLength={props.minLength} autoComplete={props.type === "password" ? "current-password" : undefined} /></label>;
}

function ModuleCard(props: { number: string; title: string; description: string }) {
  return <article className="module-card"><span>{props.number}</span><h3>{props.title}</h3><p>{props.description}</p><div className="module-state">В разработке</div></article>;
}
