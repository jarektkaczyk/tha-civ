// Languages: English (the source language) and Thai. web/i18n/th.json maps each English string (exact) to
// Thai; pipeline/core/i18n.py reads the same catalogue and lists the keys that have no Thai entry.
//
//   t("Median age")                               -> its Thai entry on the Thai page, the key in English
//   t("{name} in {year}", {name, year})          -> {placeholders}; numbers are formatted for the language
//   t.plural(n, {one: "{n} town", other: "{n} towns"})  -> Thai has one form: the catalogue entry of "other"
//
// t() returns plain text: escape it before putting it into HTML (vars that are already HTML stay as they are).
// ISO dates inside any text ("2026-06-30", "2026-10") come out in the reader's form.
// The language is the <html lang> of the page: web/index.html is English, web/th/index.html is Thai. The catalogue
// loads with a top-level await, so every module that imports this one can call t() at import time.

const doc = typeof document !== "undefined" ? document : null;
export let LANG = doc?.documentElement?.lang?.toLowerCase().startsWith("th") ? "th" : "en";
/** Path from the page to the site root (web/): "" for the English page, "../" for /th/. */
export const ROOT = LANG === "th" ? "../" : "";
// Thai dates keep the Gregorian year (the data years are Gregorian); Intl th-TH alone would print Buddhist Era years.
let LOCALE = LANG === "th" ? "th-TH-u-ca-gregory" : "en-GB";
let catalogue = {};

if (LANG === "th") {
  try {
    const r = await fetch(`${ROOT}i18n/th.json`);
    if (r.ok) catalogue = await r.json();
  } catch (err) {
    console.warn("i18n: the Thai catalogue did not load", err);
  }
}

/** Switch language and catalogue (tests, tools). The page itself never switches: each language has its own URL. */
export function setLocale(lang, cat = {}) {
  LANG = lang === "th" ? "th" : "en";
  LOCALE = LANG === "th" ? "th-TH-u-ca-gregory" : "en-GB";
  catalogue = cat || {};
  NF.clear();
}

const NF = new Map();
function nf(opts) {
  const key = JSON.stringify(opts);
  let f = NF.get(key);
  if (!f) NF.set(key, (f = new Intl.NumberFormat(LOCALE, opts)));
  return f;
}
const fin = (v) => typeof v === "number" && Number.isFinite(v);

function fill(text, vars) {
  if (!vars) return text;
  return text.replace(/\{(\w+)\}/g, (m, name) => {
    if (!(name in vars)) return m;
    const v = vars[name];
    if (v == null) return "";
    // Integers of up to four digits stay ungrouped (a year passed as a number must not read "2,024").
    if (typeof v === "number") return Number.isInteger(v) ? (Math.abs(v) < 1e4 ? String(v) : num(v)) : num(v, 1, { trim: true });
    return String(v);
  });
}

// Dates and years inside a key: "GUS, 2026-10 and 2025-12" -> "GUS, {d1} and {d2}" (pipeline/core/i18n.py
// date_pattern). A key with no exact entry is looked up by this pattern, so a monthly date change keeps one entry.
const DATE_TOKEN = /(?<![\w/.:=-])(?:\d{4}-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?|(?:19|20)\d{2})(?![\w/-])/g;

function lookup(k) {
  const hit = catalogue[k];
  if (hit != null) return hit;
  const dates = [];
  const pattern = k.replace(DATE_TOKEN, (m) => `{d${dates.push(m)}}`);
  const tpl = dates.length ? catalogue[pattern] : null;
  return typeof tpl === "string" ? tpl.replace(/\{d(\d+)\}/g, (m, i) => dates[i - 1] ?? m) : null;
}

/** The text of `key` in the page language, with {placeholders} filled and ISO dates formatted. */
export function t(key, vars) {
  if (key == null) return "";
  const k = String(key);
  const hit = LANG === "th" ? lookup(k) : null;
  return localizeDates(fill(typeof hit === "string" && hit ? hit : k, vars));
}

/** CLDR plural category: English one/other; Thai has only other. */
export function pluralCategory(n, lang = LANG) {
  if (lang === "th") return "other";
  return n === 1 ? "one" : "other";
}

/** forms: the English {one, other}. {n} is the formatted count; other vars as in t(). */
t.plural = function plural(n, forms, vars) {
  let text = n === 1 ? forms.one : forms.other;
  if (LANG === "th") {
    const hit = lookup(forms.other);
    if (typeof hit === "string" && hit) text = hit;
    else if (hit && typeof hit === "object") text = hit.other || text;
  }
  return localizeDates(fill(text || "", { n, ...vars }));
};

/** Whether the catalogue has `key` (always true in English). */
t.has = (key) => LANG !== "th" || lookup(String(key)) != null;

// ---------------------------------------------------------------- numbers

const DASH = "\u2013";

/** A number with the language's grouping and decimal sign: 1,866,929 / 1 866 929; 12.5 / 12,5. */
export function num(v, digits = 0, { trim = false, signed = false } = {}) {
  if (!fin(v)) return DASH;
  return nf({ minimumFractionDigits: trim ? 0 : digits, maximumFractionDigits: digits, signDisplay: signed ? "exceptZero" : "auto" }).format(v);
}
/** A number to `n` significant digits (0.000456, 0.34, 12.3), with the language's decimal sign. */
export const sig = (v, n = 3) => (fin(v) ? nf({ maximumSignificantDigits: n }).format(v) : DASH);
export const int = (v) => (fin(v) ? num(Math.round(v)) : DASH);
/** A 0..1 share as a percentage: 16.3% / 16,3%. */
export const pct = (frac, digits = 1, opts = {}) => (fin(frac) ? num(frac * 100, digits, opts) + "%" : DASH);
/** A value already in percent (0..100). */
export const pct100 = (v, digits = 1, opts = {}) => (fin(v) ? num(v, digits, opts) + "%" : DASH);

// Short scales: English K, M, B, T; Thai phan (thousand), lan (million), phan lan (billion), lan lan (trillion),
// after a no-break space.
const TH_K = "\u00a0\u0e1e\u0e31\u0e19", TH_M = "\u00a0\u0e25\u0e49\u0e32\u0e19";
const TH_B = "\u00a0\u0e1e\u0e31\u0e19\u0e25\u0e49\u0e32\u0e19", TH_T = "\u00a0\u0e25\u0e49\u0e32\u0e19\u0e25\u0e49\u0e32\u0e19";
const SCALES = {
  en: [[1e12, "T"], [1e9, "B"], [1e6, "M"], [1e3, "K"]],
  th: [[1e12, TH_T], [1e9, TH_B], [1e6, TH_M], [1e3, TH_K]],
};

/** 3.92T / 3.92 lan lan; 18.6M / 18.6 lan; 12K / 12 phan. Below 1,000 a plain integer. */
export function compact(n) {
  if (!fin(n)) return DASH;
  const a = Math.abs(n);
  for (const [base, suffix] of SCALES[LANG]) {
    if (a < base) continue;
    const v = n / base;
    const digits = base === 1e3 ? (a >= 1e5 ? 0 : 1) : base === 1e12 ? (a >= 1e13 ? 1 : 2) : a >= base * 100 ? 0 : 1;
    return num(v, digits, { trim: base === 1e3 }) + suffix;
  }
  return num(Math.round(n));
}

const BAHT = "\u0e3f";
const BAHT_TH = "\u00a0\u0e1a\u0e32\u0e17";
/** Money in Thai baht, short: THB sign + 120M / 120 lan baht. */
export const money = (n) => (fin(n) ? (LANG === "th" ? compact(n) + BAHT_TH : BAHT + compact(n)) : DASH);
/** Money in baht, in full. */
export const baht = (n) => (fin(n) ? (LANG === "th" ? int(n) + BAHT_TH : BAHT + int(n)) : DASH);
/** Money in US dollars, short: $4.7K. */
export const usd = (n) => (fin(n) ? "$" + compact(n) : DASH);

/** Population, short: 1.9M / 1,9 trieu; 28K / 28 nghin. */
export function popShort(n) {
  if (!fin(n)) return DASH;
  if (n >= 1e7) return num(Math.round(n / 1e6)) + (LANG === "th" ? TH_M : "M");
  if (n >= 1e6) return num(n / 1e6, 1) + (LANG === "th" ? TH_M : "M");
  return num(Math.round(n / 1e3)) + (LANG === "th" ? TH_K : "K");
}

// ---------------------------------------------------------------- dates

const DF = {};
function df(kind) {
  const k = LOCALE + kind;
  if (!DF[k]) {
    const opts = kind === "day" ? { day: "numeric", month: "long", year: "numeric" } : { month: "long", year: "numeric" };
    DF[k] = new Intl.DateTimeFormat(LOCALE, { ...opts, timeZone: "UTC" });
  }
  return DF[k];
}

/** "2026-06-30" -> 30 June 2026 / 30 czerwca 2026; "2026-10" -> October 2026 / pazdziernik 2026; "2025" -> 2025. */
export function date(iso) {
  if (iso == null) return "";
  const s = String(iso);
  let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  if (m) return df("day").format(new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])));
  m = /^(\d{4})-(\d{2})$/.exec(s);
  if (m) return df("month").format(new Date(Date.UTC(+m[1], +m[2] - 1, 1)));
  return s;
}

const ISO_DAY = /(?<![\w/.:=-])(\d{4})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?![\w/-])/g;
const ISO_MONTH = /(?<![\w/.:=-])(\d{4})-(0[1-9]|1[0-2])(?![\w/-])/g;

/** Every ISO date inside a text, formatted for the reader. Links and file names are left alone. */
export function localizeDates(text) {
  if (typeof text !== "string" || text.indexOf("-") < 0) return text;
  return text.replace(ISO_DAY, (m) => date(m)).replace(ISO_MONTH, (m) => date(m));
}

// ---------------------------------------------------------------- the other language

/** The URL of the current view in `lang`: same page, same hash. */
export function langHref(lang, loc = typeof location !== "undefined" ? location : null) {
  if (!loc) return lang === "th" ? "th/" : "./";
  const path = loc.pathname;
  const isTh = /\/th(\/|$)/.test(path);
  let target = path;
  if (lang === "th" && !isTh) target = path.replace(/\/?(index\.html)?$/, "/") + "th/";
  if (lang === "en" && isTh) target = path.replace(/\/th(\/(index\.html)?)?$/, "/");
  return target + (loc.search || "") + (loc.hash || "");
}

export { LOCALE };
