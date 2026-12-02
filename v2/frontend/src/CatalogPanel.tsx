import { FormEvent, useEffect, useState } from "react";
import { moduleAApi, type CatalogCategory, type CatalogCustomer, type CatalogProduct } from "./api";

export default function CatalogPanel(props: { token: string; onCustomersChanged: () => Promise<void>; onProductsChanged: () => Promise<void> }) {
  const [customers, setCustomers] = useState<CatalogCustomer[]>([]);
  const [categories, setCategories] = useState<CatalogCategory[]>([]);
  const [products, setProducts] = useState<CatalogProduct[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function reload() {
    setLoading(true);
    setError("");
    try {
      const [customerRows, categoryRows, productRows] = await Promise.all([
        moduleAApi.customers(props.token),
        moduleAApi.categories(props.token),
        moduleAApi.products(props.token),
      ]);
      setCustomers(customerRows);
      setCategories(categoryRows);
      setProducts(productRows);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось загрузить каталог");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void reload(); }, [props.token]);

  async function submit(event: FormEvent<HTMLFormElement>, kind: "customer" | "category" | "product") {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setSaving(true);
    setError("");
    setNotice("");
    try {
      if (kind === "customer") {
        await moduleAApi.createCustomer(props.token, {
          name: String(data.get("customer_name") ?? "").trim(),
          phone: String(data.get("customer_phone") ?? "").trim() || null,
          email: String(data.get("customer_email") ?? "").trim() || null,
        });
        await props.onCustomersChanged();
        setNotice("Клиент добавлен.");
      } else if (kind === "category") {
        await moduleAApi.createCategory(props.token, {
          name: String(data.get("category_name") ?? "").trim(),
          description: String(data.get("category_description") ?? "").trim() || null,
        });
        setNotice("Категория добавлена.");
      } else {
        const categoryValue = String(data.get("product_category_id") ?? "");
        await moduleAApi.createProduct(props.token, {
          sku: String(data.get("product_sku") ?? "").trim(),
          name: String(data.get("product_name") ?? "").trim(),
          category_id: categoryValue ? Number(categoryValue) : null,
          unit: String(data.get("product_unit") ?? "шт").trim() || "шт",
          description: String(data.get("product_description") ?? "").trim() || null,
          calculation_details: {},
        });
        await props.onProductsChanged();
        setNotice("Товар добавлен.");
      }
      form.reset();
      await reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось сохранить запись");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="panel catalog-panel">
      <div className="panel-heading">
        <div><p className="eyebrow">МОДУЛЬ 01</p><h2>Каталог и клиенты</h2></div>
        <span className="panel-tag">{products.length} ТОВАРОВ</span>
      </div>
      {notice && <div className="message success" role="status">{notice}</div>}
      {error && <div className="message error" role="alert">{error}</div>}
      <div className="catalog-columns">
        <section className="catalog-section">
          <h3>Клиенты <span>{customers.length}</span></h3>
          <form className="catalog-form" onSubmit={(event) => void submit(event, "customer")}>
            <label className="field"><span>Имя / организация</span><input name="customer_name" placeholder="Имя клиента" required /></label>
            <label className="field"><span>Телефон</span><input name="customer_phone" placeholder="+7..." /></label>
            <label className="field"><span>Email</span><input name="customer_email" type="email" placeholder="mail@example.com" /></label>
            <button className="primary-button" type="submit" disabled={saving}>Добавить клиента</button>
          </form>
          <div className="catalog-list">
            {customers.map((item) => <div className="catalog-row" key={item.id}><strong>{item.name}</strong><small>{[item.phone, item.email].filter(Boolean).join(" · ") || "Контакты не указаны"}</small></div>)}
            {!customers.length && <p className="form-hint">Клиентов пока нет.</p>}
          </div>
        </section>
        <section className="catalog-section">
          <h3>Категории <span>{categories.length}</span></h3>
          <form className="catalog-form" onSubmit={(event) => void submit(event, "category")}>
            <label className="field"><span>Название</span><input name="category_name" placeholder="Например, Брелоки" required /></label>
            <label className="field"><span>Описание</span><input name="category_description" placeholder="Необязательно" /></label>
            <button className="primary-button" type="submit" disabled={saving}>Добавить категорию</button>
          </form>
          <div className="catalog-list">
            {categories.map((item) => <div className="catalog-row" key={item.id}><strong>{item.name}</strong><small>{item.description || (item.is_active ? "Активна" : "Неактивна")}</small></div>)}
            {!categories.length && <p className="form-hint">Категорий пока нет.</p>}
          </div>
        </section>
        <section className="catalog-section catalog-products">
          <h3>Товары <span>{products.length}</span></h3>
          <form className="catalog-form" onSubmit={(event) => void submit(event, "product")}>
            <label className="field"><span>Артикул (SKU)</span><input name="product_sku" placeholder="K3D-001" required /></label>
            <label className="field"><span>Название товара</span><input name="product_name" placeholder="Название изделия" required /></label>
            <label className="field"><span>Категория</span><select name="product_category_id" defaultValue=""><option value="">Без категории</option>{categories.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>
            <label className="field"><span>Единица</span><input name="product_unit" defaultValue="шт" /></label>
            <label className="field"><span>Описание</span><input name="product_description" placeholder="Необязательно" /></label>
            <button className="primary-button" type="submit" disabled={saving}>Добавить товар</button>
          </form>
          <div className="catalog-list">
            {products.map((item) => <div className="catalog-row catalog-product-row" key={item.id}><strong>{item.name}</strong><small>{item.sku} · {categories.find((category) => category.id === item.category_id)?.name ?? "Без категории"} · {item.unit}</small></div>)}
            {!products.length && <p className="form-hint">Товаров пока нет.</p>}
          </div>
        </section>
      </div>
      <div className="catalog-footer"><span>{loading ? "Обновление данных…" : "Данные загружены из PostgreSQL через API"}</span><button className="secondary-button" type="button" onClick={() => void reload()} disabled={loading}>Обновить</button></div>
    </section>
  );
}
