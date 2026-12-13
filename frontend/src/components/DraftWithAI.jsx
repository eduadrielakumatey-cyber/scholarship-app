// src/components/DraftWithAI.jsx
//
// Free "Draft with AI" under an essay box. The student answers a few
// questions about themselves; we build a prompt from their answers and the
// scholarship's exact question, copy it, and open a free AI chat. Nothing
// is sent from ScholarMatch and it costs us nothing. Answers are kept on
// this device so the student can tweak them and try again.

import { useState } from "react";
import { Check, Wand2 } from "lucide-react";
import { AI_CHATS, DRAFT_FIELDS, buildDraftPrompt } from "../lib/aiPrompt.js";

const storeKey = (scholarshipId, questionKey) => `sm-draft-${scholarshipId}-${questionKey}`;

function load(key) {
  try {
    return JSON.parse(localStorage.getItem(key)) || {};
  } catch {
    return {};
  }
}

export default function DraftWithAI({ scholarshipId, questionKey, question, askPrompt, wordLimit, scholarship }) {
  const key = storeKey(scholarshipId, questionKey);
  const [open, setOpen] = useState(false);
  const [answers, setAnswers] = useState(() => load(key));
  const [copied, setCopied] = useState(null);
  const [error, setError] = useState(null);

  function set(field, value) {
    const next = { ...answers, [field]: value };
    setAnswers(next);
    try {
      localStorage.setItem(key, JSON.stringify(next));
    } catch {
      // storage full or blocked: answers still work for this visit
    }
  }

  const prompt = askPrompt ? (answers.prompt || "").trim() : question;
  const ready = (answers.story || "").trim().length >= 15 && (!askPrompt || prompt.length >= 10);

  async function go(chat) {
    setError(null);
    const text = buildDraftPrompt({ answers, question: prompt, wordLimit, scholarship });
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      setError("Couldn't copy automatically. Your browser blocked it.");
      return;
    }
    setCopied(chat.name);
    window.open(chat.url, "_blank", "noopener");
  }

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
        <button type="button" className="text-link-button" onClick={() => setOpen(false)}>
          Close
        </button>
      </div>
      <p className="draft-ai__why">
        Answer in your own words, even rough notes. We&apos;ll turn them into a prompt for a free AI
        chat that writes a first draft from your story only.
      </p>

      {askPrompt && (
        <label className="draft-ai__field">
          <span>Their essay prompt (copy it from the official application)</span>
          <textarea rows={2} value={answers.prompt || ""} onChange={(e) => set("prompt", e.target.value)} />
        </label>
      )}
      {DRAFT_FIELDS.map((f) => (
        <label key={f.key} className="draft-ai__field">
          <span>
            {f.label}
            {f.required && " *"}
          </span>
          <textarea rows={f.key === "story" ? 3 : 2} placeholder={f.hint} value={answers[f.key] || ""}
            onChange={(e) => set(f.key, e.target.value)} />
        </label>
      ))}

      <div className="draft-ai__go">
        {AI_CHATS.map((c) => (
          <button key={c.name} type="button" className="primary-button draft-ai__chat" disabled={!ready} onClick={() => go(c)}>
            {copied === c.name ? <Check size={15} aria-hidden="true" /> : null} Copy &amp; open {c.name}
          </button>
        ))}
      </div>
      {!ready && (
        <p className="field-help">
          {askPrompt && prompt.length < 10 ? "Paste their essay prompt and describe" : "Describe"} a real moment first.
        </p>
      )}
      {error && <p className="error-text" role="alert">{error}</p>}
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
