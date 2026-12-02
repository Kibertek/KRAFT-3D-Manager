import { useEffect, useState } from "react";
import { ordersApi, type OrderItem, type ProductionEmployee, type ProductionJob, type ProductionPrinter, type ProductionSession, type ProductionQualityControlItem } from "./api";

type Props = {
  token: string;
  job: ProductionJob;
  items: OrderItem[];
  employees: ProductionEmployee[];
  currentUserId: number | null;
  onJobChange: (job: ProductionJob) => void;
};

export default function ProductionSessionsPanel({ token, job, items, employees, currentUserId, onJobChange }: Props) {
  const [printers, setPrinters] = useState<ProductionPrinter[]>([]);
  const [sessions, setSessions] = useState<ProductionSession[]>([]);
  const [qualityItems, setQualityItems] = useState<ProductionQualityControlItem[]>([]);
  const [qcDrafts, setQcDrafts] = useState<Record<number, { accepted: string; rejected: string; note: string }>>({});
  const [printerName, setPrinterName] = useState("");
  const [itemId, setItemId] = useState(items[0] ? String(items[0].id) : "");
  const [printerId, setPrinterId] = useState("");
  const [operatorId, setOperatorId] = useState(currentUserId ? String(currentUserId) : "");
  const [estimate, setEstimate] = useState("");
  const [actualMinutes, setActualMinutes] = useState("");
  const [producedQuantity, setProducedQuantity] = useState("1");
  const [materialName, setMaterialName] = useState("PETG");
  const [grams, setGrams] = useState("");
  const [failureReason, setFailureReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function refresh() {
    const [printerRows, sessionRows, qcRows] = await Promise.all([
      ordersApi.printers(token), ordersApi.productionSessions(token, job.id),
      ordersApi.qualityControlQueue(token, job.id),
    ]);
    setPrinters(printerRows); setSessions(sessionRows); setQualityItems(qcRows);
    setPrinterId((current) => current || (printerRows[0] ? String(printerRows[0].id) : ""));
  }

  useEffect(() => { void refresh().catch((e) => setError(e instanceof Error ? e.message : "Не удалось загрузить печатные сессии")); }, [token, job.id]);

  async function addPrinter() {
    if (!printerName.trim()) return;
    setBusy(true); setError("");
    try {
      const row = await ordersApi.createPrinter(token, printerName.trim());
      setPrinters((current) => [...current, row].sort((a, b) => a.name.localeCompare(b.name)));
      setPrinterId(String(row.id)); setPrinterName("");
    } catch (e) { setError(e instanceof Error ? e.message : "Не удалось добавить принтер"); }
    finally { setBusy(false); }
  }

  async function start() {
    if (!itemId || !printerId || !operatorId) return;
    setBusy(true); setError("");
    try {
      await ordersApi.startProductionSession(token, job.id, {
        order_item_id: Number(itemId), printer_id: Number(printerId),
        operator_user_id: Number(operatorId), estimated_minutes: estimate ? Number(estimate) : undefined,
      });
      await refresh();
      onJobChange(await ordersApi.productionJob(token, job.order_id));
    } catch (e) { setError(e instanceof Error ? e.message : "Не удалось запустить печать"); }
    finally { setBusy(false); }
  }

  async function finish(sessionId: number) {
    if (!actualMinutes || !materialName.trim() || !grams) return;
    setBusy(true); setError("");
    try {
      await ordersApi.finishProductionSession(token, sessionId, {
        actual_minutes: Number(actualMinutes),
        produced_quantity: producedQuantity,
        materials: [{ material_name: materialName.trim(), consumed_grams: grams }],
      });
      await refresh(); setActualMinutes(""); setProducedQuantity("1"); setGrams("");
    } catch (e) { setError(e instanceof Error ? e.message : "Не удалось завершить печать"); }
    finally { setBusy(false); }
  }

  function updateQcDraft(sessionId: number, key: "accepted" | "rejected" | "note", value: string) {
    setQcDrafts((current) => ({
      ...current,
      [sessionId]: {
        accepted: current[sessionId]?.accepted ?? "0",
        rejected: current[sessionId]?.rejected ?? "0",
        note: current[sessionId]?.note ?? "",
        [key]: value,
      },
    }));
  }

  async function inspect(item: ProductionQualityControlItem) {
    const draft = qcDrafts[item.session_id] ?? {
      accepted: item.produced_quantity,
      rejected: "0",
      note: "",
    };
    if (currentUserId === null || currentUserId === item.operator_user_id) {
      setError("Контроль качества должен выполнить другой сотрудник");
      return;
    }
    setBusy(true); setError("");
    try {
      await ordersApi.inspectProductionSession(token, item.session_id, {
        accepted_quantity: draft.accepted,
        rejected_quantity: draft.rejected,
        note: draft.note.trim() || undefined,
      });
      await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : "Не удалось сохранить контроль качества"); }
    finally { setBusy(false); }
  }

  async function fail(sessionId: number) {
    if (!failureReason.trim()) return;
    if (grams.trim() && !materialName.trim()) {
      setError("Укажите материал для записанного расхода");
      return;
    }
    setBusy(true); setError("");
    try {
      await ordersApi.failProductionSession(token, sessionId, {
        failure_reason: failureReason.trim(),
        actual_minutes: actualMinutes ? Number(actualMinutes) : undefined,
        materials: grams.trim() ? [{ material_name: materialName.trim(), consumed_grams: grams }] : [],
      });
      await refresh(); setFailureReason(""); setActualMinutes(""); setGrams("");
    } catch (e) { setError(e instanceof Error ? e.message : "Не удалось сохранить неудачную сессию"); }
    finally { setBusy(false); }
  }

  return <section className="production-sessions-panel">
    <div className="production-job-heading"><h3 className="subheading">Печатные сессии</h3><span className="panel-tag">{sessions.length} ЗАПИСЕЙ</span></div>
    {error && <p className="message error" role="alert">{error}</p>}
    <div className="production-session-printers">
      <label className="field"><span>Добавить принтер</span><input value={printerName} onChange={(e) => setPrinterName(e.target.value)} placeholder="Название принтера" /></label>
      <button className="secondary-button" type="button" disabled={busy || !printerName.trim()} onClick={() => void addPrinter()}>Добавить</button>
    </div>
    {printers.length > 0 && <>
      <div className="production-session-start">
        <label className="field"><span>Позиция заказа</span><select value={itemId} onChange={(e) => setItemId(e.target.value)}>{items.map((item) => <option value={item.id} key={item.id}>{item.name_snapshot} · {item.quantity} {item.unit_snapshot}</option>)}</select></label>
        <label className="field"><span>Принтер</span><select value={printerId} onChange={(e) => setPrinterId(e.target.value)}>{printers.map((p) => <option value={p.id} key={p.id}>{p.name}</option>)}</select></label>
        <label className="field"><span>Оператор</span><select value={operatorId} onChange={(e) => setOperatorId(e.target.value)}>{employees.map((employee) => <option value={employee.id} key={employee.id}>{employee.display_name}</option>)}</select></label>
        <label className="field"><span>Оценка, мин</span><input type="number" min="1" value={estimate} onChange={(e) => setEstimate(e.target.value)} placeholder="Из слайсера" /></label>
      </div>
      <button className="secondary-button" type="button" disabled={busy || !itemId || !printerId || !operatorId || !["ready", "in_production"].includes(job.status)} onClick={() => void start()}>Запустить печать</button>
    </>}
    {sessions.map((session) => <div className="production-session-card" key={session.id}>
      <div className="production-session-title"><strong>{"Сессия #" + session.id}</strong><span>{session.status === "printing" ? "Печатается" : session.status === "completed" ? "Завершена" : "Неудачная"}</span></div>
      <p>Принтер: {printers.find((p) => p.id === session.printer_id)?.name ?? "#" + session.printer_id} · Оператор: {employees.find((p) => p.id === session.operator_user_id)?.display_name ?? "#" + session.operator_user_id}</p>
      <p>Начало: {new Date(session.started_at).toLocaleString("ru-RU")} · Оценка: {session.estimated_minutes ?? "не указана"} мин{session.actual_minutes ? " · Факт: " + session.actual_minutes + " мин" : ""}{session.produced_quantity ? " · Изготовлено: " + session.produced_quantity : ""}</p>
      {session.failure_reason && <p className="form-hint">Причина: {session.failure_reason}</p>}
      {session.status === "printing" && <div className="production-session-finish">
        <label className="field"><span>Фактическое время, мин</span><input type="number" min="1" value={actualMinutes} onChange={(e) => setActualMinutes(e.target.value)} /></label>
        <label className="field"><span>Годных изделий</span><input type="number" min="0.001" step="0.001" value={producedQuantity} onChange={(e) => setProducedQuantity(e.target.value)} /></label>
        <label className="field"><span>Материал</span><input value={materialName} onChange={(e) => setMaterialName(e.target.value)} /></label>
        <label className="field"><span>Расход, г</span><input type="number" min="0.001" step="0.001" value={grams} onChange={(e) => setGrams(e.target.value)} /></label>
        <button className="secondary-button" type="button" disabled={busy || !actualMinutes || !producedQuantity || !grams} onClick={() => void finish(session.id)}>Завершить</button>
        <label className="field"><span>Причина неудачи</span><input value={failureReason} onChange={(e) => setFailureReason(e.target.value)} placeholder="Например, отрыв детали" /></label>
        <button className="text-button" type="button" disabled={busy || !failureReason.trim()} onClick={() => void fail(session.id)}>Отметить неудачной</button>
      </div>}
    </div>)}
    <section className="production-quality-control">
      <div className="production-job-heading"><h3 className="subheading">Контроль качества</h3><span className="panel-tag">{qualityItems.filter((item) => item.controller_user_id === null).length} ОЖИДАЮТ</span></div>
      {qualityItems.length === 0 && <p className="form-hint">Завершённые печатные сессии появятся здесь для отдельной проверки.</p>}
      {qualityItems.map((item) => {
        const draft = qcDrafts[item.session_id] ?? { accepted: item.produced_quantity, rejected: "0", note: "" };
        const inspected = item.controller_user_id !== null;
        return <div className="production-session-card" key={item.session_id}>
          <div className="production-session-title"><strong>{item.product_name} · Сессия #{item.session_id}</strong><span>{inspected ? "Проверена" : "Ожидает проверки"}</span></div>
          <p>Изготовлено: {item.produced_quantity} · Оператор: {employees.find((employee) => employee.id === item.operator_user_id)?.display_name ?? "#" + item.operator_user_id}</p>
          {inspected ? <>
            <p>Годных: {item.accepted_quantity} · Брак: {item.rejected_quantity}</p>
            <p>Контролёр: {employees.find((employee) => employee.id === item.controller_user_id)?.display_name ?? "#" + item.controller_user_id}{item.inspected_at ? " · " + new Date(item.inspected_at).toLocaleString("ru-RU") : ""}</p>
            {item.note && <p className="form-hint">Комментарий: {item.note}</p>}
          </> : <>
            <div className="production-session-finish">
              <label className="field"><span>Принято, шт.</span><input type="number" min="0" step="0.001" value={draft.accepted} onChange={(e) => updateQcDraft(item.session_id, "accepted", e.target.value)} /></label>
              <label className="field"><span>Брак, шт.</span><input type="number" min="0" step="0.001" value={draft.rejected} onChange={(e) => updateQcDraft(item.session_id, "rejected", e.target.value)} /></label>
              <label className="field"><span>Комментарий</span><input value={draft.note} onChange={(e) => updateQcDraft(item.session_id, "note", e.target.value)} placeholder="Необязательно" /></label>
              {currentUserId === item.operator_user_id && <p className="form-hint">Вы оператор этой сессии. Проверку должен выполнить другой сотрудник.</p>}
              <button className="secondary-button" type="button" disabled={busy || currentUserId === null || currentUserId === item.operator_user_id || !draft.accepted || !draft.rejected || Number(draft.accepted) < 0 || Number(draft.rejected) < 0 || Number(draft.accepted) + Number(draft.rejected) !== Number(item.produced_quantity)} onClick={() => void inspect(item)}>Сохранить результат проверки</button>
            </div>
          </>}
        </div>;
      })}
    </section>
    {printers.length === 0 && <p className="form-hint">Добавьте принтер, чтобы регистрировать печатные сессии.</p>}
    <p className="form-hint">Фактический расход сохраняется в сессии. Складское списание подключим через модуль C.</p>
  </section>;
}
