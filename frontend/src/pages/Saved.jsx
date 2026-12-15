// src/pages/Saved.jsx

import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import * as api from "../api/client.js";
import { awardLabel } from "../lib/money.js";
import {
  Bookmark,
  CircleCheck,
  CircleX,
  PencilLine,
  RefreshCw,
  Trophy,
} from "lucide-react";

// The five stages of an application pipeline.
// Order matters — they flow left to right like a progress track.
const STATUSES = [
  { key: "saved",       Icon: Bookmark,    label: "Saved"       },
  { key: "planning",    Icon: PencilLine,  label: "Planning"     },
  { key: "in_progress", Icon: RefreshCw,   label: "In Progress"  },
  { key: "submitted",   Icon: CircleCheck, label: "Submitted"    },
  { key: "won",         Icon: Trophy,      label: "Won!"         },
  { key: "declined",    Icon: CircleX,     label: "Didn't Win"   },
];

// Color accent for the active status button and tag. Same meanings as the
// app's accents -- amber deepening through the in-progress stages, orange
// for submitted, teal for a win, coral for a decline -- but in darker shades,
// because these sit on the white saved card and the bright accents fall
// well under the 4.5:1 text contrast minimum there.
const STATUS_COLORS = {
  saved:       "#a35f00",
  planning:    "#94560a",
  in_progress: "#854c08",
  submitted:   "#b3430a",
  won:         "#0f7a6d",
  declined:    "#a82d45",
};

function StatusTracker({ scholarshipId, current, onChange, onPickWon }) {
  const [updating, setUpdating] = useState(false);

  async function handleSelect(key) {
    if (key === current || updating) return;
    if (key === "won") {
      onPickWon();
      return;
    }
    setUpdating(true);
    try {
      await api.updateScholarshipStatus(scholarshipId, key);
      onChange(scholarshipId, key, null);
    } catch (err) {
      console.error("Failed to update status:", err.message);
    } finally {
      setUpdating(false);
    }
  }

  return (
    <div className="status-tracker">
      {STATUSES.map((s) => (
        <button
          key={s.key}
          className={`status-btn ${current === s.key ? "status-btn--active" : ""}`}
          style={current === s.key ? { borderColor: STATUS_COLORS[s.key], color: STATUS_COLORS[s.key] } : {}}
          onClick={() => handleSelect(s.key)}
          disabled={updating}
          title={s.label}
        >
          <span className="status-btn__emoji" aria-hidden="true">
            <s.Icon size={18} strokeWidth={2.4} />
          </span>
          <span className="status-btn__label">{s.label}</span>
        </button>
      ))}
    </div>
  );
}

export default function Saved() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const location = useLocation();

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const { results } = await api.getSaved();
      setItems(results);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [location]);

  function handleStatusChange(scholarshipId, newStatus, wonAmount) {
    setItems((current) =>
      current.map((item) =>
        item.id === scholarshipId ? { ...item, app_status: newStatus, won_amount: wonAmount } : item
      )
    );
  }

  async function handleRemove(id) {
    setItems((current) => current.filter((item) => item.id !== id));
    try {
      await api.unsaveScholarship(id);
    } catch (err) {
      console.error("Failed to remove:", err.message);
    }
  }

  // Group items by pipeline stage so users see their progress clearly
  const won = items.filter((i) => i.app_status === "won");
  const submitted = items.filter((i) => i.app_status === "submitted");
  const active = items.filter((i) => ["saved", "planning", "in_progress"].includes(i.app_status));
  const declined = items.filter((i) => i.app_status === "declined");

  const totalPotential = items
    .filter((i) => i.app_status !== "declined")
    .reduce((sum, i) => sum + (i.amount || 0), 0);

  // Only what the student typed in counts as won -- never the listed amount.
  const totalWon = won.reduce((sum, i) => sum + (i.won_amount || 0), 0);

  return (
    <div className="screen">
      <h1 className="page-title">Saved</h1>

      {/* Summary banner */}
      {!loading && items.length > 0 && (
        <div className="saved-summary">
          <div className="saved-summary__stat">
            <span className="saved-summary__value">{items.length}</span>
            <span className="saved-summary__label">scholarships</span>
          </div>
          <div className="saved-summary__divider" />
          <div className="saved-summary__stat">
            <span className="saved-summary__value">${totalPotential.toLocaleString()}</span>
            <span className="saved-summary__label">potential</span>
          </div>
          {totalWon > 0 && (
            <>
              <div className="saved-summary__divider" />
              <div className="saved-summary__stat">
                <span className="saved-summary__value saved-summary__value--won">
                  <Trophy size={18} strokeWidth={2.4} aria-hidden="true" /> $
                  {totalWon.toLocaleString()}
                </span>
                <span className="saved-summary__label">won!</span>
              </div>
            </>
          )}
        </div>
      )}

      {loading && <p className="page-subtitle">Loading...</p>}
      {error && <p className="error-text">{error}</p>}

      {!loading && !error && items.length === 0 && (
        <div className="empty-state">
          <p>Nothing saved yet. Swipe right on a scholarship in Discover to bookmark it here.</p>
        </div>
      )}

      {/* Active pipeline */}
      {active.length > 0 && (
        <section>
          <h2 className="saved-section-title">In your pipeline</h2>
          {active.map((item) => (
            <SavedCard
              key={item.id}
              item={item}
              onStatusChange={handleStatusChange}
              onRemove={handleRemove}
            />
          ))}
        </section>
      )}

      {/* Submitted */}
      {submitted.length > 0 && (
        <section>
          <h2 className="saved-section-title">Submitted</h2>
          {submitted.map((item) => (
            <SavedCard
              key={item.id}
              item={item}
              onStatusChange={handleStatusChange}
              onRemove={handleRemove}
            />
          ))}
        </section>
      )}

      {/* Won */}
      {won.length > 0 && (
        <section>
          <h2 className="saved-section-title">Won</h2>
          {won.map((item) => (
            <SavedCard
              key={item.id}
              item={item}
              onStatusChange={handleStatusChange}
              onRemove={handleRemove}
            />
          ))}
        </section>
      )}

      {/* Declined */}
      {declined.length > 0 && (
        <section>
          <h2 className="saved-section-title saved-section-title--muted">Didn't win</h2>
          {declined.map((item) => (
            <SavedCard
              key={item.id}
              item={item}
              onStatusChange={handleStatusChange}
              onRemove={handleRemove}
            />
          ))}
        </section>
      )}
    </div>
  );
}

// Asks how much they actually won. Prefilled with the listed amount when
// it's a fixed number, but the student confirms it -- that confirmed number
// is what counts toward "students reported winning".
function WinForm({ item, onSaved, onCancel }) {
  const [amount, setAmount] = useState(
    item.won_amount ?? (!item.amount_varies && item.amount ? String(item.amount) : "")
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  async function save(e) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const res = await api.updateScholarshipStatus(item.id, "won", { won_amount: amount });
      onSaved(item.id, "won", res.won_amount);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="win-form" onSubmit={save}>
      <label className="win-form__label" htmlFor={`win-${item.id}`}>
        <Trophy size={16} strokeWidth={2.4} aria-hidden="true" /> Congrats! How much did you win?
      </label>
      <div className="win-form__row">
        <span className="win-form__dollar" aria-hidden="true">$</span>
        <input
          id={`win-${item.id}`}
          className="win-form__input"
          inputMode="decimal"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          placeholder="1000"
          required
          autoFocus
        />
        <button className="primary-button win-form__save" disabled={saving}>
          {saving ? "Saving..." : "Save"}
        </button>
        <button type="button" className="win-form__cancel" onClick={onCancel}>
          Cancel
        </button>
      </div>
      <p className="win-form__note">Use the amount in your award letter. It's added to the total ScholarMatch students have won.</p>
      {error && <p className="error-text">{error}</p>}
    </form>
  );
}

function SavedCard({ item, onStatusChange, onRemove }) {
  const status = item.app_status || "saved";
  const statusMeta = STATUSES.find((s) => s.key === status);
  const [askWin, setAskWin] = useState(false);
  const [busy, setBusy] = useState(false);

  async function markDidntWin() {
    setBusy(true);
    try {
      await api.updateScholarshipStatus(item.id, "declined");
      onStatusChange(item.id, "declined", null);
    } catch (err) {
      console.error("Failed to update status:", err.message);
    } finally {
      setBusy(false);
    }
  }

  function savedWin(id, newStatus, amount) {
    setAskWin(false);
    onStatusChange(id, newStatus, amount);
  }

  // Deadline urgency comes straight from the backend's urgency
  // classification (urgent/critical/approaching/normal), the same
  // calculation used in Discover -- not recomputed locally, so the two
  // screens can never disagree about how urgent something is.
  const urgencyClass = item.urgency?.class;
  const daysLeft = item.urgency?.days_left;
  const isUrgent = urgencyClass === "urgent" || urgencyClass === "critical";
  const isOverdue = typeof daysLeft === "number" && daysLeft < 0;

  return (
    <div className="saved-card">
      {/* Top row: amount + status tag */}
      <div className="saved-card__top">
        <span className="saved-card__amount">{awardLabel(item)}</span>
        <span
          className="saved-card__status-tag"
          style={{ color: STATUS_COLORS[status] || STATUS_COLORS.saved }}
        >
          {statusMeta && <statusMeta.Icon size={14} strokeWidth={2.6} aria-hidden="true" />}{" "}
          {statusMeta?.label}
        </span>
      </div>

      <span className={`saved-card__deadline ${isUrgent ? "saved-card__deadline--urgent" : ""} ${isOverdue ? "saved-card__deadline--overdue" : ""}`}>
        {isOverdue
          ? "Deadline passed"
          : isUrgent
          ? `Due in ${daysLeft}d`
          : item.deadline
          ? `Due ${item.deadline}`
          : "Rolling deadline"}
      </span>

      {!item.eligible && (
        <p className="saved-card__ineligible">
          No longer eligible: {(item.ineligible_reasons || []).join("; ") || "profile no longer matches"}
        </p>
      )}

      {/* Title */}
      <h3 className="saved-card__title">
        <Link to={`/scholarship/${item.id}`}>{item.title}</Link>
      </h3>
      <p className="saved-card__org">{item.organization}</p>

      {/* Apply: in the app for ScholarMatch-posted ones, guided for the rest */}
      <Link to={`/apply/${item.id}`} className="card-more-info-link card-apply-link">
        {item.app_status === "submitted" ? "View application" : item.hosted ? "Apply in ScholarMatch" : "Apply"} →
      </Link>

      {/* Metrics -- only present when still eligible (see app/services/matching.py) */}
      {item.eligible && item.competitiveness && item.application_value && (
        <div className="saved-card__metrics">
          <span>{item.competitiveness.display}</span>
          <span>${item.application_value.dollars_per_hour_if_won}/hr</span>
          <span>${item.application_value.expected_value} EV</span>
        </div>
      )}

      {/* Deadline passed on something they sent in: ask how it went */}
      {status === "submitted" && isOverdue && !askWin && (
        <div className="did-you-win">
          <p className="did-you-win__q">Results may be out. Did you win?</p>
          <div className="did-you-win__btns">
            <button className="primary-button" onClick={() => setAskWin(true)} disabled={busy}>
              <Trophy size={16} strokeWidth={2.4} aria-hidden="true" /> I won
            </button>
            <button className="secondary-button" onClick={markDidntWin} disabled={busy}>
              Didn't win
            </button>
          </div>
          <p className="did-you-win__note">Haven't heard yet? Leave it as Submitted.</p>
        </div>
      )}

      {status === "won" && !askWin && (
        <p className="win-reported">
          {item.won_amount
            ? <>You won <strong>${Number(item.won_amount).toLocaleString()}</strong>. </>
            : <>Add how much you won so it counts. </>}
          <button className="win-reported__edit" onClick={() => setAskWin(true)}>
            {item.won_amount ? "Edit amount" : "Add amount"}
          </button>
        </p>
      )}

      {askWin && <WinForm item={item} onSaved={savedWin} onCancel={() => setAskWin(false)} />}

      {/* Application tracker */}
      <StatusTracker
        scholarshipId={item.id}
        current={status}
        onChange={onStatusChange}
        onPickWon={() => setAskWin(true)}
      />

      {/* Remove */}
      <button className="saved-card__remove" onClick={() => onRemove(item.id)}>
        Remove
      </button>
    </div>
  );
}
