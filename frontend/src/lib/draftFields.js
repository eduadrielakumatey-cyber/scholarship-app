// src/lib/draftFields.js
//
// The questions "Draft with AI" asks, picked to fit what this scholarship's
// essay prompt is actually about (a challenge, a mentor, nursing, a contest
// topic...). Rule-based and instant: no AI call, works offline.

const F = {
  // why you / about you
  about: { label: "Who you are", hint: "Your background, interests, what you care about" },
  proud: { label: "Something you're proud of", hint: "An achievement, a skill, something you built or fixed" },
  deserve: { label: "What sets you apart", hint: "Why you're a strong pick: effort, character, what you've done" },
  // goals
  study: { label: "What you plan to study and why", hint: "Your major or program, and what drew you to it" },
  career: { label: "Your career goal", hint: "The job or work you want, and what you hope to do with it" },
  help: { label: "How this scholarship would help", hint: "What it pays for or frees you up to do" },
  // challenge
  challenge: { label: "A challenge or hardship you faced", hint: "What happened and when? Be specific." },
  overcame: { label: "What you did to get through it", hint: "The steps you took, who helped" },
  learned: { label: "What it taught you", hint: "How it changed you or how you act now" },
  // financial need
  need: { label: "Your financial situation", hint: "Family income, work, costs you'd struggle to cover" },
  // leadership
  leadMoment: { label: "A time you led or stepped up", hint: "A team, club, job, family, anything" },
  leadResult: { label: "What happened because of it", hint: "What changed, what you learned about leading" },
  // service
  service: { label: "Community or volunteer work you've done", hint: "Where, how long, what you did" },
  serviceImpact: { label: "Who it helped and why it matters to you", hint: "A person or moment that stuck with you" },
  // a field / career area
  fieldSpark: { label: "What got you interested in this field", hint: "A class, person, experience or problem" },
  fieldExp: { label: "Experience you have with it", hint: "Classes, jobs, shadowing, projects, clubs" },
  fieldFuture: { label: "What you want to do in this field", hint: "The role you want and the difference you want to make" },
  // a person
  person: { label: "Who the person is", hint: "How you know them" },
  personMoment: { label: "A specific moment with them", hint: "Something they said or did that you remember" },
  personImpact: { label: "How they changed you", hint: "What you do differently because of them" },
  // contest / topic essay
  topicView: { label: "Your main point or opinion", hint: "What you want to argue or show about the topic" },
  topicEvidence: { label: "Examples or facts that back it up", hint: "Stories, history, things you've read or seen" },
  topicWhy: { label: "Why this topic matters to you", hint: "A personal connection to it" },
  // research / grad
  research: { label: "Research or academic work you've done", hint: "Projects, labs, papers, what you found" },
  interests: { label: "What you want to study or research next", hint: "Questions you want to answer" },
  // international
  abroad: { label: "Your travel or study-abroad plans or experience", hint: "Where, why, what you hope to learn" },
  extra: { label: "Anything else it should know (optional)", hint: "Activities, background, how you talk, things to avoid" },
};

// Most specific first: the first themes matched get their questions first.
const THEMES = [
  ["person", /\b(teacher|mentor|coach|role model|person who|someone who|individual who|influenc)/i, ["person", "personMoment", "personImpact"]],
  ["topic", /\b(contest|opinion|argue|argument|policy|ethic|democracy|americanism|patriot|history of|historical|constitution|role of the|what is care|means to me|freedom|diversity|differences|underrepresented|inclusion|equity)/i, ["topicView", "topicEvidence", "topicWhy"]],
  ["research", /\b(research|statement of purpose|graduate (level )?study|thesis|dissertation)/i, ["research", "interests", "career"]],
  ["abroad", /\b(abroad|international|asia|overseas|global|travel)/i, ["abroad", "study", "learned"]],
  ["field", /\b(interest(ed)?\b|career in|pursue (a |their |his |her )?(career|degree)|chosen (career|field|major|program)|field of (interest|study)|why .{0,30}(major|field|program)|entrepreneur|nursing|teaching\b|teach\b|engineering|medicine|law\b|business|agricultur|technology|cyber|architect|therap|special education|science|computer|film|art\b|arts\b|music|media|craft|creative|experience with|inspiration|union|labor)/i, ["fieldSpark", "fieldExp", "fieldFuture"]],
  ["challenge", /\b(challeng|obstacle|hardship|adversity|overc[oa]m|barrier|difficult|struggl|setback|circumstance|cancer|illness|disabilit|diagnos|touched by|break (in|of) enrollment)/i, ["challenge", "overcame", "learned"]],
  ["leadership", /\blead/i, ["leadMoment", "leadResult"]],
  ["service", /\b(community|volunteer|service|give back|pay it forward|charitab|civic)/i, ["service", "serviceImpact"]],
  ["need", /\b(financial|need|afford|economic|expenses|cost)/i, ["need", "help", "career"]],
  ["goals", /\b(goal|career|plans?|future|aspir|objective|major|program|years from now|see yourself|pursuing your education|dream job|job\b|becoming)/i, ["study", "career", "help"]],
  ["deserve", /\b(deserv|should (be )?(receive|selected|awarded)|why (you|we)|about (yourself|you)|know about you|biograph|character|personal statement|who you are|accomplish|achievement|passion)/i, ["about", "proud", "deserve"]],
];

const GENERAL = ["about", "proud", "career", "help"];
const PAD = ["learned", "career", "about"]; // so short sets still have 3 questions
const MAX_FIELDS = 5;

export function draftThemes(question) {
  const q = question || "";
  return THEMES.filter(([, re]) => re.test(q)).map(([name]) => name);
}

// [{key, label, hint, required}] for this prompt; always ends with "extra".
export function draftFieldsFor(question) {
  const names = draftThemes(question);
  const keys = [];
  for (const [name, , fields] of THEMES) {
    if (!names.includes(name)) continue;
    for (const k of fields) if (!keys.includes(k)) keys.push(k);
  }
  const picked = (keys.length ? keys : GENERAL).slice(0, MAX_FIELDS);
  for (const k of PAD) if (picked.length < 3 && !picked.includes(k)) picked.push(k);
  return [...picked, "extra"].map((key, i) => ({ key, ...F[key], required: i === 0 }));
}

// Whether a "written" question is an essay we can help draft, not a form
// item (a GPA, a date, an expense list, a yes/no check, a consent statement).
const ESSAY_SIGNAL = /(essay|statement|describe|explain|discuss|tell us|\bwhy\b|\bhow\b|in what|where do you see|share|reflect|\d{2,4}\s*words|paragraph|biograph|goals?\b|plans?\b|aspiration|motivation|passion|elaborate|address|in your own words|write about|cover letter|contribut|believe|excite|delineate|document your|activities|leadership|roles|context|circumstances|commitment|interest)/i;
const FORM_ITEM = /(certify|hereby|i understand|you agree|do you agree|consent|confirm (you|that)|are you willing|willing and (able|available)|by (signing|typing)|select all|check (all|to)|provide a copy|family tree|name of (the|your)|graduation date|what is your (major|current|anticipated|expected)|put n\/a|amount you are requesting|audition|portfolio|contingent|release (certain|your)|disciplinary|(to be|be considered|in order to be) eligible|request a letter|letter of (support|endorsement|recommendation)|estimated (cost|expenses)|list (active )?memberships|answer with a yes or no|^\s*if (yes|you (said|indicated|received))|\b1\.\s*[^.?]{1,50}[:?]?\s*2\.)/i;
export function isEssayQuestion(question, promptOnForm = false) {
  if (promptOnForm) return true;
  const q = question || "";
  return ESSAY_SIGNAL.test(q) && !FORM_ITEM.test(q);
}
