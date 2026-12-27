// src/components/ScoutKit.jsx
//
// Scout's prep for one application, shown at the top of its Apply page:
// why you fit, a checklist (ticks are kept on this device), what to
// attach, and questions only you can answer. Drafted answers go straight
// into the application's questions below, so onBuilt tells the page to
// reload them.

import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { CheckSquare, Paperclip, RefreshCw, Sparkles, Square } from "lucide-react";
import * as api from "../api/client.js";

function useChecks(scholarshipId) {
  const key = `sm-kit-checks-${scholarshipId}`;
  const [checks, setChecks] = useState(() => {
    try {
      return JSON.parse(window.localStorage.getItem(key) || "{}");
    } catch {
      return {};
    }
  });
  function toggle(i) {
    const next = { ...checks, [i]: !checks[i] };
    setChecks(next);
    try {
      window.localStorage.setItem(key, JSON.stringify(next));
    } catch {
      // storage blocked: ticks last for this visit
    }
  }
  return [checks, toggle];
}

function MissingInfo({ questions, onSaved }) {
  const [answers, setAnswers] = useState(questions.map(() => ""));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const filled = answers.some((a) => a.trim());

  async function save() {
    setError(null);
    setBusy(true);
    try {
      await api.updateBrag({
        add_answers: questions.map((q, i) => ({ question: q, answer: answers[i] })).filter((a) => a.answer.trim()),
      });
      await onSaved();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  return (
    <div className="kit-missing">
      <h3>Scout needs to know</h3>
      {questions.map((q, i) => (
        <div className="field-group" key={q}>
          <label htmlFor={`kit-missing-${i}`}>{q}</label>
          <textarea id={`kit-missing-${i}`} rows={2} maxLength={1500} value={answers[i]}
            onChange={(e) => setAnswers(answers.map((a, j) => (j === i ? e.target.value : a)))} />
        </div>
      ))}
      <button type="button" className="secondary-button" disabled={busy || !filled} onClick={save}>
        {busy ? "Scout is updating your kit..." : "Save and update my kit"}
      </button>
      <p className="field-help">Your answers also go on your brag sheet, so every future kit can use them.</p>
      {error && <p className="error-text" role="alert">{error}</p>}
    </div>
  );
}

export default function ScoutKit({ scholarship, onBuilt }) {
  const location = useLocation();
  const navigate = useNavigate();
  // Set by "Prep my application" on the Scout page: build the kit on arrival.
  const autoPrep = Boolean(location.state?.prep);
  const [kit, setKit] = useState(undefined); // undefined = loading, null = none yet
  const [busy, setBusy] = useState(autoPrep);
  const [error, setError] = useState(null);
  const [checks, toggle] = useChecks(scholarship.id);

  useEffect(() => {
    // Used once: a page refresh shouldn't start (and pay for) another build.
    if (autoPrep) navigate(location.pathname, { replace: true, state: null });
    const running = api.pendingKit(scholarship.id);
    if (running) {
      finish(running);
      return undefined;
    }
    let live = true;
    api.getKit(scholarship.id)
      .then((d) => {
        if (!live) return;
        setKit(d.kit);
        if (autoPrep && !d.kit) build();
        else setBusy(false);
      })
      .catch(() => {
        if (!live) return;
        setKit(null);
        setBusy(false);
      });
    return () => { live = false; };
  }, [scholarship.id]);

  const build = () => finish(api.buildKit(scholarship.id));

  async function finish(building) {
    setError(null);
    setBusy(true);
    try {
      const d = await building;
      setKit(d.kit);
      onBuilt?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!kit && busy) {
    return (
      <div className="scout-kit scout-kit--empty" role="status">
        <Sparkles size={20} aria-hidden="true" />
        <div>
          <strong>Scout is prepping your application...</strong>
          <p className="field-help">
            Your checklist and drafted answers will show up here when they're ready. You can read the
            requirements below or start answering while you wait.
          </p>
        </div>
      </div>
    );
  }

  // Still undefined after a failed build: fall through and show the error.
  if (kit === undefined && !error) return null;

  if (!kit) {
    return (
      <div className="scout-kit scout-kit--empty">
        <Sparkles size={20} aria-hidden="true" />
        <div>
          <strong>Let Scout prep this application</strong>
          <p className="field-help">
            Scout reads the requirements, makes your checklist and drafts your answers from your brag sheet.
          </p>
          {error && (
            <p className="error-text" role="alert">
              {error} {/first/i.test(error) && <Link to="/scout">Go to Scout</Link>}
            </p>
          )}
          <button type="button" className="primary-button" onClick={build}>
            Prep it with Scout
          </button>
        </div>
      </div>
    );
  }

  const doneCount = kit.checklist.filter((_, i) => checks[i]).length;

  return (
    <div className="scout-kit">
      <div className="scout-kit__head">
        <Sparkles size={18} aria-hidden="true" />
        <strong>Scout's application kit</strong>
        <button type="button" className="text-link-button" onClick={build} disabled={busy}>
          <RefreshCw size={14} aria-hidden="true" /> {busy ? "Updating..." : "Update"}
        </button>
      </div>
      {kit.eligible === false && (
        <p className="apply-warning" role="note">Heads up: your profile doesn't match all of this one's requirements.</p>
      )}
      {kit.fit && <p className="scout-kit__fit">{kit.fit}</p>}

      <h3>Your checklist <span className="field-help">({doneCount} of {kit.checklist.length} done)</span></h3>
      <ul className="kit-checklist">
        {kit.checklist.map((item, i) => (
          <li key={i}>
            <button type="button" className={checks[i] ? "is-checked" : ""} aria-pressed={Boolean(checks[i])} onClick={() => toggle(i)}>
              {checks[i] ? <CheckSquare size={18} aria-hidden="true" /> : <Square size={18} aria-hidden="true" />}
              <span>{item}</span>
            </button>
          </li>
        ))}
      </ul>

      {kit.attachments?.length > 0 && (
        <>
          <h3>Have these ready</h3>
          <ul className="kit-attachments">
            {kit.attachments.map((a) => (
              <li key={a}><Paperclip size={14} aria-hidden="true" /> {a}</li>
            ))}
          </ul>
        </>
      )}

      {kit.drafted?.length > 0 && (
        <p className="scout-kit__drafted">
          Scout drafted {kit.drafted.length === 1 ? "an answer" : `${kit.drafted.length} answers`} below. Anything in
          [brackets] is a note for you to fill in. Read each one and make it sound like you before you submit.
        </p>
      )}

      {kit.missing?.length > 0 && <MissingInfo key={kit.updated_at} questions={kit.missing} onSaved={build} />}
      {error && <p className="error-text" role="alert">{error}</p>}
    </div>
  );
}
