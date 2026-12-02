import { FormEvent, useEffect, useState } from "react";
import { authApi, ordersApi, type Order, type OrderDetail, type OrderPayment, type User } from "./api";

type AuthMode = "login" | "bootstrap";

const SESSION_KEY = "kraft3d.access_token";

export default function App() {
  const [mode, setMode] = useState<AuthMode>("login");
  const [token, setToken] = useState(() => sessionStorage.getItem(SESSION_KEY) ?? "");
  const [user, setUser] = useState<User | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedOrder, setSelectedOrder] = useState<OrderDetail | null>(null);
  const [payments, setPayments] = useState<OrderPayment[]>([]);
  const [orderBusy, setOrderBusy] = useState(false);

  useEffect(() => {
    if (!token) return;
    let active = true;
    authApi.me(token).then((currentUser) => {
      if (!active) return;
      setUser(currentUser);
      if (currentUser.role_codes.includes("admin")) {
        authApi.listUsers(token).then((items) => {
          if (active) setUsers(items);
        }).catch((reason) => {
          if (active) setError(reason instanceof Error ? reason.message : "Не удалось загрузить пользователей");
        });
      }
    }).catch(() => {
      if (!active) return;
      sessionStorage.removeItem(SESSION_KEY);
      setToken("");
      setUser(null);
      setUsers([]);
    });
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    if (!token || !user) return;
    let active = true;
    ordersApi.list(token).then((items) => { if (active) setOrders(items); }).catch((reason) => {
      if (active) setError(reason instanceof Error ? reason.message : "Не удалось загрузить заказы");
    });
    return () => { active = false; };
  }, [token, user?.id]);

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
      setUsers((current) => [...current, created].sort((a, b) => a.id - b.id));
      form.reset();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось создать пользователя");
    } finally {
      setBusy(false);
    }
  }

  async function handleRoleChange(userId: number, roleCode: string) {
    if (!token) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const updated = await authApi.updateUserRole(token, userId, roleCode);
      setUsers((current) => current.map((item) => item.id === userId ? updated : item));
      if (user?.id === userId) setUser(updated);
      setNotice(`Роль пользователя ${updated.email} обновлена.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось изменить роль");
      try { setUsers(await authApi.listUsers(token)); } catch { /* Keep the last known list. */ }
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateOrder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setOrderBusy(true); setError(""); setNotice("");
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      const created = await ordersApi.create(token, {
        order_number: String(data.get("order_number") ?? "").trim(),
        status: "new",
        notes: String(data.get("notes") ?? "").trim() || undefined,
        items: [{
          name_snapshot: String(data.get("item_name") ?? "").trim(),
          quantity: String(data.get("quantity") ?? "1"),
          unit_price: String(data.get("unit_price") ?? "0"),
          unit_snapshot: String(data.get("unit") ?? "шт").trim() || "шт",
        }],
      });
      setOrders((current) => [created, ...current]);
      setSelectedOrder(created);
      setPayments([]);
      setNotice(`Заказ ${created.order_number} создан.`);
      form.reset();
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Не удалось создать заказ"); }
    finally { setOrderBusy(false); }
  }

  async function openOrder(orderId: number) {
    if (!token) return;
    setOrderBusy(true); setError("");
    try {
      const [detail, paymentRows] = await Promise.all([ordersApi.get(token, orderId), ordersApi.payments(token, orderId)]);
      setSelectedOrder(detail); setPayments(paymentRows);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Не удалось открыть заказ"); }
    finally { setOrderBusy(false); }
  }

  async function handleAddPayment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !selectedOrder) return;
    setOrderBusy(true); setError(""); setNotice("");
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      await ordersApi.addPayment(token, selectedOrder.id, {
        amount: String(data.get("amount") ?? ""),
        method: String(data.get("method") ?? "cash"),
        note: String(data.get("payment_note") ?? "").trim() || undefined,
      });
      await openOrder(selectedOrder.id);
      const refreshed = await ordersApi.list(token); setOrders(refreshed);
      setNotice("Платёж зарегистрирован."); form.reset();
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Не удалось зарегистрировать платёж"); }
    finally { setOrderBusy(false); }
  }

  function logout() {
    sessionStorage.removeItem(SESSION_KEY);
    setToken("");
    setUser(null);
    setUsers([]);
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
            <p className="security-note"><span className="security-dot" /> Авторизация через API</p>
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
          <>
          <section className="panel">
            <div className="panel-heading"><div><p className="eyebrow">ДОСТУПЫ</p><h2>Создать пользователя</h2></div><span className="panel-tag">ADMIN</span></div>
            <form className="user-form" onSubmit={handleCreateUser}>
              <Field label="Имя" name="display_name" placeholder="Имя сотрудника" required />
              <Field label="Электронная почта" name="email" type="email" placeholder="user@example.com" required />
              <Field label="Временный пароль" name="password" type="password" placeholder="Минимум 12 символов" minLength={12} required />
              <label className="field"><span>Роль</span><select name="role_code" defaultValue="operator"><option value="manager">Менеджер</option><option value="operator">Оператор</option><option value="viewer">Просмотр</option><option value="admin">Администратор</option></select></label>
              <button className="primary-button" type="submit" disabled={busy}>Создать пользователя</button>
            </form>
            <p className="form-hint">Учётная запись создаётся с выбранной ролью. Пароль передайте сотруднику отдельно.</p>
          </section>
          <section className="panel">
            <div className="panel-heading"><div><p className="eyebrow">УПРАВЛЕНИЕ ДОСТУПОМ</p><h2>Пользователи</h2></div><span className="panel-tag">{users.length} АККАУНТОВ</span></div>
            <div className="users-list">
              {users.map((item) => (
                <div className="user-row" key={item.id}>
                  <div className="user-row-identity">
                    <div className="account-avatar">{item.display_name.slice(0, 1).toUpperCase()}</div>
                    <div><strong>{item.display_name}</strong><span>{item.email}</span></div>
                  </div>
                  <label className="role-control"><span>Роль</span><select
                    value={item.role_codes[0] ?? ""}
                    disabled={busy}
                    onChange={(event) => void handleRoleChange(item.id, event.target.value)}
                    aria-label={`Роль пользователя ${item.email}`}
                  >
                    <option value="manager">Менеджер</option>
                    <option value="operator">Оператор</option>
                    <option value="viewer">Просмотр</option>
                    <option value="admin">Администратор</option>
                  </select></label>
                </div>
              ))}
            </div>
            <p className="form-hint">Нельзя снять роль у последнего администратора. Изменение доступа действует при следующем запросе пользователя.</p>
          </section>
          </>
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

function formatMoney(value: string) {
  return new Intl.NumberFormat("ru-RU", { style: "currency", currency: "RUB", maximumFractionDigits: 2 }).format(Number(value));
}

function Field(props: { label: string; name: string; type?: string; placeholder?: string; required?: boolean; minLength?: number }) {
  return <label className="field"><span>{props.label}</span><input name={props.name} type={props.type ?? "text"} placeholder={props.placeholder} required={props.required} minLength={props.minLength} autoComplete={props.type === "password" ? "current-password" : undefined} /></label>;
}

function ModuleCard(props: { number: string; title: string; description: string }) {
  return <article className="module-card"><span>{props.number}</span><h3>{props.title}</h3><p>{props.description}</p><div className="module-state">В разработке</div></article>;
}
