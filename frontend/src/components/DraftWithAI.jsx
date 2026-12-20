// src/components/DraftWithAI.jsx
//
// "Draft with AI" under an essay box. The student answers a few questions
// about themselves, then either:
//  - "Write my draft here": Claude Haiku writes it in the app (unlimited,
//    with a fair-use cap; only when the AI key is set on the server), or
//  - a free chat button: we copy a prompt built from their answers and the
//    scholarship's exact question and open their own AI chat (costs us nothing).
// Answers are kept on this device so the student can tweak them and try again.

import { useEffect, useState } from "react";
import { Check, Sparkles, Wand2 } from "lucide-react";
import * as api from "../api/client.js";
import { AI_CHATS, buildDraftPrompt } from "../lib/aiPrompt.js";
import { draftFieldsFor, isEssayQuestion } from "../lib/draftFields.js";
import { htmlToText } from "../lib/text.js";

let statusCache = null; // one status request per page load

const escapeHtml = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
// The editor stores HTML: one <p> per paragraph.
const toHtml = (text) =>
  text.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean).map((p) => `<p>${escapeHtml(p).replace(/\n/g, "<br>")}</p>`).join("");

const storeKey = (scholarshipId, questionKey) => `sm-draft-${scholarshipId}-${questionKey}`;

function load(key) {
  try {
    return JSON.parse(localStorage.getItem(key)) || {};
  } catch {
    return {};
  }
}

// library: the Essays page's "any scholarship" writer. The student pastes
// the prompt (and word limit) from any application, even one that isn't in
// ScholarMatch, and the panel starts open.
export default function DraftWithAI({ scholarshipId, questionKey, question, askPrompt, wordLimit, scholarship, current, onUseDraft, library = false, onPromptChange }) {
  const key = storeKey(scholarshipId, questionKey);
  const [open, setOpen] = useState(library);
  const [answers, setAnswers] = useState(() => load(key));
  const [copied, setCopied] = useState(null);
  const [error, setError] = useState(null);
  const [status, setStatus] = useState(statusCache);
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState(null);

  useEffect(() => {
    if (!open || statusCache) return;
    api.coachStatus().then((s) => {
      statusCache = s;
      setStatus(s);
    }).catch(() => {});
  }, [open]);

  async function writeHere() {
    setError(null);
    setBusy(true);
    try {
      const res = await api.coachDraft({
        answers: sentAnswers, question: prompt, word_limit: wordLimit || undefined,
        scholarship_id: typeof scholarshipId === "number" ? scholarshipId : undefined,
      });
      setDraft(res.draft);
      statusCache = { ...statusCache, draft_remaining_today: res.remaining_today };
      setStatus(statusCache);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function useDraft() {
    if (htmlToText(current || "").trim() && !window.confirm("Replace what's in your essay box with this draft?")) return;
    onUseDraft(toHtml(draft));
    setDraft(null);
  }

  function set(field, value) {
    const next = { ...answers, [field]: value };
    setAnswers(next);
    try {
      localStorage.setItem(key, JSON.stringify(next));
    } catch {
      // storage full or blocked: answers still work for this visit
    }
  }

  const pasted = askPrompt || library;
  const prompt = pasted ? (answers.prompt || "").trim() : question;
  if (library) {
    const n = parseInt(answers.word_limit, 10);
    wordLimit = n >= 10 && n <= 5000 ? n : undefined;
  }
  useEffect(() => {
    onPromptChange?.(prompt, wordLimit);
  }, [prompt, wordLimit, onPromptChange]);
  // Questions that fit this prompt (re-picked live when the student pastes one).
  const fields = draftFieldsFor(prompt);
  const filled = fields.filter((f) => (answers[f.key] || "").trim());
  const ready = (answers[fields[0].key] || "").trim().length >= 15 && (!pasted || prompt.length >= 10);
  const sentAnswers = filled.map((f) => ({ label: f.label, answer: answers[f.key].trim() }));

  async function go(chat) {
    setError(null);
    const text = buildDraftPrompt({ fields, answers, question: prompt, wordLimit, scholarship });
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      setError("Couldn't copy automatically. Your browser blocked it.");
      return;
    }
    setCopied(chat.name);
    window.open(chat.url, "_blank", "noopener");
  }

  if (!isEssayQuestion(question, pasted)) return null; // form items: nothing to draft

  if (!open) {
    return (
      <button type="button" className="secondary-button draft-ai-open" onClick={() => setOpen(true)}>
        <Wand2 size={15} aria-hidden="true" /> Draft with AI <span className="coach-left">free</span>
      </button>
    );
  }

  return (
    <div className="draft-ai">
      <div className="draft-ai__head">
        <strong>
          <Wand2 size={16} aria-hidden="true" /> Draft with AI
        </strong>
        {!library && (
          <button type="button" className="text-link-button" onClick={() => setOpen(false)}>
            Close
          </button>
        )}
      </div>
      <p className="draft-ai__why">
        {library
          ? "Works for any scholarship, even one that isn't in ScholarMatch: your college's portal, a local club, anywhere. Paste its essay prompt, answer a few questions in your own words, and AI turns them into a first draft built from your story only."
          : "Answer in your own words, even rough notes. AI turns them into a first draft built from your story only."}
      </p>

      {pasted && (
        <label className="draft-ai__field">
          <span>{library ? "The scholarship's essay prompt (paste it from the application) *" : "Their essay prompt (copy it from the official application)"}</span>
          <textarea rows={library ? 3 : 2} value={answers.prompt || ""} onChange={(e) => set("prompt", e.target.value)}
            placeholder={library ? "e.g. Describe a challenge you have overcome and how it shaped your goals. (500 words max)" : undefined} />
        </label>
      )}
      {library && (
        <label className="draft-ai__field draft-ai__field--short">
          <span>Word limit (if it has one)</span>
          <input type="number" min={10} max={5000} inputMode="numeric" value={answers.word_limit || ""}
            onChange={(e) => set("word_limit", e.target.value)} placeholder="e.g. 500" />
        </label>
      )}
      {fields.map((f) => (
        <label key={f.key} className="draft-ai__field">
          <span>
            {f.label}
            {f.required && " *"}
          </span>
          <textarea rows={f.required ? 3 : 2} placeholder={f.hint} value={answers[f.key] || ""}
            onChange={(e) => set(f.key, e.target.value)} />
        </label>
      ))}

      {status?.enabled && (
        <div className="draft-ai__here">
          <button type="button" className="primary-button draft-ai__chat" disabled={!ready || busy || (status.draft_remaining_today ?? 0) <= 0}
            onClick={writeHere}>
            <Sparkles size={15} aria-hidden="true" /> {busy ? "Writing your draft..." : draft ? "Write a new draft" : "Write my draft here"}
            {!status.draft_unlimited && <span className="coach-left">{status.draft_remaining_today ?? 0} left today</span>}
          </button>
          <span className="draft-ai__or">or use a free AI chat:</span>
        </div>
      )}
      <div className="draft-ai__go">
        {AI_CHATS.map((c) => (
          <button key={c.name} type="button" className="primary-button draft-ai__chat" disabled={!ready} onClick={() => go(c)}>
            {copied === c.name ? <Check size={15} aria-hidden="true" /> : null} Copy &amp; open {c.name}
          </button>
        ))}
      </div>
      {!ready && (
        <p className="field-help">
          {pasted && prompt.length < 10
            ? "Paste the essay prompt first."
            : `Answer "${fields[0].label}" first (a sentence or two).`}
        </p>
      )}
      {error && <p className="error-text" role="alert">{error}</p>}
      {draft && (
        <div className="draft-ai__result" aria-live="polite">
          <strong>Your first draft</strong>
          {draft.split(/\n\s*\n/).map((p, i) => <p key={i}>{p}</p>)}
          <div className="draft-ai__go">
            <button type="button" className="primary-button draft-ai__chat" onClick={useDraft}>Put it in my essay box</button>
          </div>
          <p className="coach-note">
            Fill in any [bracketed notes], then rewrite it in your voice. Many scholarships don&apos;t allow
            AI-written essays, so make every sentence yours.
          </p>
        </div>
      )}
      {copied && (
        <p className="draft-ai__next" aria-live="polite">
          Copied. In {copied}, paste (Ctrl+V or long-press) and send. Then paste the draft into the box above
          and rewrite it in your voice. Many scholarships don&apos;t allow AI-written essays, so make every
          sentence yours.
        </p>
      )}
    </div>
  );
}
