const BACKEND_URL = (import.meta.env.VITE_BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const GENIE_URL = (import.meta.env.VITE_GENIE_API_URL || "http://127.0.0.1:8001").replace(/\/$/, "");

export interface ToolCallTrace {
  name: string;
  args: Record<string, unknown>;
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  tool_calls: ToolCallTrace[];
}

export interface CartItem {
  dish_id: string;
  name: string;
  price: number;
  quantity: number;
  item_total: number;
}

export interface CartResponse {
  cart: CartItem[];
  total_price: number;
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  restaurant_name: string;
  delivery_address: string;
  estimated_delivery_minutes: number;
  total_amount: number;
  requires_extra_confirmation: boolean;
  warnings: string[];
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(url: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : `Request failed (${res.status})`;
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export function registerUser(email: string, password: string) {
  return requestJson<{ message: string }>(`${BACKEND_URL}/auth/register`, {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function loginUser(email: string, password: string) {
  return requestJson<{ access_token: string; token_type: string }>(`${BACKEND_URL}/auth/login`, {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function fetchMe(token: string) {
  return requestJson<{ id: string; email: string }>(`${BACKEND_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function fetchCart(token: string) {
  return requestJson<CartResponse>(`${BACKEND_URL}/cart`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function previewOrder(token: string) {
  return requestJson<OrderPreview>(`${BACKEND_URL}/orders/preview`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function placeOrder(token: string, confirmationId: string, confirmHighValue: boolean) {
  return requestJson<{ order_id: string; status: string; total_amount: number }>(
    `${BACKEND_URL}/orders/place`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({
        confirmation_id: confirmationId,
        confirm_high_value: confirmHighValue,
      }),
    }
  );
}

export function sendChat(token: string, message: string, sessionId?: string | null) {
  return requestJson<ChatResponse>(`${GENIE_URL}/chat`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      message,
      session_id: sessionId || undefined,
    }),
  });
}
