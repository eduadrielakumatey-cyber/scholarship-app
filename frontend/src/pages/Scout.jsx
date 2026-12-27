// src/pages/Scout.jsx
//
// /scout -- "Apply with Scout": the whole process in five steps.
//
//   1. Goals   -- the profile (state, grade, GPA, major)
//   2. Files   -- upload a resume or paste activities; Scout builds a brag
//                 sheet and asks about what the files miss
//   3. Search  -- Scout ranks the scholarships you qualify for by how well
//                 your experiences fit, with a reason for each
//   4. Apply   -- Scout preps each application (checklist, what to attach,
//                 drafted answers) on its Apply page
//   5. Submit  -- you review and submit on the official site
//
// Each step opens once the one before it is done, so a new student always
// sees exactly one thing to do next.

import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Check, FileUp, Pencil, RefreshCw, Sparkles, Trash2, X } from "lucide-react";
import * as api from "../api/client.js";
import Guide from "../components/guide/Guide.jsx";
import { useAuth } from "../context/AuthContext.jsx";

const GRADE_LABELS = {
  9: "9th grade",
  10: "10th grade",
  11: "11th grade",
  12: "High school senior",
  college_1: "College freshman",
  college_2: "College sophomore",
  college_3: "College junior",
  college_4: "College senior",
  college_5plus: "5th year or grad student",
};

const CATEGORY_LABELS = {
  activity: "Activity",
  leadership: "Leadership",
  work: "Job",
  volunteer: "Volunteering",
  award: "Award",
  academic: "Academics",
  skill: "Skill",
  family: "Family",
  story: "Your story",
};

function money(card) {
  return card.amount_varies ? "Amount varies" : `$${Number(card.award_amount || 0).toLocaleString()}`;
}

function due(deadline) {
  if (!deadline) return "Rolling deadline";
  return `Due ${new Date(`${deadline}T00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" })}`;
}

function Step({ n, label, title, done, open, children }) {
  return (
    <section className={`scout-step ${done ? "is-done" : ""} ${open ? "" : "is-locked"}`} aria-labelledby={`scout-step-${n}`}>
      <span className="scout-step__tag">
        {done ? <Check size={13} strokeWidth={3} aria-hidden="true" /> : null} {n}/5 · {label}
      </span>
      <h2 id={`scout-step-${n}`} className="scout-step__title">{title}</h2>
      {open ? children : <p className="field-help">Finish the step above first.</p>}
    </section>
  );
}

// --- Step 1 -------------------------------------------------------------------------

function GoalsStep({ user }) {
  const done = Boolean(user?.profile_complete);
  const bits = [
    user?.state && `${user.state} student`,
    user?.grade_level && (GRADE_LABELS[user.grade_level] || user.grade_level),
    user?.gpa && `${user.gpa} GPA`,
    user?.major && `wants to study ${user.major}`,
  ].filter(Boolean);
  return (
    <Step n={1} label="Goals" title="Tell Scout what you want" done={done} open>
      {done ? (
        <>
          <ul className="scout-pills">
            {bits.map((b) => <li key={b}>{b}</li>)}
            {(user.schools || []).slice(0, 3).map((s) => <li key={s}>{s}</li>)}
          </ul>
          <Link to="/profile" className="text-link-button">Change your profile</Link>
        </>
      ) : (
        <>
          <p className="field-help">Your state, grade, GPA and major decide which scholarships you can win.</p>
          <Link to="/profile" className="primary-button">Fill in your profile</Link>
        </>
      )}
    </Step>
  );
}

// --- Step 2 -------------------------------------------------------------------------

function UploadForm({ onBuilt, hasSheet }) {
  const [file, setFile] = useState(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const inputRef = useRef(null);

  async function submit(e) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const sheet = file ? await api.buildBragFromFile(file, text) : await api.buildBragFromText(text);
      onBuilt(sheet);
      setFile(null);
      setText("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="scout-upload" onSubmit={submit}>
      <button type="button" className="scout-drop" onClick={() => inputRef.current?.click()}>
        <FileUp size={22} aria-hidden="true" />
        <span>
          <strong>{file ? file.name : "Upload your resume"}</strong>
          <span className="field-help">{file ? "Tap to pick a different file" : "PDF, Word or text file. A brag sheet or activities list works too."}</span>
        </span>
      </button>
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.docx,.txt,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain"
        hidden
        onChange={(e) => setFile(e.target.files?.[0] || null)}
      />
      <label htmlFor="scout-text" className="scout-upload__or">
        {file ? "Anything the file misses? (optional)" : "No resume? Just type what you do"}
      </label>
      <textarea
        id="scout-text"
        rows={5}
        maxLength={12000}
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Clubs, sports, jobs, volunteering, awards, family responsibilities, things you're proud of... Lists are fine."
      />
      <p className="field-help">
        Scout removes emails, phone numbers and links before reading it. Use only facts about you: Scout
        never makes anything up.
      </p>
      {error && <p className="error-text" role="alert">{error}</p>}
      <button className="primary-button" type="submit" disabled={busy || (!file && text.trim().length < 60)}>
        <Sparkles size={16} aria-hidden="true" />{" "}
        {busy ? "Scout is reading..." : hasSheet ? "Rebuild my brag sheet" : "Build my brag sheet"}
      </button>
      {!file && text.trim().length > 0 && text.trim().length < 60 && (
        <p className="field-help">Add a little more (a few lines) so Scout has something to work with.</p>
      )}
    </form>
  );
}

function ItemEditor({ item, onSave, onCancel }) {
  const [draft, setDraft] = useState(item);
  return (
    <div className="scout-item scout-item--editing">
      <select value={draft.category} onChange={(e) => setDraft({ ...draft, category: e.target.value })} aria-label="Type">
        {Object.entries(CATEGORY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select>
      <input value={draft.title} maxLength={120} onChange={(e) => setDraft({ ...draft, title: e.target.value })} aria-label="Title" />
      <textarea rows={2} value={draft.detail} maxLength={500} onChange={(e) => setDraft({ ...draft, detail: e.target.value })} aria-label="Details" />
      <div className="scout-item__actions">
        <button type="button" className="primary-button" disabled={!draft.title.trim()} onClick={() => onSave(draft)}>Save</button>
        <button type="button" className="secondary-button" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}

// Scout's follow-up questions, one at a time so they never look like a wall
// of homework. Every one can be skipped. Moving on saves in the background.
function QuestionSteps({ questions, onSave }) {
  const total = questions.length;
  const [answers, setAnswers] = useState(() => Object.fromEntries(questions.map((q) => [q.question, q.answer || ""])));
  const [at, setAt] = useState(() => {
    const first = questions.findIndex((q) => !q.answer);
    return first < 0 ? total : first; // total = the summary
  });
  const [fixing, setFixing] = useState(false); // opened from the summary: go back there after
  const [failed, setFailed] = useState(false);
  const inputRef = useRef(null);
  const moved = useRef(false);
  const sent = useRef(JSON.stringify(answers));
  const queue = useRef(Promise.resolve());

  useEffect(() => {
    if (moved.current) inputRef.current?.focus();
  }, [at]);

  // Saves run one after another, so an older one can't overwrite a newer one.
  function commit() {
    const snapshot = JSON.stringify(answers);
    if (snapshot === sent.current) return;
    sent.current = snapshot;
    const body = questions.map((q) => ({ ...q, answer: (answers[q.question] || "").trim() }));
    queue.current = queue.current.then(async () => {
      const ok = await onSave(body);
      if (!ok) sent.current = null;
      setFailed(!ok);
    });
  }

  function go(index) {
    commit();
    moved.current = true;
    setFixing(false);
    setAt(index);
  }

  function next() {
    const following = questions.findIndex((q, i) => i > at && !(answers[q.question] || "").trim());
    go(fixing || following < 0 ? total : following);
  }

  const answered = questions.filter((q) => (answers[q.question] || "").trim()).length;
  const retry = failed && (
    <button type="button" className="text-link-button" onClick={commit}>Your answers didn't save. Try again</button>
  );

  if (at >= total) {
    return (
      <div className="scout-questions">
        <h3>{answered === total ? "Scout knows your story" : `You answered ${answered} of ${total} questions`}</h3>
        <p className="field-help">Scout uses these in your drafts. You can change them or answer more anytime.</p>
        <details>
          <summary>See my answers</summary>
          <ul className="scout-questions__list">
            {questions.map((q, i) => (
              <li key={q.question}>
                <span>{q.question}</span>
                <button type="button" className="text-link-button" aria-label={`${(answers[q.question] || "").trim() ? "Edit" : "Answer"}: ${q.question}`}
                  onClick={() => { go(i); setFixing(true); }}>
                  {(answers[q.question] || "").trim() ? "Edit" : "Answer"}
                </button>
              </li>
            ))}
          </ul>
        </details>
        {retry}
      </div>
    );
  }

  const q = questions[at];
  const text = answers[q.question] || "";
  return (
    <div className="scout-questions">
      <h3>Help Scout know you better <span className="scout-questions__why">(optional)</span></h3>
      <div className="scout-questions__progress" aria-hidden="true">
        <span style={{ width: `${((at + 1) / total) * 100}%` }} />
      </div>
      <div className="field-group">
        <label htmlFor="scout-q">
          <span className="scout-questions__count">Question {at + 1} of {total}</span>
          {q.question}
        </label>
        <textarea id="scout-q" ref={inputRef} rows={3} maxLength={1500} value={text} placeholder="A sentence or two is plenty."
          onChange={(e) => setAnswers({ ...answers, [q.question]: e.target.value })} />
        {q.why && <p className="field-help">Helps with: {q.why}</p>}
      </div>
      <div className="scout-questions__actions">
        <button type="button" className={text.trim() ? "primary-button" : "secondary-button"} onClick={next}>
          {text.trim() ? "Save" : "Skip"}
        </button>
        {at > 0 && !fixing && (
          <button type="button" className="text-link-button" onClick={() => go(at - 1)}>Back</button>
        )}
      </div>
      {retry}
    </div>
  );
}

function BragSheet({ sheet, onChange }) {
  const [editing, setEditing] = useState(null); // index, or "new"
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  async function save(fields) {
    setError(null);
    setSaving(true);
    try {
      onChange(await api.updateBrag(fields));
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setSaving(false);
    }
  }

  async function saveItem(index, item) {
    const items = [...sheet.items];
    if (index === "new") items.push(item);
    else items[index] = item;
    if (await save({ items })) setEditing(null);
  }

  return (
    <div className="scout-sheet">
      {sheet.headline && <p className="scout-sheet__headline">“{sheet.headline}”</p>}
      <ul className="scout-items">
        {sheet.items.map((item, i) =>
          editing === i ? (
            <li key={i}><ItemEditor item={item} onSave={(it) => saveItem(i, it)} onCancel={() => setEditing(null)} /></li>
          ) : (
            <li key={i} className="scout-item">
              <span className={`scout-item__cat scout-item__cat--${item.category}`}>{CATEGORY_LABELS[item.category] || "Activity"}</span>
              <strong>{item.title}</strong>
              {item.detail && <span className="scout-item__detail">{item.detail}</span>}
              <span className="scout-item__tools">
                <button type="button" aria-label={`Edit ${item.title}`} onClick={() => setEditing(i)}><Pencil size={15} /></button>
                <button type="button" aria-label={`Remove ${item.title}`} disabled={saving}
                  onClick={() => save({ items: sheet.items.filter((_, j) => j !== i) })}><Trash2 size={15} /></button>
              </span>
            </li>
          )
        )}
        {editing === "new" ? (
          <li><ItemEditor item={{ category: "activity", title: "", detail: "" }} onSave={(it) => saveItem("new", it)} onCancel={() => setEditing(null)} /></li>
        ) : (
          <li>
            <button type="button" className="chip chip--add" onClick={() => setEditing("new")}>+ Add something</button>
          </li>
        )}
      </ul>

      {sheet.questions?.length > 0 && (
        <QuestionSteps questions={sheet.questions} onSave={(questions) => save({ questions })} />
      )}
      {error && <p className="error-text" role="alert">{error}</p>}
    </div>
  );
}

function FilesStep({ user, sheet, setSheet }) {
  const [rebuilding, setRebuilding] = useState(false);
  const done = Boolean(sheet?.items?.length);
  return (
    <Step n={2} label="Files" title="Give Scout your stuff" done={done} open={Boolean(user?.profile_complete)}>
      {done && !rebuilding ? (
        <>
          <BragSheet sheet={sheet} onChange={setSheet} />
          <button type="button" className="text-link-button" onClick={() => setRebuilding(true)}>
            Upload a newer resume
          </button>
        </>
      ) : (
        <>
          <p className="field-help">
            Scout reads your resume or notes and pulls out everything a scholarship committee cares about,
            then asks about what's missing.
          </p>
          <UploadForm hasSheet={done} onBuilt={(s) => { setSheet(s); setRebuilding(false); }} />
          {rebuilding && (
            <button type="button" className="text-link-button" onClick={() => setRebuilding(false)}>
              <X size={14} aria-hidden="true" /> Keep my current brag sheet
            </button>
          )}
        </>
      )}
    </Step>
  );
}

// --- Step 3 -------------------------------------------------------------------------

function MatchCard({ card }) {
  const navigate = useNavigate();
  // Open the application right away; its page builds the kit and shows progress.
  const prep = () => navigate(`/apply/${card.id}`, { state: { prep: true } });

  return (
    <li className="scout-match">
      <div className="scout-match__top">
        <strong className="scout-match__title">{card.title}</strong>
        <span className="scout-match__amount">{money(card)}</span>
      </div>
      <span className="scout-match__meta">{card.organization} · {due(card.deadline)}{card.essay_required ? " · Essay" : ""}</span>
      <p className="scout-match__why"><Sparkles size={14} aria-hidden="true" /> {card.fit_reason}</p>
      <div className="scout-match__actions">
        <button type="button" className="primary-button" onClick={prep}>
          Prep my application
        </button>
        <Link to={`/scholarship/${card.id}`} className="secondary-button">Details</Link>
      </div>
    </li>
  );
}

function SearchStep({ sheet, enabled }) {
  const ready = Boolean(sheet?.items?.length);
  const [state, setState] = useState({ loading: false, results: null, error: null, considered: 0 });

  async function load(refresh = false) {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const data = await api.getScoutMatches(refresh);
      setState({ loading: false, results: data.results, considered: data.considered, error: null });
    } catch (err) {
      setState((s) => ({ ...s, loading: false, error: err.message }));
    }
  }

  // Show Scout's saved picks, if any (free). A changed brag sheet clears
  // them on the server, so this also resets the list after an edit.
  useEffect(() => {
    setState({ loading: false, results: null, error: null, considered: 0 });
    if (!ready) return undefined;
    let live = true;
    api.getCachedScoutMatches()
      .then((d) => live && d.results && setState({ loading: false, results: d.results, considered: d.considered, error: null }))
      .catch(() => {});
    return () => { live = false; };
  }, [sheet?.updated_at, ready]);

  // The Apply page carries the text editor; have it ready before "Prep" is tapped.
  const hasPicks = Boolean(state.results?.length);
  useEffect(() => {
    if (hasPicks) import("./Apply.jsx").catch(() => {});
  }, [hasPicks]);

  return (
    <Step n={3} label="Search" title="Scout finds your best fits" done={Boolean(state.results?.length)} open={ready}>
      {!enabled && <p className="field-help">Scout's AI isn't turned on yet. You can still browse on Discover.</p>}
      {enabled && state.results === null && (
        <>
          <p className="field-help">
            Out of every scholarship you qualify for, Scout picks the ones your experiences make you a strong
            applicant for, and tells you why.
          </p>
          <button type="button" className="primary-button" onClick={() => load(false)} disabled={state.loading}>
            <Sparkles size={16} aria-hidden="true" /> {state.loading ? "Scout is searching..." : "Find my best fits"}
          </button>
        </>
      )}
      {state.results && state.results.length === 0 && (
        <p className="field-help">
          Scout didn't find strong fits in what's open for you right now. Add more to your brag sheet, or{" "}
          <Link to="/">browse everything you qualify for</Link>.
        </p>
      )}
      {state.results?.length > 0 && (
        <>
          <p className="field-help">
            Scout's top {state.results.length} out of the {state.considered} best-ranked scholarships you qualify for.
          </p>
          <ul className="scout-matches">
            {state.results.map((card) => <MatchCard key={card.id} card={card} />)}
          </ul>
          <div className="scout-row">
            <button type="button" className="text-link-button" onClick={() => load(true)} disabled={state.loading}>
              <RefreshCw size={14} aria-hidden="true" /> {state.loading ? "Searching..." : "Search again"}
            </button>
            <Link to="/" className="text-link-button">Browse everything you qualify for</Link>
          </div>
        </>
      )}
      {state.error && <p className="error-text" role="alert">{state.error}</p>}
    </Step>
  );
}

// --- Steps 4 and 5 ------------------------------------------------------------------

function ApplyStep({ kits, ready }) {
  return (
    <Step n={4} label="Apply" title="Scout preps each application" done={kits.length > 0} open={ready}>
      <p className="field-help">
        For each one, Scout reviews the requirements, makes your checklist, lists what to attach, and drafts
        your answers from your brag sheet. When it needs something only you know, it asks.
      </p>
      {kits.length > 0 ? (
        <ul className="scout-kits">
          {kits.map((k) => (
            <li key={k.scholarship_id}>
              <Link to={`/apply/${k.scholarship_id}`}>
                <strong>{k.title}</strong>
                <span>{k.organization} · {due(k.deadline)}</span>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="field-help">Tap “Prep my application” on any of your best fits to start.</p>
      )}
    </Step>
  );
}

function SubmitStep({ ready }) {
  return (
    <Step n={5} label="Submit" title="You review it, then hit submit" open={ready}>
      <p className="field-help">
        Read every answer and make it sound like you. Then open the official application, paste your answers
        in, upload what it asks for, and submit. Scout never submits for you: committees want it to come from
        you, and many disqualify applications sent by anyone else.
      </p>
    </Step>
  );
}

export default function Scout() {
  const { user } = useAuth();
  const [data, setData] = useState(api.peekScout);
  const [error, setError] = useState(null);

  // Show what's already in memory, then refresh it in the background.
  useEffect(() => {
    let live = true;
    api.loadScout()
      .then((d) => live && setData(d))
      .catch((err) => live && !api.peekScout() && setError(err.message));
    return () => { live = false; };
  }, []);

  function setSheet(sheet) {
    const next = { ...(api.peekScout() || data), sheet };
    api.cacheScout(next);
    setData(next);
  }
  const sheet = data?.sheet;
  const kits = data?.kits || [];

  let mood = "happy";
  let message = "Hi! I'll walk you through applying, one step at a time.";
  if (!user?.profile_complete) message = "First, tell me a bit about your goals.";
  else if (!data) { /* still loading: keep the greeting */ }
  else if (!sheet?.items?.length) { mood = "curious"; message = "Show me your resume, or just tell me what you do."; }
  else if (!kits.length) { mood = "excited"; message = "Nice brag sheet! Let's find where you'd shine."; }
  else { mood = "excited"; message = "Your applications are coming together. Keep going!"; }

  return (
    <div className="screen scout-page">
      <div className="scout-hero">
        <Guide mood={mood} message={message} size={64} />
      </div>
      <h1 className="page-title">Apply with Scout</h1>
      <p className="page-subtitle">
        Five steps from “where do I even start” to submitted. Scout does the digging and the first drafts; you
        stay in charge of every word.
      </p>
      {error && <p className="error-text" role="alert">{error}</p>}
      <div className="scout-steps">
        <GoalsStep user={user} />
        {!data && !error && (
          <Step n={2} label="Files" title="Give Scout your stuff" done={false} open>
            <p className="field-help" role="status">Getting your brag sheet...</p>
          </Step>
        )}
        {data && (
          <>
            <FilesStep user={user} sheet={sheet} setSheet={setSheet} />
            <SearchStep sheet={sheet} enabled={data.enabled} />
            <ApplyStep kits={kits} ready={Boolean(sheet?.items?.length)} />
            <SubmitStep ready={kits.length > 0} />
          </>
        )}
      </div>
    </div>
  );
}
