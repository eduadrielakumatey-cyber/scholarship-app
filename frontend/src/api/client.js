// src/api/client.js

// Without an override, talk to port 5000 on whatever host served the page:
// localhost on this computer, or the computer's current Wi-Fi address when
// testing from a phone -- so a changed network IP never breaks the app.
const BASE_URL =
  import.meta.env.VITE_API_BASE_URL || `${window.location.protocol}//${window.location.hostname}:5000`;
const TOKEN_KEY = "scholarmatch_token";

// Kept in localStorage so the profile stays on this device between visits:
// a device account (no email/password) has no other way back in. Older
// builds used sessionStorage, so read that too and move it over once.
function store(fn) {
  try {
    return fn();
  } catch {
    return null; // storage blocked (private mode etc.): works for this visit only
  }
}

let memoryToken = null;

export function getToken() {
  return (
    store(() => {
      const legacy = window.sessionStorage.getItem(TOKEN_KEY);
      if (legacy) {
        window.localStorage.setItem(TOKEN_KEY, legacy);
        window.sessionStorage.removeItem(TOKEN_KEY);
      }
      return window.localStorage.getItem(TOKEN_KEY);
    }) || memoryToken
  );
}

export function setToken(token) {
  if (!token) return;
  memoryToken = token;
  store(() => window.localStorage.setItem(TOKEN_KEY, token));
}

export function clearToken() {
  memoryToken = null;
  store(() => {
    window.localStorage.removeItem(TOKEN_KEY);
    window.sessionStorage.removeItem(TOKEN_KEY);
  });
}

// The free server sleeps when idle and takes up to ~60s to wake. While it
// wakes, requests fail with a network error ("Failed to fetch") or a
// 502/503/504 from the host -- none of which reached the app, so they're
// safe to retry. Keep trying for about 75 seconds before giving up.
const RETRY_DELAYS_MS = [1500, 3000, 5000, 8000, 12000, 15000, 15000, 15000];
const WAKING_STATUSES = new Set([502, 503, 504]);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchWhileWaking(url, options) {
  for (let attempt = 0; ; attempt++) {
    let response;
    try {
      response = await fetch(url, options);
    } catch (err) {
      if (attempt >= RETRY_DELAYS_MS.length) {
        throw new Error("Can't reach ScholarMatch right now. Check your connection and try again in a minute.");
      }
      await sleep(RETRY_DELAYS_MS[attempt]);
      continue;
    }
    if (WAKING_STATUSES.has(response.status) && attempt < RETRY_DELAYS_MS.length) {
      await sleep(RETRY_DELAYS_MS[attempt]);
      continue;
    }
    return response;
  }
}

// Start waking the server as soon as the site opens, so it's ready by the
// time the student taps anything.
export function wakeServer() {
  fetch(`${BASE_URL}/api/public/preview`).catch(() => {});
}

async function request(path, { method = "GET", body, auth = true } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (auth) {
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetchWhileWaking(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (response.status === 401 && auth) {
    clearToken();
    window.location.href = "/";
    throw new Error("Your session ended. Please start again.");
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || "Something went wrong. Please try again.");
  }
  return data;
}

// File uploads: no JSON content type, so the browser sets the form boundary.
async function upload(path, formData) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetchWhileWaking(`${BASE_URL}${path}`, { method: "POST", headers, body: formData });
  if (response.status === 401) {
    clearToken();
    window.location.href = "/";
    throw new Error("Your session ended. Please start again.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Something went wrong. Please try again.");
  return data;
}

// --- Auth ---
// One tap, no email or password: makes a profile tied to this device.
export const startOnDevice = (consents) =>
  request("/api/auth/device", { method: "POST", body: consents, auth: false });

export const signup = (email, password, consents) =>
  request("/api/auth/signup", {
    method: "POST",
    body: { email, password, ...consents },
    auth: false,
  });

export const login = (email, password) =>
  request("/api/auth/login", { method: "POST", body: { email, password }, auth: false });

export const getMe = () => request("/api/auth/me");

// Moving a profile to another device: a one-time code made on the old one,
// typed (or scanned) on the new one.
export const makeLinkCode = () => request("/api/auth/link-code", { method: "POST" });
export const redeemLinkCode = (code) =>
  request("/api/auth/link-code/redeem", { method: "POST", body: { code }, auth: false });

// --- Profile ---
export const getProfile = () => request("/api/profile");
export const updateProfile = (fields) => request("/api/profile", { method: "PUT", body: fields });

// --- Scholarships ---
export const getDeck = (limit = 25) => request(`/api/scholarships/deck?limit=${limit}`);
export const getSchools = () => request("/api/scholarships/schools", { auth: false });
export const getScholarship = (id) => request(`/api/scholarships/${id}`);
export const swipeScholarship = (id, action) =>
  request(`/api/scholarships/${id}/swipe`, { method: "POST", body: { action } });

// --- Saved ---
export const getSaved = () => request("/api/saved");
export const unsaveScholarship = (id) => request(`/api/saved/${id}`, { method: "DELETE" });
export const updateScholarshipStatus = (id, status, extra = {}) =>
  request(`/api/saved/${id}/status`, { method: "PATCH", body: { status, ...extra } });
export const getReportedWins = () => request("/api/stats/wins");

// --- Applying ---
// Essay library, reused across applications.
export const getEssays = () => request("/api/essays");
export const createEssay = (fields) => request("/api/essays", { method: "POST", body: fields });
export const updateEssay = (id, fields) => request(`/api/essays/${id}`, { method: "PUT", body: fields });
export const deleteEssay = (id) => request(`/api/essays/${id}`, { method: "DELETE" });
// Outside scholarships: record that it was submitted on the provider's site.
// Answers to a scholarship's own application questions (saved as you type).
export const getAnswers = (id) => request(`/api/scholarships/${id}/answers`);
export const saveAnswer = (id, key, body) =>
  request(`/api/scholarships/${id}/answers/${key}`, { method: "PUT", body: { body } });
// Essay Coach: AI feedback on an essay (limited per day; off until enabled).
export const coachStatus = () => request("/api/coach/status");
export const coachFeedback = (fields) => request("/api/coach/feedback", { method: "POST", body: fields });
// In-app AI first draft from the student's answers (limited per day).
export const coachDraft = (fields) => request("/api/coach/draft", { method: "POST", body: fields });
export const markSubmitted = (id) => request(`/api/scholarships/${id}/submitted`, { method: "POST" });
// Scholarships posted on ScholarMatch: apply right here.
export const applyInApp = (id, fields) =>
  request(`/api/scholarships/${id}/apply`, { method: "POST", body: fields });
export const getMyApplication = (id) => request(`/api/scholarships/${id}/application`);
export const withdrawApplication = (id) =>
  request(`/api/scholarships/${id}/application`, { method: "DELETE" });

// --- Scout: brag sheet, best fits, application kits ---
export const getScout = () => request("/api/scout");
export const buildBragFromText = (text) => request("/api/scout/brag", { method: "POST", body: { text } });
export const buildBragFromFile = (file, text = "") => {
  const form = new FormData();
  form.append("file", file);
  if (text) form.append("text", text);
  return upload("/api/scout/brag", form);
};
export const updateBrag = (fields) => request("/api/scout/brag", { method: "PUT", body: fields });
export const deleteBrag = () => request("/api/scout/brag", { method: "DELETE" });
export const getScoutMatches = (refresh = false) => request(`/api/scout/matches${refresh ? "?refresh=1" : ""}`);
// Only Scout's saved picks, if it has fresh ones: never runs the AI.
export const getCachedScoutMatches = () => request("/api/scout/matches?cached=1");
export const getKit = (id) => request(`/api/scout/kit/${id}`);
// Kits being built right now, so leaving the Apply page and coming back
// picks up the same build instead of paying for a second one.
const kitBuilds = new Map();
export const pendingKit = (id) => kitBuilds.get(String(id));
export function buildKit(id) {
  const key = String(id);
  const promise = request(`/api/scout/kit/${id}`, { method: "POST" })
    .then((d) => {
      scoutVersion += 1;
      scoutCache.at = 0; // the kits list changed: refetch it next time
      return d;
    })
    .finally(() => {
      if (kitBuilds.get(key) === promise) kitBuilds.delete(key);
    });
  kitBuilds.set(key, promise);
  return promise;
}

// The Scout page's data is kept in memory so the page opens instantly;
// loadScout() fetches it early and refreshes it. Tied to the token, so
// switching profiles never shows someone else's.
const SCOUT_FRESH_MS = 10_000;
let scoutCache = { token: null, data: null, at: 0 };
let scoutLoad = null; // { token, promise } while a request is running
let scoutVersion = 0; // goes up with every local change, so older responses are dropped

export function peekScout() {
  return scoutCache.token === getToken() ? scoutCache.data : null;
}

export function cacheScout(data) {
  scoutVersion += 1;
  scoutCache = { token: getToken(), data, at: Date.now() };
}

export function loadScout() {
  const token = getToken();
  const cached = peekScout();
  if (cached && Date.now() - scoutCache.at < SCOUT_FRESH_MS) return Promise.resolve(cached);
  if (scoutLoad?.token === token) return scoutLoad.promise;
  const version = scoutVersion;
  const promise = getScout()
    .then((data) => {
      if (token !== getToken()) return data;
      const current = peekScout();
      if (version !== scoutVersion && current) return current;
      // Same brag sheet: keep the same object, so a refresh never resets
      // answers the student is typing.
      const same = current?.sheet && current.sheet.updated_at === data.sheet?.updated_at;
      const next = same ? { ...data, sheet: current.sheet } : data;
      scoutCache = { token, data: next, at: version === scoutVersion ? Date.now() : 0 };
      return next;
    })
    .finally(() => {
      if (scoutLoad?.promise === promise) scoutLoad = null;
    });
  scoutLoad = { token, promise };
  return promise;
}

// --- Account (privacy controls) ---
export const exportMyData = () => request("/api/account/export");
// Email accounts confirm with their password; device accounts with confirm: true.
export const deleteAccount = (password) =>
  request("/api/account", {
    method: "DELETE",
    body: password ? { password } : { confirm: true },
  });

// --- Stats ---
export const getStats = () => request("/api/stats");

// --- Public (signed-out homepage) ---
export const getPublicPreview = () => request("/api/public/preview", { auth: false });
