import { useEffect, useState } from "react";
import {
  advanceOrderApi,
  ApiError,
  cancelOrderApi,
  CartResponse,
  fetchOrders,
  getOrderStreamUrl,
  OrderPreview,
  OrderSummary,
  placeOrder,
  previewOrder,
  removeCartItem,
  updateCartQuantity,
} from "../api";

interface CartPanelProps {
  token: string;
  cart: CartResponse;
  onRefreshCart: () => Promise<void>;
  onOpenProfile?: () => void;
  ordersRefreshKey?: number;
}

export function CartPanel({ token, cart, onRefreshCart, onOpenProfile, ordersRefreshKey = 0 }: CartPanelProps) {
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [confirmHighValue, setConfirmHighValue] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [orderResult, setOrderResult] = useState<string | null>(null);
  const [orders, setOrders] = useState<OrderSummary[]>([]);

  async function refreshOrders() {
    try {
      const list = await fetchOrders(token);
      setOrders(list);
    } catch {
      // ignore transient errors
    }
  }

  useEffect(() => {
    refreshOrders();
  }, [token, ordersRefreshKey]);

  const activeOrderId = orders.find((o) => o.status !== "DELIVERED" && o.status !== "CANCELLED")?.order_id;
  useEffect(() => {
    if (!activeOrderId) return;
    const es = new EventSource(getOrderStreamUrl(activeOrderId, token));
    es.onmessage = (evt) => {
      try {
        const data = JSON.parse(evt.data);
        setOrders((prev) =>
          prev.map((o) => (o.order_id === data.order_id ? { ...o, status: data.status } : o))
        );
      } catch {
        // ignore parse errors
      }
    };
    return () => es.close();
  }, [activeOrderId, token]);

  const cartSignature = JSON.stringify(
    cart.cart.map((i) => [i.dish_id, i.quantity, i.item_total])
  );

  useEffect(() => {
    setPreview(null);
    setConfirmHighValue(false);
    setError(null);
  }, [cartSignature]);

  async function handlePreview() {
    if (loading) return;
    setError(null);
    setOrderResult(null);
    setLoading(true);
    try {
      const p = await previewOrder(token);
      setPreview(p);
      setConfirmHighValue(false);
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Could not preview order";
      setError(msg);
      if (err instanceof ApiError && err.status === 400 && /delivery address/i.test(msg)) {
        onOpenProfile?.();
      }
    } finally {
      setLoading(false);
    }
  }

  async function handlePlace() {
    if (!preview || loading) return;
    setError(null);
    setLoading(true);
    try {
      const placed = await placeOrder(token, preview.confirmation_id, confirmHighValue);
      setOrderResult(`Order ${placed.order_id.slice(0, 8)} placed (${placed.status})`);
      setPreview(null);
      await onRefreshCart();
      await refreshOrders();
    } catch (err) {
      if (err instanceof ApiError && err.status === 400 && /changed|preview/i.test(err.message)) {
        setPreview(null);
        setConfirmHighValue(false);
        setError("Your cart or prices changed. Please click Preview Order again.");
      } else {
        setError(err instanceof ApiError ? err.message : "Could not place order");
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleQuantity(dishId: string, nextQty: number) {
    if (loading) return;
    setError(null);
    setLoading(true);
    try {
      if (nextQty <= 0) {
        await removeCartItem(token, dishId);
      } else {
        await updateCartQuantity(token, dishId, nextQty);
      }
      await onRefreshCart();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update quantity");
    } finally {
      setLoading(false);
    }
  }

  async function handleRemove(dishId: string) {
    if (loading) return;
    setError(null);
    setLoading(true);
    try {
      await removeCartItem(token, dishId);
      await onRefreshCart();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not remove item");
    } finally {
      setLoading(false);
    }
  }

  return (
    <aside className="cart-panel" aria-label="Cart and order summary">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h2 style={{ margin: 0, fontSize: "1.05rem" }}>Your Cart</h2>
        <button type="button" className="btn-secondary" onClick={onRefreshCart}>
          Refresh
        </button>
      </div>

      {error && <div className="error-banner" role="alert">{error}</div>}
      {orderResult && (
        <div style={{ padding: 10, borderRadius: 8, background: "#ecfdf3", color: "var(--success)", fontSize: "0.88rem" }}>
          {orderResult}
        </div>
      )}

      {cart.cart.length === 0 ? (
        <p style={{ color: "var(--text-secondary)", fontSize: "0.9rem" }}>
          Your cart is empty. Ask Genie to add dishes.
        </p>
      ) : (
        <>
          <div>
            {cart.cart.map((item) => (
              <div key={item.dish_id} className="cart-item" style={{ alignItems: "center", gap: 6 }}>
                <span style={{ flex: 1 }}>{item.name}</span>
                <button
                  type="button"
                  className="btn-secondary"
                  aria-label={`Decrease ${item.name} quantity`}
                  onClick={() => handleQuantity(item.dish_id, item.quantity - 1)}
                  disabled={loading}
                  style={{ padding: "2px 7px", fontSize: "0.8rem" }}
                >
                  −
                </button>
                <span style={{ minWidth: 18, textAlign: "center" }}>{item.quantity}</span>
                <button
                  type="button"
                  className="btn-secondary"
                  aria-label={`Increase ${item.name} quantity`}
                  onClick={() => handleQuantity(item.dish_id, item.quantity + 1)}
                  disabled={loading || item.quantity >= 50}
                  style={{ padding: "2px 7px", fontSize: "0.8rem" }}
                >
                  +
                </button>
                <strong>₹{item.item_total}</strong>
                <button
                  type="button"
                  className="btn-secondary"
                  aria-label={`Remove ${item.name}`}
                  onClick={() => handleRemove(item.dish_id)}
                  disabled={loading}
                  style={{ padding: "2px 8px", fontSize: "0.8rem" }}
                >
                  ×
                </button>
              </div>
            ))}
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700 }}>
            <span>Total</span>
            <span>₹{cart.total_price}</span>
          </div>
          <button type="button" className="btn-primary" onClick={handlePreview} disabled={loading}>
            {loading ? "Loading..." : "Preview Order"}
          </button>
        </>
      )}

      {preview && (
        <div className="preview-box">
          <strong>Order Preview</strong>
          <span>Restaurant: {preview.restaurant_name}</span>
          <span>ETA: ~{preview.estimated_delivery_minutes} mins</span>
          <span>Total: ₹{preview.total_amount}</span>
          {preview.warnings.map((w, idx) => (
            <span key={idx} style={{ color: "var(--danger)" }}>⚠ {w}</span>
          ))}
          {preview.requires_extra_confirmation && (
            <label style={{ display: "flex", gap: 8, alignItems: "center", fontWeight: 600 }}>
              <input
                type="checkbox"
                checked={confirmHighValue}
                onChange={(e) => setConfirmHighValue(e.target.checked)}
              />
              Confirm high-value order (&gt; ₹2,000)
            </label>
          )}
          <button
            type="button"
            className="btn-primary"
            disabled={loading || (preview.requires_extra_confirmation && !confirmHighValue)}
            onClick={handlePlace}
          >
            Confirm &amp; Place Order
          </button>
        </div>
      )}

      <div style={{ marginTop: 12, borderTop: "1px solid var(--border)", paddingTop: 12 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <h3 style={{ margin: 0, fontSize: "0.95rem" }}>Recent Orders</h3>
          <button type="button" className="btn-secondary" onClick={refreshOrders} style={{ padding: "4px 8px", fontSize: "0.78rem" }}>
            Refresh
          </button>
        </div>
        {orders.length === 0 ? (
          <p style={{ color: "var(--text-secondary)", fontSize: "0.85rem", margin: 0 }}>No orders yet.</p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {orders.slice(0, 5).map((o) => (
              <div key={o.order_id} className="preview-box" style={{ gap: 4 }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <strong>#{o.order_id.slice(0, 8)}</strong>
                  <span>₹{o.total_amount}</span>
                </div>
                <span style={{ fontSize: "0.82rem", fontWeight: 600 }}>Status: {o.status}</span>
                <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
                  {o.status !== "DELIVERED" && o.status !== "CANCELLED" && (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => advanceOrderApi(token, o.order_id).then(refreshOrders)}
                      style={{ padding: "4px 8px", fontSize: "0.78rem" }}
                    >
                      Advance
                    </button>
                  )}
                  {["PLACED", "ACCEPTED", "PREPARING"].includes(o.status) && (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => cancelOrderApi(token, o.order_id).then(refreshOrders)}
                      style={{ padding: "4px 8px", fontSize: "0.78rem" }}
                    >
                      Cancel
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}
