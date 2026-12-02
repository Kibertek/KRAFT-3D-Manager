const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/$/, "");

export type User = {
  id: number;
  email: string;
  display_name: string;
  is_active: boolean;
  role_codes: string[];
};

export type Customer = { id: number; name: string; phone: string | null; email: string | null; is_active: boolean };
export type CatalogCustomer = Customer & { notes: string | null };
export type CatalogCategory = { id: number; parent_id: number | null; name: string; description: string | null; sort_order: number; is_active: boolean };
export type CatalogProduct = { id: number; sku: string; category_id: number | null; name: string; description: string | null; unit: string; calculation_details: Record<string, unknown>; is_active: boolean };


export type OrderItem = {
  id: number;
  order_id: number;
  product_id: number | null;
  sku_snapshot: string | null;
  name_snapshot: string;
  unit_snapshot: string;
  quantity: string;
  unit_price: string;
  line_total: string;
  created_at: string;
  updated_at: string;
};

export type Order = {
  id: number;
  order_number: string;
  customer_id: number | null;
  status: string;
  payment_status: string;
  total_amount: string;
  due_at: string | null;
  planned_production_end_at: string | null;
  notes: string | null;
  created_by: number | null;
  created_at: string;
  updated_at: string;
};

export type OrderDetail = Order & { items: OrderItem[] };
export type OrderItemDraftPayload = {
  item_id?: number;
  product_id?: number | null;
  sku_snapshot?: string | null;
  name_snapshot: string;
  unit_snapshot: string;
  quantity: string;
  unit_price: string;
};

export type ProductionEmployee = { id: number; display_name: string };
export type ProductionPrinter = { id: number; name: string; is_active: boolean; created_at: string };
export type ProductionSession = { id: number; production_batch_id: number; printer_id: number; operator_user_id: number; status: "printing" | "completed" | "failed"; estimated_minutes: number | null; actual_minutes: number | null; produced_quantity: string | null; started_at: string; ended_at: string | null; failure_reason: string | null };
export type ProductionQualityControlItem = { session_id: number; production_batch_id: number; product_name: string; produced_quantity: string; operator_user_id: number; accepted_quantity: string | null; rejected_quantity: string | null; controller_user_id: number | null; note: string | null; inspected_at: string | null; inspected: boolean };

export type ProductionResponsibleHistory = { id: number; production_job_id: number; previous_user_id: number | null; new_user_id: number | null; changed_by: number | null; reason: string | null; changed_at: string };

export type ProductionJob = {
  id: number;
  order_id: number;
  status: string;
  responsible_user_id: number | null;
  created_by: number | null;
  planned_start_at: string | null;
  planned_end_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
};

export type CustomerAdvance = { id: number; customer_id: number; original_amount: string; balance_amount: string; source_order_payment_id: number | null; note: string | null; created_by: number | null; created_at: string };

export type OrderPaymentSummary = {
  total_amount: string;
  applied_amount: string;
  amount_due: string;
  payment_status: string;
};

export type OrderPayment = {
  id: number;
  order_id: number;
  amount: string;
  refunded_amount: string;
  method: string;
  external_reference: string | null;
  note: string | null;
  received_by: number | null;
  created_at: string;
};

type TokenResponse = { access_token: string; token_type: string; expires_in: number };

async function request<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status})`);
  }
  return body as T;
}

export const authApi = {
  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  bootstrap: (payload: { bootstrap_token: string; email: string; password: string; display_name: string }) =>
    request<TokenResponse>("/auth/bootstrap-admin", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: (token: string) => request<User>("/auth/me", {}, token),
  listUsers: (token: string) => request<User[]>("/auth/users", {}, token),
  updateUserRole: (token: string, userId: number, roleCode: string) =>
    request<User>(`/auth/users/${userId}/role`, {
      method: "PUT",
      body: JSON.stringify({ role_code: roleCode }),
    }, token),
  createUser: (
    token: string,
    payload: { email: string; password: string; display_name: string; role_code: string },
  ) =>
    request<User>("/auth/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),
};


export const moduleAApi = {
  customers: (token: string) => request<CatalogCustomer[]>("/module-a/customers", {}, token),
  createCustomer: (token: string, payload: { name: string; phone?: string | null; email?: string | null }) => request<CatalogCustomer>("/module-a/customers", { method: "POST", body: JSON.stringify(payload) }, token),
  categories: (token: string) => request<CatalogCategory[]>("/module-a/categories", {}, token),
  createCategory: (token: string, payload: { name: string; description?: string | null }) => request<CatalogCategory>("/module-a/categories", { method: "POST", body: JSON.stringify(payload) }, token),
  products: (token: string) => request<CatalogProduct[]>("/module-a/products", {}, token),
  createProduct: (token: string, payload: { sku: string; name: string; category_id?: number | null; description?: string | null; unit: string; calculation_details: Record<string, unknown> }) => request<CatalogProduct>("/module-a/products", { method: "POST", body: JSON.stringify(payload) }, token),
};

export const ordersApi = {
  customers: (token: string) => request<Customer[]>("/module-b/customers", {}, token),
  productionEmployees: (token: string) => request<ProductionEmployee[]>("/production/employees", {}, token),
  printers: (token: string) => request<ProductionPrinter[]>("/production/printers", {}, token),
  createPrinter: (token: string, name: string) => request<ProductionPrinter>("/production/printers", { method: "POST", body: JSON.stringify({ name }) }, token),
  qualityControlQueue: (token: string, jobId: number) => request<ProductionQualityControlItem[]>(`/production/jobs/${jobId}/quality-control`, {}, token),
  inspectProductionSession: (token: string, sessionId: number, payload: { accepted_quantity: string; rejected_quantity: string; note?: string }) => request<ProductionQualityControlItem>(`/production/sessions/${sessionId}/quality-control`, { method: "POST", body: JSON.stringify(payload) }, token),
  productionSessions: (token: string, jobId: number) => request<ProductionSession[]>("/production/jobs/" + jobId + "/sessions", {}, token),
  startProductionSession: (token: string, jobId: number, payload: { order_item_id: number; printer_id: number; operator_user_id: number; estimated_minutes?: number }) => request<ProductionSession>("/production/jobs/" + jobId + "/sessions", { method: "POST", body: JSON.stringify(payload) }, token),
  finishProductionSession: (token: string, sessionId: number, payload: { actual_minutes: number; produced_quantity: string; materials: { material_name: string; consumed_grams: string }[] }) => request<ProductionSession>("/production/sessions/" + sessionId + "/finish", { method: "POST", body: JSON.stringify(payload) }, token),
  failProductionSession: (token: string, sessionId: number, payload: { failure_reason: string; actual_minutes?: number; materials?: { material_name: string; consumed_grams: string }[] }) => request<ProductionSession>(`/production/sessions/${sessionId}/fail`, { method: "POST", body: JSON.stringify(payload) }, token),
  productionJob: (token: string, orderId: number) =>
    request<ProductionJob>(`/production/orders/${orderId}/job`, {}, token),
  updateProductionJob: (token: string, jobId: number, payload: { status?: string; responsible_user_id?: number | null; reason?: string }) =>
    request<ProductionJob>(`/production/jobs/${jobId}`, { method: "PATCH", body: JSON.stringify(payload) }, token),
  productionResponsibleHistory: (token: string, jobId: number) =>
    request<ProductionResponsibleHistory[]>(`/production/jobs/${jobId}/responsible-history`, {}, token),
  createProductionJob: (token: string, orderId: number, payload: { notes?: string; responsible_user_id?: number | null }) =>
    request<ProductionJob>(`/production/orders/${orderId}/job`, {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),
  list: (token: string) => request<Order[]>("/module-b/orders?limit=100", {}, token),
  get: (token: string, orderId: number) => request<OrderDetail>(`/module-b/orders/${orderId}`, {}, token),
  replaceItems: (token: string, orderId: number, items: OrderItemDraftPayload[]) =>
    request<OrderDetail>(`/module-b/orders/${orderId}/items`, {
      method: "PUT",
      body: JSON.stringify({ items }),
    }, token),
  update: (token: string, orderId: number, payload: { customer_id: number | null; status: string; notes: string | null }) =>
    request<OrderDetail>(`/module-b/orders/${orderId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }, token),
  create: (token: string, payload: {
    order_number: string;
    customer_id?: number | null;
    status: "draft" | "new";
    notes?: string;
    items: { product_id?: number | null; sku_snapshot?: string | null; name_snapshot: string; quantity: string; unit_price: string; unit_snapshot: string }[];
  }) => request<OrderDetail>("/module-b/orders", {
    method: "POST",
    body: JSON.stringify(payload),
  }, token),
  paymentSummary: (token: string, orderId: number) => request<OrderPaymentSummary>(`/module-b/orders/${orderId}/payment-summary`, {}, token),
  payments: (token: string, orderId: number) =>
    request<OrderPayment[]>(`/module-b/orders/${orderId}/payments`, {}, token),
  addPayment: (token: string, orderId: number, payload: { amount: string; method: string; note?: string }) =>
    request<OrderPayment>(`/module-b/orders/${orderId}/payments`, {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),
  advances: (token: string, customerId: number) => request<CustomerAdvance[]>(`/module-b/customers/${customerId}/advances`, {}, token),
  refundPayment: (token: string, paymentId: number, payload: { amount: string; reason: string }) => request(`/module-b/payments/${paymentId}/refund`, { method: "POST", body: JSON.stringify(payload) }, token),
  allocateAdvance: (token: string, advanceId: number, payload: { order_id: number; amount: string }) => request(`/module-b/advances/${advanceId}/allocations`, { method: "POST", body: JSON.stringify(payload) }, token),
  refundAdvance: (token: string, advanceId: number, payload: { amount: string; reason: string }) => request(`/module-b/advances/${advanceId}/refund`, { method: "POST", body: JSON.stringify(payload) }, token),
};
