// src/lib/aiPrompt.js
//
// "Get feedback with AI" without paying for an AI service: we build a
// ready-to-send coaching prompt (the scholarship's exact question, the word
// limit, the student's essay and rules that keep the AI from rewriting it),
// copy it to the clipboard and open a free AI chat. Nothing is sent from
// ScholarMatch; the student pastes it into their own chat.

export const AI_CHATS = [
  { name: "ChatGPT", url: "https://chatgpt.com/" },
  { name: "Gemini", url: "https://gemini.google.com/app" },
  { name: "Claude", url: "https://claude.ai/new" },
];

export function buildFeedbackPrompt({ essay, question, wordLimit, scholarship }) {
  const words = essay.trim() ? essay.trim().split(/\s+/).length : 0;
  const lines = [
    "You're my scholarship essay coach. Give me feedback on my essay below.",
    "",
    "Rules:",
    "- Don't rewrite my essay or write new sentences for me. Tell me what to change and why, and I'll do the writing myself.",
    "- Quote my exact words when you point something out, so I can find the spot.",
    "- Be specific, encouraging and honest. Keep each point short.",
    "",
    "Give me:",
    "1. Overall impression and the single most important next step (2-3 sentences).",
    "2. Does it answer the question? Yes, partly, or no, and why.",
    "3. What's working: 1-3 points, each with a quote.",
    "4. What to fix: 2-4 points, most important first. For each: the quote, the problem, and what to do about it.",
    "",
  ];
  if (scholarship) lines.push(`Scholarship: ${scholarship}`);
  lines.push(`Question: ${question ? `"${question}"` : "General scholarship essay (no specific question)."}`);
  lines.push(wordLimit ? `Word limit: ${wordLimit} (my essay has ${words} words).` : `My essay has ${words} words.`);
  lines.push("", "My essay:", '"""', essay.trim(), '"""');
  return lines.join("\n");
}

// "Draft with AI": the student answers a few questions about themselves,
// and we turn their answers plus the scholarship's exact question into a
// prompt for a free AI chat. The draft is built only from what they wrote,
// so it stays their story; they paste it back and rewrite it in their voice.
export const DRAFT_FIELDS = [
  { key: "story", label: "A real moment or experience that fits this question", hint: "What happened? Where were you, who was there?", required: true },
  { key: "learned", label: "What you did about it and what you learned", hint: "How did it change you or what you do now?" },
  { key: "goals", label: "Your goals", hint: "What you want to study, your career, the change you want to make" },
  { key: "why", label: "Why this scholarship matters to you", hint: "Money, family, what it would let you do" },
  { key: "extra", label: "Anything else it should know (optional)", hint: "Activities, background, how you talk, things to avoid" },
];

export function buildDraftPrompt({ answers, question, wordLimit, scholarship }) {
  const target = wordLimit ? `${wordLimit} words or fewer (aim for about ${Math.round(wordLimit * 0.9)})` : "about 400-500 words";
  const lines = [
    "Write a first draft of my scholarship essay using ONLY the facts I give you below.",
    "",
    "Rules:",
    "- Don't invent experiences, people, numbers, awards or details. If something would help but I didn't give it, put a [bracketed note] telling me what to add.",
    "- Write in first person, in plain, natural language that sounds like a real high school or college student, not a press release. No cliches like \"ever since I was young\" or \"in today's society\".",
    "- Open with the specific moment, not a quote or a definition.",
    "- Answer the question directly and tie my goals to the scholarship.",
    `- Length: ${target}.`,
    "- Reply with just the essay, no title or comments.",
    "",
  ];
  if (scholarship) lines.push(`Scholarship: ${scholarship}`);
  lines.push(`Question: ${question ? `"${question}"` : "General scholarship essay about me and my goals."}`, "", "About me:");
  for (const f of DRAFT_FIELDS) {
    const v = (answers[f.key] || "").trim();
    if (v) lines.push(`- ${f.label}: ${v}`);
  }
  return lines.join("\n");
}
