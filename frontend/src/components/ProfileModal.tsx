import { FormEvent, useState } from "react";
import { ApiError, updateProfile, UserProfile } from "../api";

interface ProfileModalProps {
  token: string;
  profile: UserProfile;
  onUpdated: (profile: UserProfile) => void;
  onClose: () => void;
}

export function ProfileModal({ token, profile, onUpdated, onClose }: ProfileModalProps) {
  const [fullName, setFullName] = useState(profile.full_name || "");
  const [city, setCity] = useState(profile.city || "");
  const [address, setAddress] = useState(profile.delivery_address || "");
  const [diet, setDiet] = useState<string>(profile.dietary_preference || "");
  const [allergens, setAllergens] = useState((profile.allergens || []).join(", "));
  const [budget, setBudget] = useState(profile.default_budget ? String(profile.default_budget) : "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (saving) return;
    setError(null);
    setSaving(true);
    try {
      const payload: Partial<UserProfile> = {
        full_name: fullName.trim() || null,
        city: city.trim() || null,
        delivery_address: address.trim() || null,
        dietary_preference: (diet || null) as UserProfile["dietary_preference"],
        allergens: allergens
          .split(",")
          .map((a) => a.trim())
          .filter(Boolean),
        default_budget: budget.trim() ? Number(budget) : null,
      };
      const res = await updateProfile(token, payload);
      onUpdated(res.profile);
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save profile");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="User Profile"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(31, 26, 23, 0.4)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
        zIndex: 50,
      }}
    >
      <form className="auth-card" onSubmit={handleSubmit} style={{ maxWidth: 440 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
          <h2 style={{ margin: 0, fontSize: "1.2rem" }}>Your Profile</h2>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Close
          </button>
        </div>

        {error && <div className="error-banner" role="alert">{error}</div>}

        <div className="field">
          <label htmlFor="prof-name">Full Name</label>
          <input id="prof-name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
        </div>

        <div className="field">
          <label htmlFor="prof-city">Saved Profile City</label>
          <input id="prof-city" value={city} onChange={(e) => setCity(e.target.value)} placeholder="e.g. Bengaluru" />
        </div>

        <div className="field">
          <label htmlFor="prof-addr">Saved Delivery Address (not live GPS)</label>
          <input id="prof-addr" value={address} onChange={(e) => setAddress(e.target.value)} placeholder="e.g. 12 MG Road" />
        </div>

        <div className="field">
          <label htmlFor="prof-diet">Dietary Preference</label>
          <select
            id="prof-diet"
            value={diet}
            onChange={(e) => setDiet(e.target.value)}
            style={{ padding: "10px 12px", border: "1px solid var(--border)", borderRadius: 8, background: "var(--bg-surface)" }}
          >
            <option value="">Not specified</option>
            <option value="veg">Veg</option>
            <option value="eggetarian">Eggetarian</option>
            <option value="jain">Jain</option>
            <option value="nonveg">Non-Veg</option>
          </select>
        </div>

        <div className="field">
          <label htmlFor="prof-alg">Allergens (comma-separated)</label>
          <input id="prof-alg" value={allergens} onChange={(e) => setAllergens(e.target.value)} placeholder="e.g. peanut, gluten" />
        </div>

        <div className="field">
          <label htmlFor="prof-budget">Default Budget (₹)</label>
          <input id="prof-budget" type="number" min={1} value={budget} onChange={(e) => setBudget(e.target.value)} placeholder="e.g. 500" />
        </div>

        <button type="submit" className="btn-primary" disabled={saving} style={{ width: "100%" }}>
          {saving ? "Saving..." : "Save Profile"}
        </button>
      </form>
    </div>
  );
}
