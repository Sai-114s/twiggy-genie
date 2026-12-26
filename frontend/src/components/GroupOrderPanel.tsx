import { FormEvent, useEffect, useState } from "react";
import {
  addGroupOrderItemApi,
  ApiError,
  cancelGroupOrderApi,
  createGroupOrderApi,
  fetchGroupOrderApi,
  finalizeGroupOrderApi,
  GroupOrderDetail,
  joinGroupOrderApi,
  removeGroupOrderItemApi,
} from "../api";

interface GroupOrderPanelProps {
  token: string;
  initialShareToken?: string | null;
  onClose: () => void;
  onOrderPlaced: () => void;
}

export function GroupOrderPanel({ token, initialShareToken, onClose, onOrderPlaced }: GroupOrderPanelProps) {
  const [restaurantId, setRestaurantId] = useState("R007");
  const [groupId, setGroupId] = useState<string | null>(null);
  const [detail, setDetail] = useState<GroupOrderDetail | null>(null);
  const [dishId, setDishId] = useState("");
  const [qty, setQty] = useState(1);
  const [confirmHighValue, setConfirmHighValue] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  async function loadGroup(id: string) {
    const d = await fetchGroupOrderApi(token, id);
    setDetail(d);
  }

  useEffect(() => {
    if (!initialShareToken) return;
    setLoading(true);
    joinGroupOrderApi(token, initialShareToken)
      .then((res) => {
        setGroupId(res.group_order_id);
        return loadGroup(res.group_order_id);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to join group order"))
      .finally(() => setLoading(false));
  }, [initialShareToken, token]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (loading) return;
    setError(null);
    setLoading(true);
    try {
      const res = await createGroupOrderApi(token, restaurantId.trim());
      setGroupId(res.group_order_id);
      await loadGroup(res.group_order_id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create group order");
    } finally {
      setLoading(false);
    }
  }

  async function handleAddItem(e: FormEvent) {
    e.preventDefault();
    if (!groupId || !dishId.trim() || loading) return;
    setError(null);
    setLoading(true);
    try {
      await addGroupOrderItemApi(token, groupId, dishId.trim(), qty);
      setDishId("");
      await loadGroup(groupId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add dish");
    } finally {
      setLoading(false);
    }
  }

  const inviteUrl = detail ? `${window.location.origin}/?group=${detail.share_token}` : "";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Group Order"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(31, 26, 23, 0.45)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
        zIndex: 50,
      }}
    >
      <div className="auth-card" style={{ maxWidth: 520, maxHeight: "90vh", overflowY: "auto" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <h2 style={{ margin: 0, fontSize: "1.2rem" }}>Group Order</h2>
          <button type="button" className="btn-secondary" onClick={onClose}>Close</button>
        </div>

        {error && <div className="error-banner" role="alert">{error}</div>}

        {!detail ? (
          <form onSubmit={handleCreate}>
            <div className="field">
              <label htmlFor="grp-rest">Restaurant ID</label>
              <input id="grp-rest" value={restaurantId} onChange={(e) => setRestaurantId(e.target.value)} required />
            </div>
            <button type="submit" className="btn-primary" disabled={loading} style={{ width: "100%" }}>
              {loading ? "Creating..." : "Create Group Order"}
            </button>
          </form>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <div>
              <strong>{detail.restaurant_name}</strong> ({detail.status})
            </div>

            <div className="preview-box">
              <span style={{ fontSize: "0.8rem" }}>Shareable Invite Link:</span>
              <div style={{ display: "flex", gap: 6 }}>
                <input readOnly value={inviteUrl} style={{ flex: 1, fontSize: "0.8rem", padding: 6 }} />
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => {
                    navigator.clipboard?.writeText(inviteUrl);
                    setCopied(true);
                  }}
                >
                  {copied ? "Copied" : "Copy"}
                </button>
              </div>
            </div>

            <div>
              <strong>Participants ({detail.participants.length})</strong>
              {detail.participants.map((p) => (
                <div key={p.user_id} style={{ display: "flex", justifyContent: "space-between", fontSize: "0.88rem" }}>
                  <span>{p.name}</span>
                  <span>₹{p.subtotal}</span>
                </div>
              ))}
            </div>

            <div>
              <strong>Combined Cart (Total: ₹{detail.total_amount})</strong>
              {detail.items.map((it) => (
                <div key={`${it.dish_id}-${it.added_by}`} className="cart-item" style={{ alignItems: "center", gap: 6 }}>
                  <span style={{ flex: 1 }}>{it.dish_name} × {it.quantity} ({it.added_by})</span>
                  <strong>₹{it.subtotal}</strong>
                  {it.is_mine && detail.status === "OPEN" && (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => removeGroupOrderItemApi(token, detail.group_order_id, it.dish_id).then(() => loadGroup(detail.group_order_id))}
                      style={{ padding: "2px 6px", fontSize: "0.75rem" }}
                    >
                      ×
                    </button>
                  )}
                </div>
              ))}
            </div>

            {detail.status === "OPEN" && (
              <form onSubmit={handleAddItem} style={{ display: "flex", gap: 6 }}>
                <input
                  placeholder="Dish ID (e.g. D0151)"
                  value={dishId}
                  onChange={(e) => setDishId(e.target.value)}
                  style={{ flex: 1, padding: 8 }}
                />
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={qty}
                  onChange={(e) => setQty(Number(e.target.value))}
                  style={{ width: 64, padding: 8 }}
                />
                <button type="submit" className="btn-primary" disabled={loading}>Add</button>
              </form>
            )}

            {detail.is_creator && detail.status === "OPEN" && (
              <div style={{ display: "flex", flexDirection: "column", gap: 8, borderTop: "1px solid var(--border)", paddingTop: 10 }}>
                {detail.requires_extra_confirmation && (
                  <label style={{ display: "flex", gap: 8, alignItems: "center", fontWeight: 600 }}>
                    <input type="checkbox" checked={confirmHighValue} onChange={(e) => setConfirmHighValue(e.target.checked)} />
                    Confirm high-value group order (&gt; ₹2,000)
                  </label>
                )}
                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={loading || (detail.requires_extra_confirmation && !confirmHighValue)}
                    onClick={() =>
                      finalizeGroupOrderApi(token, detail.group_order_id, confirmHighValue)
                        .then(() => {
                          onOrderPlaced();
                          return loadGroup(detail.group_order_id);
                        })
                        .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to finalize"))
                    }
                    style={{ flex: 1 }}
                  >
                    Finalize &amp; Place Order
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => cancelGroupOrderApi(token, detail.group_order_id).then(() => loadGroup(detail.group_order_id))}
                  >
                    Cancel Group
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
