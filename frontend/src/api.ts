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

export interface UserProfile {
  id: string;
  email: string;
  full_name?: string | null;
  phone?: string | null;
  city?: string | null;
  delivery_address?: string | null;
  dietary_preference?: "veg" | "nonveg" | "jain" | "eggetarian" | null;
  allergens: string[];
  default_budget?: number | null;
}

export function fetchProfile(token: string) {
  return requestJson<UserProfile>(`${BACKEND_URL}/profile`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function updateProfile(token: string, data: Partial<UserProfile>) {
  return requestJson<{ message: string; profile: UserProfile }>(`${BACKEND_URL}/profile`, {
    method: "PUT",
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify(data),
  });
}

export function fetchCart(token: string) {
  return requestJson<CartResponse>(`${BACKEND_URL}/cart`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function updateCartQuantity(token: string, dishId: string, quantity: number) {
  return requestJson<{ message: string }>(`${BACKEND_URL}/cart/${encodeURIComponent(dishId)}`, {
    method: "PUT",
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify({ quantity }),
  });
}

export function removeCartItem(token: string, dishId: string) {
  return requestJson<{ message: string }>(`${BACKEND_URL}/cart/${encodeURIComponent(dishId)}`, {
    method: "DELETE",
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

export interface OrderSummary {
  order_id: string;
  restaurant_id: string;
  status: string;
  total_amount: number;
  created_at?: string | null;
  items_count: number;
}

export function fetchOrders(token: string) {
  return requestJson<OrderSummary[]>(`${BACKEND_URL}/orders`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function advanceOrderApi(token: string, orderId: string) {
  return requestJson<{ order_id: string; status: string }>(`${BACKEND_URL}/orders/${encodeURIComponent(orderId)}/advance`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function cancelOrderApi(token: string, orderId: string) {
  return requestJson<{ order_id: string; status: string }>(`${BACKEND_URL}/orders/${encodeURIComponent(orderId)}/cancel`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
}

export interface GroupOrderDetail {
  group_order_id: string;
  restaurant_id: string;
  restaurant_name: string;
  share_token: string;
  status: string;
  final_order_id?: string | null;
  is_creator: boolean;
  participants: { user_id: string; name: string; subtotal: number }[];
  items: {
    dish_id: string;
    dish_name: string;
    unit_price: number;
    quantity: number;
    subtotal: number;
    added_by: string;
    is_mine: boolean;
  }[];
  total_amount: number;
  requires_extra_confirmation: boolean;
}

export function createGroupOrderApi(token: string, restaurantId: string) {
  return requestJson<{ group_order_id: string; share_token: string; invite_path: string }>(
    `${BACKEND_URL}/group-orders`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ restaurant_id: restaurantId }),
    }
  );
}

export function joinGroupOrderApi(token: string, shareToken: string) {
  return requestJson<{ group_order_id: string; status: string }>(
    `${BACKEND_URL}/group-orders/join/${encodeURIComponent(shareToken)}`,
    { method: "POST", headers: { Authorization: `Bearer ${token}` } }
  );
}

export function fetchGroupOrderApi(token: string, groupId: string) {
  return requestJson<GroupOrderDetail>(`${BACKEND_URL}/group-orders/${encodeURIComponent(groupId)}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function addGroupOrderItemApi(token: string, groupId: string, dishId: string, quantity: number) {
  return requestJson<{ message: string }>(
    `${BACKEND_URL}/group-orders/${encodeURIComponent(groupId)}/items`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ dish_id: dishId, quantity }),
    }
  );
}

export function removeGroupOrderItemApi(token: string, groupId: string, dishId: string) {
  return requestJson<{ message: string }>(
    `${BACKEND_URL}/group-orders/${encodeURIComponent(groupId)}/items/${encodeURIComponent(dishId)}`,
    { method: "DELETE", headers: { Authorization: `Bearer ${token}` } }
  );
}

export function finalizeGroupOrderApi(token: string, groupId: string, confirmHighValue: boolean) {
  return requestJson<{ order_id: string; status: string; total_amount: number }>(
    `${BACKEND_URL}/group-orders/${encodeURIComponent(groupId)}/finalize`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ confirm_high_value: confirmHighValue }),
    }
  );
}

export function cancelGroupOrderApi(token: string, groupId: string) {
  return requestJson<{ group_order_id: string; status: string }>(
    `${BACKEND_URL}/group-orders/${encodeURIComponent(groupId)}/cancel`,
    { method: "POST", headers: { Authorization: `Bearer ${token}` } }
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

export async function sendChatStream(
  token: string,
  message: string,
  sessionId: string | null,
  onToolCall: (tc: ToolCallTrace) => void,
  onDelta: (text: string) => void
): Promise<string> {
  const res = await fetch(`${GENIE_URL}/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      message,
      session_id: sessionId || undefined,
    }),
  });
  if (!res.ok || !res.body) {
    const data = await res.json().catch(() => ({}));
    throw new ApiError(res.status, data.detail || `Request failed (${res.status})`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let finalSessionId = sessionId || "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const lines = buf.split("\n\n");
    buf = lines.pop() || "";
    for (const block of lines) {
      const dataLine = block.split("\n").find((l) => l.startsWith("data: "));
      if (!dataLine) continue;
      const evt = JSON.parse(dataLine.slice(6));
      if (evt.type === "tool_call") onToolCall(evt.tool_call);
      else if (evt.type === "delta") onDelta(evt.text);
      else if (evt.type === "done") finalSessionId = evt.session_id;
      else if (evt.type === "error") throw new ApiError(evt.status || 400, evt.detail);
    }
  }
  return finalSessionId;
}

export function getOrderStreamUrl(orderId: string, token: string): string {
  return `${BACKEND_URL}/orders/${encodeURIComponent(orderId)}/stream?token=${encodeURIComponent(token)}`;
}
