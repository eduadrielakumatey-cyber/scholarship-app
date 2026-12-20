// src/lib/colleges.js
//
// The profile's college search. Two sources, merged:
//  - /api/scholarships/schools: colleges that have their own awards here,
//    with counts (the names students must match exactly), and
//  - /colleges.json: every active US college from the federal IPEDS list
//    (built by backend/scraper/build_college_list.py), so a student always
//    finds their school, even one with no awards here yet.

// Spelling-insensitive key, the same rules as build_college_list.norm().
export function collegeKey(name) {
  return (name || "")
    .toLowerCase()
    .replace(/\([^)]*\)/g, " ")
    .replace(/&/g, " and ")
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .replace(/^the /, "")
    .replace(/\s+/g, " ");
}

let allCollegesPromise = null;

// [[name, state, aliases]]; [] if the file can't load (the counted
// colleges still work on their own).
export function loadAllColleges() {
  if (!allCollegesPromise) {
    allCollegesPromise = fetch("/colleges.json")
      .then((r) => (r.ok ? r.json() : []))
      .catch(() => []);
  }
  return allCollegesPromise;
}

// One entry per college: {name, count, state, words}. A federal-list college
// that matches a counted one (by key) is folded into it.
export function mergeColleges(counted, all) {
  const out = counted.map((s) => ({ name: s.name, count: s.count, state: "", alias: "" }));
  const byKey = new Map(out.map((s) => [collegeKey(s.name), s]));
  for (const [name, state, alias] of all) {
    const hit = byKey.get(collegeKey(name));
    if (hit) {
      hit.state ||= state;
      hit.alias ||= alias;
      continue;
    }
    const entry = { name, count: 0, state, alias };
    byKey.set(collegeKey(name), entry);
    out.push(entry);
  }
  for (const s of out) s.words = `${s.name} ${s.alias}`.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
  return out;
}

// Every word typed must start a word of the name or one of its aliases:
// "u of mary" finds "University of Maryland", "asu" finds "Arizona State".
export function searchColleges(colleges, query, exclude = [], limit = 8) {
  const q = query.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
  if (!q.length) return [];
  const first = query.trim().toLowerCase();
  const hits = colleges.filter(
    (c) => !exclude.includes(c.name) && q.every((t) => c.words.some((w) => w.startsWith(t)))
  );
  // Names that start with what was typed first, then colleges with awards.
  const rank = (c) => (c.name.toLowerCase().startsWith(first) ? 0 : 1);
  hits.sort((a, b) => rank(a) - rank(b) || (b.count > 0) - (a.count > 0) || b.count - a.count || a.name.localeCompare(b.name));
  return hits.slice(0, limit);
}
