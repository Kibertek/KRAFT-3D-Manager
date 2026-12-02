import { FormEvent, useEffect, useState } from "react";
import { authApi, ordersApi, moduleAApi, type Customer, type CatalogProduct, type Order, type OrderDetail, type OrderPayment, type OrderPaymentSummary, type CustomerAdvance, type ProductionEmployee, type ProductionJob, type ProductionResponsibleHistory, type User } from "./api";
import ProductionSessionsPanel from "./ProductionSessionsPanel";
import CatalogPanel from "./CatalogPanel";

type AuthMode = "login" | "bootstrap";

const SESSION_KEY = "kraft3d.access_token";
type DraftLine = { id: number; itemId?: number; productId: string; name: string; quantity: string; price: string; unit: string };
const createDraftLine = (id: number): DraftLine => ({ id, productId: "", name: "", quantity: "1", price: "0.00", unit: "шт" });

export default function App() {
  const [mode, setMode] = useState<AuthMode>("login");
  const [token, setToken] = useState(() => sessionStorage.getItem(SESSION_KEY) ?? "");
  const [user, setUser] = useState<User | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [orders, setOrders] = useState<Order[]>([]);
  const [orderSearch, setOrderSearch] = useState("");
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [catalogProducts, setCatalogProducts] = useState<CatalogProduct[]>([]);
  const [draftLines, setDraftLines] = useState<DraftLine[]>([createDraftLine(1)]);
  const [nextLineId, setNextLineId] = useState(2);
  const [selectedOrder, setSelectedOrder] = useState<OrderDetail | null>(null);
  const [payments, setPayments] = useState<OrderPayment[]>([]);
  const [paymentSummary, setPaymentSummary] = useState<OrderPaymentSummary | null>(null);
  const [advances, setAdvances] = useState<CustomerAdvance[]>([]);
  const [productionJob, setProductionJob] = useState<ProductionJob | null>(null);
  const [productionEmployees, setProductionEmployees] = useState<ProductionEmployee[]>([]);
  const [responsibleEmployeeId, setResponsibleEmployeeId] = useState("");
  const [productionStatusDraft, setProductionStatusDraft] = useState("planned");
  const [productionResponsibleDraft, setProductionResponsibleDraft] = useState("");
  const [productionChangeReason, setProductionChangeReason] = useState("");
  const [productionHistory, setProductionHistory] = useState<ProductionResponsibleHistory[]>([]);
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
    Promise.all([ordersApi.list(token), ordersApi.customers(token), ordersApi.productionEmployees(token), moduleAApi.products(token)]).then(([items, customerRows, employeeRows, productRows]) => { if (active) { setOrders(items); setCustomers(customerRows); setProductionEmployees(employeeRows); setCatalogProducts(productRows); } }).catch((reason) => {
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
    const validLines = draftLines.filter((line) => line.name.trim());
    if (!validLines.length || validLines.some((line) => Number(line.quantity) <= 0 || Number(line.price) < 0 || !Number.isFinite(Number(line.quantity)) || !Number.isFinite(Number(line.price)))) {
      setError("Добавьте хотя бы одну позицию и проверьте количество и цену.");
      setOrderBusy(false);
      return;
    }
    try {
      const customerValue = String(data.get("customer_id") ?? "");
      const created = await ordersApi.create(token, {
        order_number: String(data.get("order_number") ?? "").trim(),
        customer_id: customerValue ? Number(customerValue) : null,
        status: "new",
        notes: String(data.get("notes") ?? "").trim() || undefined,
        items: validLines.map((line) => ({
          product_id: line.productId ? Number(line.productId) : null,
          sku_snapshot: line.productId ? catalogProducts.find((product) => product.id === Number(line.productId))?.sku ?? null : null,
          name_snapshot: line.name.trim(),
          quantity: line.quantity,
          unit_price: line.price,
          unit_snapshot: line.unit.trim() || "шт",
        })),
      });
      setOrders((current) => [created, ...current]);
      setSelectedOrder(created);
      setPaymentSummary(await ordersApi.paymentSummary(token, created.id));
      setPayments([]);
      setAdvances([]);
      setProductionJob(null);
      setResponsibleEmployeeId("");
      setNotice(`Заказ ${created.order_number} создан.`);
      form.reset();
      setDraftLines([createDraftLine(nextLineId)]);
      setNextLineId((id) => id + 1);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Не удалось создать заказ"); }
    finally { setOrderBusy(false); }
  }

  function updateDraftLine(id: number, field: keyof Omit<DraftLine, "id">, value: string) {
    setDraftLines((current) => current.map((line) => line.id === id ? { ...line, [field]: value } : line));
  }

  async function openOrder(orderId: number) {
    if (!token) return;
    setOrderBusy(true); setError("");
    try {
      const detail = await ordersApi.get(token, orderId);
      const [paymentRows, advanceRows, job, summary] = await Promise.all([
        ordersApi.payments(token, orderId),
        detail.customer_id ? ordersApi.advances(token, detail.customer_id) : Promise.resolve([]),
        ordersApi.productionJob(token, orderId).catch((reason) => {
          if (reason instanceof Error && reason.message.toLowerCase().includes("not found")) return null;
          throw reason;
        }),
        ordersApi.paymentSummary(token, orderId),
      ]);
      const historyRows = job ? await ordersApi.productionResponsibleHistory(token, job.id) : [];
      setSelectedOrder(detail);
      setPaymentSummary(summary);
      setDraftLines(detail.items.map((item) => ({
        id: item.id,
        itemId: item.id,
        productId: item.product_id ? String(item.product_id) : "",
        name: item.name_snapshot,
        quantity: item.quantity,
        price: item.unit_price,
        unit: item.unit_snapshot,
      })));
      setNextLineId(Math.max(0, ...detail.items.map((item) => item.id)) + 1);
      setPayments(paymentRows); setAdvances(advanceRows); setProductionJob(job); setProductionHistory(historyRows);
      setProductionStatusDraft(job?.status ?? "planned");
      setProductionResponsibleDraft(job?.responsible_user_id ? String(job.responsible_user_id) : "");
      setProductionChangeReason("");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Не удалось открыть заказ"); }
    finally { setOrderBusy(false); }
  }

  async function handleSaveOrderItems(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !selectedOrder) return;
    if (draftLines.some((line) => !line.name.trim() || !line.unit.trim() || Number(line.quantity) <= 0 || !Number.isFinite(Number(line.quantity)) || Number(line.price) < 0 || !Number.isFinite(Number(line.price)))) {
      setError("Проверьте наименование, единицу, количество и цену каждой позиции.");
      return;
    }
    setOrderBusy(true); setError(""); setNotice("");
    try {
      const updated = await ordersApi.replaceItems(token, selectedOrder.id, draftLines.map((line) => ({
        ...(line.itemId ? { item_id: line.itemId } : {}),
        product_id: line.productId ? Number(line.productId) : null,
        name_snapshot: line.name.trim(),
        unit_snapshot: line.unit.trim(),
        quantity: line.quantity,
        unit_price: line.price,
      })));
      setSelectedOrder(updated);
      setPaymentSummary(await ordersApi.paymentSummary(token, updated.id));
      setOrders((current) => current.map((order) => order.id === updated.id ? updated : order));
      setDraftLines(updated.items.map((item) => ({
        id: item.id, itemId: item.id, productId: item.product_id ? String(item.product_id) : "",
        name: item.name_snapshot, quantity: item.quantity, price: item.unit_price, unit: item.unit_snapshot,
      })));
      setNextLineId(Math.max(0, ...updated.items.map((item) => item.id)) + 1);
      setNotice(`Позиции заказа ${updated.order_number} сохранены.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось сохранить позиции заказа");
    } finally {
      setOrderBusy(false);
    }
  }

  async function handleUpdateOrder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !selectedOrder) return;
    const data = new FormData(event.currentTarget);
    setOrderBusy(true); setError(""); setNotice("");
    try {
      const updated = await ordersApi.update(token, selectedOrder.id, {
        customer_id: String(data.get("customer_id") ?? "") ? Number(data.get("customer_id")) : null,
        status: String(data.get("status") ?? selectedOrder.status),
        notes: String(data.get("notes") ?? "").trim() || null,
      });
      setSelectedOrder(updated);
      setOrders((current) => current.map((order) => order.id === updated.id ? updated : order));
      setAdvances(updated.customer_id ? await ordersApi.advances(token, updated.customer_id) : []);
      setNotice(`Заказ ${updated.order_number} обновлён.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось обновить заказ");
    } finally {
      setOrderBusy(false);
    }
  }

  async function handleCreateProductionJob() {
    if (!token || !selectedOrder) return;
    setOrderBusy(true); setError(""); setNotice("");
    try {
      const job = await ordersApi.createProductionJob(token, selectedOrder.id, { responsible_user_id: responsibleEmployeeId ? Number(responsibleEmployeeId) : null });
      const refreshedOrder = await ordersApi.get(token, selectedOrder.id);
      setSelectedOrder(refreshedOrder);
      setProductionJob(job);
      setProductionStatusDraft(job.status);
      setProductionResponsibleDraft(job.responsible_user_id ? String(job.responsible_user_id) : "");
      setProductionHistory(await ordersApi.productionResponsibleHistory(token, job.id));
      setOrders(await ordersApi.list(token));
      setNotice(`Производственное задание #${job.id} создано.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось создать производственное задание");
    } finally {
      setOrderBusy(false);
    }
  }

  async function handleUpdateProductionJob() {
    if (!token || !productionJob) return;
    const nextResponsibleId = productionResponsibleDraft ? Number(productionResponsibleDraft) : null;
    const statusChanged = productionStatusDraft !== productionJob.status;
    const responsibleChanged = nextResponsibleId !== productionJob.responsible_user_id;
    if (!statusChanged && !responsibleChanged) return;
    setOrderBusy(true); setError(""); setNotice("");
    try {
      const updated = await ordersApi.updateProductionJob(token, productionJob.id, {
        status: productionStatusDraft,
        responsible_user_id: nextResponsibleId,
        reason: productionChangeReason.trim() || undefined,
      });
      setProductionJob(updated);
      setProductionStatusDraft(updated.status);
      setProductionResponsibleDraft(updated.responsible_user_id ? String(updated.responsible_user_id) : "");
      setProductionHistory(await ordersApi.productionResponsibleHistory(token, updated.id));
      if (selectedOrder) {
        setSelectedOrder(await ordersApi.get(token, selectedOrder.id));
        setOrders(await ordersApi.list(token));
      }
      setProductionChangeReason("");
      setNotice("Производственное задание обновлено.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось обновить производственное задание");
    } finally {
      setOrderBusy(false);
    }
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

  async function handleRefundPayment(event: FormEvent<HTMLFormElement>, paymentId: number) {
    event.preventDefault();
    if (!token || !selectedOrder) return;
    const data = new FormData(event.currentTarget);
    const refundAmount = String(data.get("refund_amount") ?? "");
    const refundReason = String(data.get("refund_reason") ?? "").trim();
    if (!window.confirm(`Подтвердить возврат ${refundAmount} ₽ по платежу #${paymentId}?
Причина: ${refundReason}`)) return;
    setOrderBusy(true); setError(""); setNotice("");
    try {
      await ordersApi.refundPayment(token, paymentId, { amount: refundAmount, reason: refundReason });
      await openOrder(selectedOrder.id);
      setOrders(await ordersApi.list(token));
      setNotice("Возврат по платежу зарегистрирован.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Не удалось оформить возврат"); }
    finally { setOrderBusy(false); }
  }

  async function handleAllocateAdvance(event: FormEvent<HTMLFormElement>, advanceId: number) {
    event.preventDefault();
    if (!token || !selectedOrder) return;
    setOrderBusy(true); setError(""); setNotice("");
    const data = new FormData(event.currentTarget);
    try {
      await ordersApi.allocateAdvance(token, advanceId, { order_id: selectedOrder.id, amount: String(data.get("allocation_amount") ?? "") });
      await openOrder(selectedOrder.id);
      setOrders(await ordersApi.list(token));
      setNotice("Аванс зачтён в оплату заказа.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Не удалось зачесть аванс"); }
    finally { setOrderBusy(false); }
  }

  async function handleRefundAdvance(event: FormEvent<HTMLFormElement>, advanceId: number) {
    event.preventDefault();
    if (!token) return;
    const data = new FormData(event.currentTarget);
    const refundAmount = String(data.get("advance_refund_amount") ?? "");
    const refundReason = String(data.get("advance_refund_reason") ?? "").trim();
    if (!window.confirm(`Подтвердить возврат аванса ${refundAmount} ₽?
Причина: ${refundReason}`)) return;
    setOrderBusy(true); setError(""); setNotice("");
    try {
      await ordersApi.refundAdvance(token, advanceId, { amount: refundAmount, reason: refundReason });
      if (selectedOrder) await openOrder(selectedOrder.id);
      setNotice("Возврат остатка аванса зарегистрирован.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Не удалось вернуть аванс"); }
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

  const normalizedOrderSearch = orderSearch.trim().toLocaleLowerCase("ru-RU");
  const visibleOrders = orders.filter((order) => {
    const customerName = customers.find((customer) => customer.id === order.customer_id)?.name ?? "";
    return [order.order_number, orderStatusLabel(order.status), paymentStatusLabel(order.payment_status), customerName, order.notes ?? ""]
      .some((value) => value.toLocaleLowerCase("ru-RU").includes(normalizedOrderSearch));
  });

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
        <CatalogPanel token={token} onCustomersChanged={async () => { setCustomers(await ordersApi.customers(token)); }} onProductsChanged={async () => { setCatalogProducts(await moduleAApi.products(token)); }} />
        <section className="panel orders-panel">
          <div className="panel-heading"><div><p className="eyebrow">МОДУЛЬ 02</p><h2>Заказы и оплаты</h2></div><span className="panel-tag">{orders.length} ЗАКАЗОВ</span></div>
          <form className="order-create-form" onSubmit={handleCreateOrder}>
            <Field label="Номер заказа" name="order_number" placeholder="Например, K3D-2026-001" required />
            <label className="field"><span>Клиент</span><select name="customer_id" defaultValue=""><option value="">Без клиента</option>{customers.map((customer) => <option value={customer.id} key={customer.id}>{customer.name}{customer.phone ? ` · ${customer.phone}` : ""}</option>)}</select></label>
            <Field label="Комментарий" name="notes" placeholder="Необязательно" />
            <div className="order-lines-editor">
              <div className="order-lines-title"><strong>Позиции заказа</strong><button className="text-button" type="button" onClick={() => { setDraftLines((current) => [...current, createDraftLine(nextLineId)]); setNextLineId((id) => id + 1); }}>+ Добавить позицию</button></div>
              {draftLines.map((line, index) => <div className="draft-line" key={line.id}>
                <label className="field"><span>Товар из каталога</span><select value={line.productId} onChange={(event) => { const selected = catalogProducts.find((product) => product.id === Number(event.target.value)); setDraftLines((current) => current.map((item) => item.id === line.id ? { ...item, productId: event.target.value, name: selected?.name ?? "", unit: selected?.unit ?? "шт" } : item)); }}><option value="">Ручная позиция</option>{catalogProducts.filter((product) => product.is_active).map((product) => <option value={product.id} key={product.id}>{product.sku} · {product.name}</option>)}</select></label>
                <label className="field"><span>Наименование {index + 1}</span><input value={line.name} onChange={(event) => updateDraftLine(line.id, "name", event.target.value)} placeholder="Название изделия" /></label>
                <label className="field"><span>Кол-во</span><input type="number" min="0.001" step="0.001" value={line.quantity} onChange={(event) => updateDraftLine(line.id, "quantity", event.target.value)} /></label>
                <label className="field"><span>Цена, ₽</span><input type="number" min="0" step="0.01" value={line.price} onChange={(event) => updateDraftLine(line.id, "price", event.target.value)} /></label>
                <label className="field"><span>Ед.</span><input value={line.unit} onChange={(event) => updateDraftLine(line.id, "unit", event.target.value)} /></label>
                <button className="text-button remove-line" type="button" disabled={draftLines.length === 1} onClick={() => setDraftLines((current) => current.filter((item) => item.id !== line.id))} aria-label="Удалить позицию">Удалить</button>
                <div className="draft-line-total">Сумма позиции: {(Math.max(0, Number(line.quantity) || 0) * Math.max(0, Number(line.price) || 0)).toLocaleString("ru-RU", { style: "currency", currency: "RUB" })}</div>
              </div>)}
              <div className="order-total"><span>Итого по заказу</span><strong>{draftLines.reduce((sum, line) => sum + Math.max(0, Number(line.quantity) || 0) * Math.max(0, Number(line.price) || 0), 0).toLocaleString("ru-RU", { style: "currency", currency: "RUB" })}</strong></div>
            </div>
            <button className="primary-button" type="submit" disabled={orderBusy}>Создать заказ</button>
          </form>
          <div className="orders-layout">
            <div className="orders-list">
              <input className="orders-search" type="search" value={orderSearch} onChange={(event) => setOrderSearch(event.target.value)} placeholder="Поиск по номеру, статусу или комментарию" aria-label="Поиск заказов" />
              {visibleOrders.length ? visibleOrders.map((order) => <button className={`order-list-item ${selectedOrder?.id === order.id ? "active" : ""}`} type="button" key={order.id} onClick={() => void openOrder(order.id)}>
                <span><strong>{order.order_number}</strong><small>{orderStatusLabel(order.status)} · {paymentStatusLabel(order.payment_status)}</small>{customers.find((customer) => customer.id === order.customer_id)?.name && <small>{customers.find((customer) => customer.id === order.customer_id)?.name}</small>}</span><b>{formatMoney(order.total_amount)}</b>
              </button>) : <p className="form-hint">{orders.length ? "По запросу ничего не найдено." : "Заказов пока нет."}</p>}
            </div>
            <div className="order-detail">
              {selectedOrder ? <>
                <div className="order-detail-heading"><div><p className="eyebrow">ЗАКАЗ</p><h3>{selectedOrder.order_number}</h3></div><strong>{formatMoney(selectedOrder.total_amount)}</strong></div>
                <p className="payment-status">Оплата: <strong>{paymentStatusLabel(selectedOrder.payment_status)}</strong></p>
                <form className="order-edit-form" key={selectedOrder.id} onSubmit={handleUpdateOrder}>
                  <label className="field"><span>Клиент</span><select name="customer_id" defaultValue={selectedOrder.customer_id ? String(selectedOrder.customer_id) : ""}><option value="">Без клиента</option>{customers.map((customer) => <option value={customer.id} key={customer.id}>{customer.name}</option>)}</select></label>
                  <label className="field"><span>Статус заказа</span><select name="status" defaultValue={selectedOrder.status}>{["draft", "new", "accepted_for_work", "waiting_for_production", "in_production", "ready_for_pickup", "partially_issued", "completed", "canceled", "archived"].map((status) => <option value={status} key={status}>{orderStatusLabel(status)}</option>)}</select></label>
                  <label className="field"><span>Комментарий к заказу</span><textarea name="notes" defaultValue={selectedOrder.notes ?? ""} rows={3} placeholder="Комментарий, требования или примечание" /></label>
                  <button className="secondary-button" type="submit" disabled={orderBusy}>Сохранить данные заказа</button>
                </form>
                <section className="production-job-panel">
                  <div className="production-job-heading"><h3 className="subheading">Производство</h3>{productionJob && <span className="panel-tag">ЗАДАНИЕ #{productionJob.id}</span>}</div>
                  {productionJob ? <div className="production-job-summary">
                    <p>Статус: <strong>{productionStatusLabel(productionJob.status)}</strong></p>
                    <p>Ответственный: <strong>{productionJob.responsible_user_id ? productionEmployees.find((employee) => employee.id === productionJob.responsible_user_id)?.display_name ?? `Сотрудник #${productionJob.responsible_user_id}` : "Не назначен"}</strong></p>
                    {productionJob.planned_start_at && <p>План начала: {new Date(productionJob.planned_start_at).toLocaleString("ru-RU")}</p>}
                    {productionJob.planned_end_at && <p>План окончания: {new Date(productionJob.planned_end_at).toLocaleString("ru-RU")}</p>}
                    <div className="production-job-edit">
                      <label className="field"><span>Статус задания</span><select value={productionStatusDraft} onChange={(event) => setProductionStatusDraft(event.target.value)}>{productionStatusOptions(productionJob.status).map((status) => <option value={status} key={status}>{productionStatusLabel(status)}</option>)}</select></label>
                      <label className="field"><span>Ответственный сотрудник</span><select value={productionResponsibleDraft} onChange={(event) => setProductionResponsibleDraft(event.target.value)}><option value="">Не назначен</option>{productionEmployees.map((employee) => <option value={employee.id} key={employee.id}>{employee.display_name}</option>)}</select></label>
                      <label className="field"><span>Комментарий к изменению</span><input value={productionChangeReason} onChange={(event) => setProductionChangeReason(event.target.value)} placeholder="Необязательно" /></label>
                      <button className="secondary-button" type="button" disabled={orderBusy || (productionStatusDraft === productionJob.status && productionResponsibleDraft === (productionJob.responsible_user_id ? String(productionJob.responsible_user_id) : ""))} onClick={() => void handleUpdateProductionJob()}>Сохранить изменения</button>
                    </div>
                    {productionHistory.length > 0 && <div className="production-history"><strong>История ответственного</strong>{productionHistory.map((entry) => <p key={entry.id}>{new Date(entry.changed_at).toLocaleString("ru-RU")}: {entry.previous_user_id ? productionEmployees.find((employee) => employee.id === entry.previous_user_id)?.display_name ?? `#${entry.previous_user_id}` : "Не назначен"} → {entry.new_user_id ? productionEmployees.find((employee) => employee.id === entry.new_user_id)?.display_name ?? `#${entry.new_user_id}` : "Не назначен"}{entry.reason ? ` · ${entry.reason}` : ""}</p>)}</div>}
                  </div> : <div className="production-job-summary">
                    <p className="form-hint">Заказ ещё не передан в производство.</p>
                    {["new", "accepted_for_work", "waiting_for_production"].includes(selectedOrder.status) && <>
                      <label className="field production-responsible-select"><span>Ответственный сотрудник</span><select value={responsibleEmployeeId} onChange={(event) => setResponsibleEmployeeId(event.target.value)}><option value="">Не назначен</option>{productionEmployees.map((employee) => <option value={employee.id} key={employee.id}>{employee.display_name}</option>)}</select></label>
                      <button className="secondary-button" type="button" onClick={() => void handleCreateProductionJob()} disabled={orderBusy}>Создать производственное задание</button>
                    </>}
                  </div>}
                </section>
                {productionJob && token && <ProductionSessionsPanel token={token} job={productionJob} items={selectedOrder.items} employees={productionEmployees} currentUserId={user?.id ?? null} onJobChange={(job) => { setProductionJob(job); setProductionStatusDraft(job.status); }} />}
                <form className="order-item-edit-form" onSubmit={handleSaveOrderItems}>
                  <div className="order-lines-title"><strong>Состав заказа</strong><button className="text-button" type="button" disabled={orderBusy} onClick={() => { setDraftLines((current) => [...current, createDraftLine(nextLineId)]); setNextLineId((id) => id + 1); }}>+ Добавить позицию</button></div>
                  {draftLines.map((line, index) => <div className="order-item-edit-row" key={line.id}>
                    <label className="field"><span>Товар</span><select value={line.productId} onChange={(event) => { const product = catalogProducts.find((item) => item.id === Number(event.target.value)); setDraftLines((current) => current.map((item) => item.id === line.id ? { ...item, productId: event.target.value, name: product?.name ?? item.name, unit: product?.unit ?? item.unit } : item)); }}><option value="">Ручная позиция</option>{catalogProducts.filter((product) => product.is_active).map((product) => <option value={product.id} key={product.id}>{product.sku} · {product.name}</option>)}</select></label>
                    <label className="field"><span>Название {index + 1}</span><input value={line.name} onChange={(event) => updateDraftLine(line.id, "name", event.target.value)} required maxLength={240} /></label>
                    <label className="field"><span>Кол-во</span><input type="number" min="0.001" step="0.001" value={line.quantity} onChange={(event) => updateDraftLine(line.id, "quantity", event.target.value)} required /></label>
                    <label className="field"><span>Цена, ₽</span><input type="number" min="0" step="0.01" value={line.price} onChange={(event) => updateDraftLine(line.id, "price", event.target.value)} required /></label>
                    <label className="field"><span>Ед.</span><input value={line.unit} onChange={(event) => updateDraftLine(line.id, "unit", event.target.value)} required maxLength={24} /></label>
                    <button className="text-button remove-line" type="button" disabled={orderBusy || draftLines.length === 1} onClick={() => setDraftLines((current) => current.filter((item) => item.id !== line.id))} aria-label="Удалить позицию">Удалить</button>
                    <div className="draft-line-total">Сумма: {formatMoney((Math.max(0, Number(line.quantity) || 0) * Math.max(0, Number(line.price) || 0)).toFixed(2))}</div>
                  </div>)}
                  <div className="order-total"><span>Итого по заказу</span><strong>{formatMoney(draftLines.reduce((sum, line) => sum + Math.max(0, Number(line.quantity) || 0) * Math.max(0, Number(line.price) || 0), 0).toFixed(2))}</strong></div>
                  <button className="secondary-button" type="submit" disabled={orderBusy}>Сохранить позиции</button>
                </form>
                <h3 className="subheading">Платежи</h3>
                {paymentSummary && <div className="payment-summary">
                  <div><span>Сумма заказа</span><strong>{formatMoney(paymentSummary.total_amount)}</strong></div>
                  <div><span>Зачтено в оплату</span><strong>{formatMoney(paymentSummary.applied_amount)}</strong></div>
                  <div className="payment-summary-due"><span>Осталось оплатить</span><strong>{formatMoney(paymentSummary.amount_due)}</strong></div>
                </div>}
                {payments.map((payment) => <div className="payment-row payment-row-expanded" key={payment.id}>
                  <div className="payment-row-summary"><span>{paymentMethodLabel(payment.method)}<small>{new Date(payment.created_at).toLocaleDateString("ru-RU")}{payment.note ? ` · ${payment.note}` : ""}</small><small>Возвращено: {formatMoney(payment.refunded_amount)}</small></span><b>{formatMoney(payment.amount)}</b></div>
                  {paymentRefundableAmount(payment, advances) > 0 && <form className="inline-finance-form" onSubmit={(event) => void handleRefundPayment(event, payment.id)}>
                    <Field label="Сумма возврата, ₽" name="refund_amount" type="number" min={0.01} step={0.01} max={paymentRefundableAmount(payment, advances)} placeholder={paymentRefundableAmount(payment, advances).toFixed(2)} required />
                    <Field label="Причина" name="refund_reason" placeholder="Причина возврата" required />
                    <button className="secondary-button" type="submit" disabled={orderBusy}>Оформить возврат</button>
                  </form>}
                </div>)}
                {selectedOrder.customer_id && <section className="advances-panel">
                  <h3 className="subheading">Авансы клиента</h3>
                  {advances.filter((advance) => Number(advance.balance_amount) > 0).length ? advances.filter((advance) => Number(advance.balance_amount) > 0).map((advance) => <div className="advance-card" key={advance.id}>
                    <div className="advance-card-heading"><strong>Аванс #{advance.id}</strong><b>Остаток {formatMoney(advance.balance_amount)}</b></div>
                    {advance.note && <p className="form-hint">{advance.note}</p>}
                    <form className="inline-finance-form" onSubmit={(event) => void handleAllocateAdvance(event, advance.id)}>
                      <Field label="Зачесть в заказ, ₽" name="allocation_amount" type="number" placeholder={Number(advance.balance_amount).toFixed(2)} required />
                      <button className="secondary-button" type="submit" disabled={orderBusy || Number(selectedOrder.total_amount) <= 0}>Зачесть аванс</button>
                    </form>
                    <form className="inline-finance-form" onSubmit={(event) => void handleRefundAdvance(event, advance.id)}>
                      <Field label="Вернуть аванс, ₽" name="advance_refund_amount" type="number" placeholder={Number(advance.balance_amount).toFixed(2)} required />
                      <Field label="Причина" name="advance_refund_reason" placeholder="Причина возврата" required />
                      <button className="secondary-button" type="submit" disabled={orderBusy}>Вернуть остаток</button>
                    </form>
                  </div>) : <p className="form-hint">Доступных авансов нет.</p>}
                </section>}
                <form className="payment-form" onSubmit={handleAddPayment}>
                  <label className="field"><span>Сумма, ₽</span><input name="amount" type="number" min="0.01" step="0.01" placeholder={paymentSummary?.amount_due ?? "0.00"} required /></label>
                  <label className="field"><span>Способ</span><select name="method" defaultValue="cash"><option value="cash">Наличные</option><option value="bank_transfer">Перевод</option><option value="card">Карта</option><option value="other">Другое</option></select></label>
                  <Field label="Комментарий" name="payment_note" placeholder="Необязательно" />
                  <button className="primary-button" type="submit" disabled={orderBusy}>Принять оплату</button>
                  <p className="form-hint payment-form-hint">Переплата автоматически станет авансом клиента. Для переплаты у заказа должен быть указан клиент.</p>
                </form>
              </> : <p className="form-hint">Выберите заказ, чтобы посмотреть позиции и зарегистрировать оплату.</p>}
            </div>
          </div>
        </section>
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

function paymentRefundableAmount(payment: OrderPayment, advances: CustomerAdvance[]) {
  const advanceAmount = advances
    .filter((advance) => advance.source_order_payment_id === payment.id)
    .reduce((sum, advance) => sum + Number(advance.original_amount), 0);
  return Math.max(0, Number(payment.amount) - Number(payment.refunded_amount) - advanceAmount);
}

function paymentMethodLabel(method: string) {
  const labels: Record<string, string> = { cash: "Наличные", bank_transfer: "Перевод", card: "Карта", other: "Другое" };
  return labels[method] ?? method;
}

function productionStatusOptions(current: string) {
  const transitions: Record<string, string[]> = {
    planned: ["planned", "waiting_for_material", "ready", "canceled"],
    waiting_for_material: ["waiting_for_material", "ready", "canceled"],
    ready: ["ready", "in_production", "canceled"],
    in_production: ["in_production", "ready", "quality_control", "canceled"],
    quality_control: ["quality_control", "in_production", "completed", "canceled"],
    completed: ["completed"],
    canceled: ["canceled"],
  };
  return transitions[current] ?? [current];
}

function productionStatusLabel(status: string) {
  const labels: Record<string, string> = {
    planned: "Запланировано",
    waiting_for_material: "Ожидает материалы",
    ready: "Готово к запуску",
    in_production: "В производстве",
    quality_control: "Контроль качества",
    completed: "Завершено",
    canceled: "Отменено",
  };
  return labels[status] ?? status;
}

function orderStatusLabel(status: string) {
  const labels: Record<string, string> = {
    draft: "Черновик",
    new: "Новый",
    accepted_for_work: "Принят в работу",
    waiting_for_production: "Ожидает производства",
    in_production: "В производстве",
    ready_for_pickup: "Готов к выдаче",
    partially_issued: "Выдан частично",
    completed: "Завершён",
    canceled: "Отменён",
    archived: "В архиве",
  };
  return labels[status] ?? status;
}

function paymentStatusLabel(status: string) {
  const labels: Record<string, string> = { unpaid: "Не оплачено", partially_paid: "Частично оплачено", paid: "Оплачено", overpaid: "Переплата", refunded: "Возвращено" };
  return labels[status] ?? status;
}

function Field(props: { label: string; name: string; type?: string; placeholder?: string; required?: boolean; minLength?: number; min?: number; max?: number; step?: number }) {
  return <label className="field"><span>{props.label}</span><input name={props.name} type={props.type ?? "text"} placeholder={props.placeholder} required={props.required} minLength={props.minLength} min={props.min} max={props.max} step={props.step} autoComplete={props.type === "password" ? "current-password" : undefined} /></label>;
}

function ModuleCard(props: { number: string; title: string; description: string }) {
  return <article className="module-card"><span>{props.number}</span><h3>{props.title}</h3><p>{props.description}</p><div className="module-state">В разработке</div></article>;
}
