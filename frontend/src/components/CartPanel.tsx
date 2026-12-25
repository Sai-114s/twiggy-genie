import { useState } from "react";
import { ApiError, CartResponse, OrderPreview, placeOrder, previewOrder } from "../api";

interface CartPanelProps {
  token: string;
  cart: CartResponse;
  onRefreshCart: () => Promise<void>;
}

export function CartPanel({ token, cart, onRefreshCart }: CartPanelProps) {
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [confirmHighValue, setConfirmHighValue] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [orderResult, setOrderResult] = useState<string | null>(null);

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
      setError(err instanceof ApiError ? err.message : "Could not preview order");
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
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not place order");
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
              <div key={item.dish_id} className="cart-item">
                <span>{item.name} × {item.quantity}</span>
                <strong>₹{item.item_total}</strong>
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
    </aside>
  );
}
