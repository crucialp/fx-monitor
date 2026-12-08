// 주요 경제지표·금리 결정 (Nasdaq 경제 캘린더: 발표치·예상치·이전치). 2분 캐시.
// GET /api/events?from=<epoch분>&to=<epoch분>  → 그 구간의 지정 이벤트만
// 사용자가 지정한 것만: 미국·한국·일본·유로존 금리 결정, 미국 CPI·PPI·PCE(전년비), 미국 신규 실업수당·실업률·비농업,
// 미국·한국·일본 GDP(미국·일본은 연율, 속보/잠정/확정 구분).
import { isAdmin } from "../../lib/auth.js";
import { kstNow, options } from "../../lib/common.js";

// Nasdaq 시각은 미국 동부시간이고, date=D 로 받은 행은 실제로는 동부시간 D-1 일의 발표다
// (확인: 실업수당 청구가 목요일 대신 금요일 날짜에, 9/16 FOMC 결정이 9/17 날짜에 실림).
function nyOffset(utcMs) {
  const y = new Date(utcMs).getUTCFullYear();
  const nthSunday = (m, n) => { const d = new Date(Date.UTC(y, m, 1)); const first = (7 - d.getUTCDay()) % 7 + 1; return first + 7 * (n - 1); };
  const start = Date.UTC(y, 2, nthSunday(2, 2), 7);   // 3월 둘째 일요일 02:00 EST
  const end = Date.UTC(y, 10, nthSunday(10, 1), 6);   // 11월 첫 일요일 02:00 EDT
  return utcMs >= start && utcMs < end ? -4 : -5;
}
function toMinute(dateStr, hm) {
  const m = /^(\d{1,2}):(\d{2})$/.exec((hm || "").trim());
  if (!m) return null;
  let [y, mo, d] = dateStr.split("-").map(Number);
  let hh = +m[1], mm = +m[2];
  let naive = Date.UTC(y, mo - 1, d, hh, mm);
  naive -= 86400e3;
  return Math.floor((naive - nyOffset(naive) * 3600e3) / 60000);
}

const clean = (v) => {
  const s = String(v ?? "").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").trim();
  return s === "" ? null : s;
};
const num = (v) => { const m = /-?\d+(?:\.\d+)?/.exec(String(v || "").replace(/,/g, "")); return m ? parseFloat(m[0]) : null; };

function stage(country, utcMin) {
  const mo = new Date(utcMin * 60000 + 9 * 3600e3).getUTCMonth() + 1;
  if (country === "US") return [1, 4, 7, 10].includes(mo) ? "속보" : [2, 5, 8, 11].includes(mo) ? "잠정" : "확정";
  if (country === "KR") return [1, 4, 7, 10].includes(mo) ? "속보" : "잠정";
  if (country === "JP") return [2, 5, 8, 11].includes(mo) ? "1차 속보" : "2차 속보";
  return "";
}

// pick: 같은 이름이 둘(전월비·전년비 등)일 때 고르는 법 — "big" 은 |이전치|가 큰 쪽(전년비), "small" 은 작은 쪽(전기비)
const RULES = [
  { c: "United States", re: /^Fed Interest Rate Decision$/i, cc: "US", k: "rate", label: "美 기준금리(연준)" },
  { c: "United States", re: /^CPI$/i, cc: "US", k: "cpi", label: "美 CPI(전년비)", pick: "big" },
  { c: "United States", re: /^PPI$/i, cc: "US", k: "ppi", label: "美 PPI(전년비)", pick: "big" },
  { c: "United States", re: /^PCE Price index$/i, cc: "US", k: "pce", label: "美 PCE 물가(전년비)", pick: "big" },
  { c: "United States", re: /^Initial Jobless Claims$/i, cc: "US", k: "claims", label: "美 신규 실업수당 청구" },
  { c: "United States", re: /^Unemployment Rate$/i, cc: "US", k: "unemp", label: "美 실업률" },
  { c: "United States", re: /^Non-?farm Payrolls$/i, cc: "US", k: "nfp", label: "美 비농업 고용" },
  { c: "United States", re: /^GDP( \(QoQ\))?$/i, cc: "US", k: "gdp", label: "美 GDP(연율", pick: "first" },
  { c: "South Korea", re: /Interest Rate Decision/i, cc: "KR", k: "rate", label: "한은 기준금리" },
  { c: "South Korea", re: /^GDP(?!.*(Price|Deflator))/i, cc: "KR", k: "gdp", label: "한국 GDP(전기비", pick: "small" },
  { c: "Japan", re: /BoJ Interest Rate Decision/i, cc: "JP", k: "rate", label: "日 기준금리(일본은행)" },
  { c: "Japan", re: /GDP Annualized/i, cc: "JP", k: "gdp", label: "日 GDP(연율", pick: "first" },
  { c: "Euro Zone", re: /ECB Interest Rate Decision/i, cc: "EU", k: "rate", label: "ECB 기준금리" },
];

// ---- Nasdaq 캘린더가 비는 날 대비(2026-11-23 부터 모든 날짜가 'No record found'로 옴)
// ① 금리 결정은 금리 모니터의 회의 일정표(rates/data/forecast.json: mpc_dates·fomc_dates)로 항상 넣는다.
// ② 그 밖의 미국·일본·유로 지표는 Nasdaq 이 통째로 비면 ForexFactory 공개 주간 캘린더(예상·이전치만, 실제치 없음)로 대신한다.
async function cachedJSON(ctx, name, url, ttl) {
  const key = new Request(`https://cache.usdkrw.local/${name}`);
  const hit = await caches.default.match(key);
  if (hit) return hit.json();
  const r = await fetch(url, { headers: { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", accept: "application/json" }, signal: AbortSignal.timeout(6000) });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const j = await r.json();
  ctx.waitUntil(caches.default.put(key, new Response(JSON.stringify(j), { headers: { "content-type": "application/json", "cache-control": `public, max-age=${ttl}` } })));
  return j;
}
const FF_RULES = [
  [/^CPI y\/y$/i, "USD", "US", "cpi", "美 CPI(전년비)"],
  [/^PPI y\/y$/i, "USD", "US", "ppi", "美 PPI(전년비)"],
  [/^PCE Price Index y\/y$/i, "USD", "US", "pce", "美 PCE 물가(전년비)"],
  [/^Unemployment Claims$/i, "USD", "US", "claims", "美 신규 실업수당 청구"],
  [/^Unemployment Rate$/i, "USD", "US", "unemp", "美 실업률"],
  [/^Non-Farm Employment Change$/i, "USD", "US", "nfp", "美 비농업 고용"],
  [/^(Advance|Prelim|Final) GDP q\/q$/i, "USD", "US", "gdp", "美 GDP(연율"],
  [/^Federal Funds Rate$/i, "USD", "US", "rate", "美 기준금리(연준)"],
  [/^BOJ Policy Rate$/i, "JPY", "JP", "rate", "日 기준금리(일본은행)"],
  [/^Main Refinancing Rate$/i, "EUR", "EU", "rate", "ECB 기준금리"],
];
async function ffEvents(ctx) {
  const out = [];
  for (const wk of ["thisweek", "nextweek"]) {
    let rows = [];
    try { rows = await cachedJSON(ctx, `ff-${wk}`, `https://nfs.faireconomy.media/ff_calendar_${wk}.json`, 3600); } catch { continue; }
    for (const x of rows || []) {
      const ru = FF_RULES.find((r) => r[1] === x.country && r[0].test(String(x.title || "").trim()));
      const ms = Date.parse(x.date);
      if (!ru || !Number.isFinite(ms)) continue;
      const t = Math.floor(ms / 60000);
      out.push({ t, cc: ru[2], k: ru[3], label: ru[3] === "gdp" ? `${ru[4]}, ${stage(ru[2], t)})` : ru[4], actual: null,
        forecast: x.forecast || null, previous: x.previous || null, note: null, src: "ForexFactory" });
    }
  }
  return out;
}
// 한은 결정 속보 제목에서 결과 읽기: '[속보] 한은, 기준금리 3.25%로 0.25%p 인상' → 3.25%, 인상 +0.25%p
function readDecision(titles) {
  for (const t of titles || []) {
    const v = /(\d\.\d{1,2})\s*%(?!p)/.exec(t), a = /인상|인하|동결/.exec(t);
    if (!v || !a) continue;
    const val = parseFloat(v[1]), step = /(\d\.\d{1,2})\s*%p/.exec(t), d = step ? parseFloat(step[1]) : 0.25;
    const prev = a[0] === "동결" ? val : a[0] === "인상" ? val - d : val + d;
    return { actual: val.toFixed(2) + "%", previous: prev.toFixed(2) + "%", note: a[0] === "동결" ? "동결" : `${a[0]} ${a[0] === "인상" ? "+" : "−"}${d.toFixed(2)}%p` };
  }
  return null;
}

async function day(dateStr, bust) {
  const r = await fetch(`https://api.nasdaq.com/api/calendar/economicevents?date=${dateStr}${bust ? "&_=" + Date.now() + bust : ""}`, {
    headers: { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", accept: "application/json", "accept-language": "en-US,en;q=0.9" },
    signal: AbortSignal.timeout(6000),
  });
  if (!r.ok) throw new Error(`Nasdaq HTTP ${r.status}`);
  const rows = ((await r.json()).data || {}).rows || [];
  return rows.map((x) => ({ ...x, _date: dateStr }));
}

function normalize(rows) {
  const groups = new Map();
  for (const x of rows) {
    const rule = RULES.find((ru) => ru.c === x.country && ru.re.test(String(x.eventName || "").trim()));
    if (!rule) continue;
    const t = toMinute(x._date, x.gmt);
    if (t == null) continue;
    const key = rule.cc + rule.k + t;
    if (!groups.has(key)) groups.set(key, { rule, t, rows: [] });
    groups.get(key).rows.push(x);
  }
  const out = [];
  for (const { rule, t, rows: g } of groups.values()) {
    let row = g[0];
    if (g.length > 1 && (rule.pick === "big" || rule.pick === "small")) {
      const mag = (r) => Math.abs(num(clean(r.previous)) ?? num(clean(r.actual)) ?? 0);
      row = g.slice().sort((a, b) => (rule.pick === "big" ? mag(b) - mag(a) : mag(a) - mag(b)))[0];
    }
    const actual = clean(row.actual), forecast = clean(row.consensus), previous = clean(row.previous);
    let label = rule.label;
    if (rule.k === "gdp") label += ", " + stage(rule.cc, t) + ")";
    let note = null;
    if (rule.k === "rate" && actual && previous) {
      const d = Math.round(((num(actual) ?? 0) - (num(previous) ?? 0)) * 100) / 100;
      note = d === 0 ? "동결" : d > 0 ? `인상 +${d.toFixed(2)}%p` : `인하 ${d.toFixed(2)}%p`;
    }
    out.push({ t, cc: rule.cc, k: rule.k, label, actual, forecast, previous, note, approx: rule.cc === "JP" && rule.k === "rate" });
  }
  return out.sort((a, b) => a.t - b.t);
}

// 한은·일본은행 금리 결정의 실제 발표 시각: 그날 네이버 뉴스에 실린 [속보]/[1보] 기사들의 '입력' 시각(기사 페이지에 초 단위로 박힘)을 모아
// 서로 다른 언론사 2곳 이상이 10분 안에 몰린 가장 이른 시각을 쓴다. 못 찾으면 일정표 시각 그대로.
// (2026-10-22 한은 동결: 연합·경향·아시아경제·뉴스1·뉴시스·마이데일리·중앙 7곳이 09:50:00~09:50:25.
//  RSS·검색 목록의 시각, 인포맥스 공개 사이트(약 2시간 늦게 게시), 기사 '수정' 시각은 틀리므로 쓰지 않는다.)
const CONFIRM = {
  KR: { q: "속보 한은 기준금리", who: /한은|한국은행|금통위/, what: /금리/, act: /동결|인상|인하/, before: 60, after: 240 },
  JP: { q: "속보 일본은행 금리", who: /일본은행|日銀|일은|BOJ/i, what: /금리/, act: /동결|인상|인하/, before: 180, after: 300 },
};
const UA = { "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36", "accept-language": "ko-KR,ko;q=0.9" };
const kstDate = (min) => new Date(min * 60000 + 9 * 3600e3).toISOString().slice(0, 10);

const isFlash = (cf, title) => /속보|1보/.test(title) && cf.who.test(title) && cf.what.test(title) && cf.act.test(title);

// 한은 의결문 공개: 결정 뒤 '만장일치'·'소수의견' 속보가 처음 실린 시각
// (2026-10-22 연합 10:31 '금통위, 만장일치로 기준금리 동결', 08-27 서울경제 10:34 '황건일 위원 동결 소수 의견').
// 이 속보는 1~2곳만 내는 날이 많아 1곳이어도 쓰고, 총재 기자간담회 발언 속보는 뺀다.
const STMT = {
  queries: [["속보 금통위 만장일치", [0, 2]], ["속보 금통위 소수의견", [0, 2]]],
  match: (t) => /속보|1보/.test(t) && /만장일치|소수\s?의견|\d\s*대\s*\d/.test(t) && /금통위|한은|한국은행|기준금리/.test(t) && !/총재|신현송|이창용|기자간담회/.test(t),
  minPress: 1, max: 8,
};
// 괄호에 넣을 내용: 다수 의견과 소수의견을 방향까지 — '인상 5 · 동결 2(황건일·이수형)', '만장일치 동결' (금통위원 7명 기준)
// act: 그날 결정(인상·인하·동결, 결정 속보에서 읽은 것). 소수의견 방향은 제목의 "'동결' 소수의견", "동결 소수의견 2명" 등에서 읽는다
// (2026-11-26: '[속보] 한은 금통위, 3.25% 인상에 황건일·이수형 위원 '동결' 소수의견', '[속보]금통위, 기준금리 인상 결정…동결 소수의견 2명').
function voteNote(titles, act) {
  const T = (titles || []).map((t) => t.replace(/['‘’"“”]/g, ""));
  const ACT = /동결|인상|인하/;
  if (!T.some((t) => /소수\s?의견|\d\s*대\s*\d/.test(t))) return T.some((t) => /만장일치/.test(t)) ? (act ? `만장일치 ${act}` : "만장일치") : null;
  let k = null, minAct = null, names = null;
  for (const t of T) {
    const v = /(\d)\s*대\s*(\d)/.exec(t);
    if (v && k == null) k = Math.min(+v[1], +v[2]);
    const c = /소수\s?의견[^\d]{0,8}(\d)\s*(?:명|인)|(\d)\s*(?:명|인)[^\d]{0,8}소수/.exec(t);
    if (c && k == null) k = +(c[1] || c[2]);
    const d = /(동결|인상|인하)\s*소수\s?의견/.exec(t) || /소수\s?의견[^.…]{0,12}?(동결|인상|인하)/.exec(t);
    if (d && !minAct) minAct = d[1];
    const nm = /([가-힣]{2,3}(?:\s*[·,]\s*[가-힣]{2,3})*)\s*위원(?!회)/.exec(t.replace(/금통위원?/g, " "));
    if (nm && !names) names = nm[1].split(/\s*[·,]\s*/);
  }
  if (k == null && names) k = names.length;
  if (k == null || k >= 7) return "소수의견";
  const maj = act || null, who = names && names.length === k ? `(${names.join("·")})` : "";
  if (maj && minAct && minAct !== maj) return `${maj} ${7 - k} · ${minAct} ${k}${who}`;
  return `${7 - k}대 ${k}${minAct ? ` · 소수 ${minAct}` : ""}${who}`;
}

// 네이버 뉴스 검색 → 제목으로 거른 기사만 열어 입력 시각을 모은다.
// 검색 결과 카드마다 '네이버뉴스' 링크 → 제목(.tit) 순서로 나온다. 오래된순 결과를 먼저 본다(첫 속보가 앞에 옴).
// 정확도순도 함께 본다: 오래된순만 보면 아침 '오늘 금통위…' 예고 기사가 첫 쪽을 채우는 날이 있다(2026-08-27).
// budget: 요청당 외부 호출 한도(무료 50회)를 나눠 쓰는 계산서. 모자라면 이번엔 건너뛰고 다음 요청에서 찾는다.
async function naverSearch(spec, ds, lo, hi, budget) {
  const d = ds.replace(/-/g, ".");
  const jobs = [];
  for (const [q, sorts] of spec.queries) for (const sort of sorts) jobs.push({ q, sort });
  if (budget.left < jobs.length + spec.max) return { skipped: true };
  budget.left -= jobs.length;
  const pages = await Promise.all(jobs.map(async ({ q, sort }) => {
    const url = `https://search.naver.com/search.naver?where=news&query=${encodeURIComponent(q)}&sort=${sort}&pd=3&ds=${d}&de=${d}`;
    const r = await fetch(url, { headers: UA, signal: AbortSignal.timeout(6000) });
    if (!r.ok) throw new Error(`네이버 검색 HTTP ${r.status}`);
    return { sort, h: await r.text() };
  }));
  pages.sort((x, y) => (y.sort === 2) - (x.sort === 2));
  const cand = new Map();
  for (const { h } of pages) {
    const links = [...h.matchAll(/https:\/\/n\.news\.naver\.com\/mnews\/article\/\d+\/\d+/g)].map((m) => [m.index, m[0]]);
    for (const m of h.matchAll(/data-heatmap-target="\.tit"><span[^>]*>(.*?)<\/span>/g)) {
      const title = m[1].replace(/<[^>]+>/g, "").replace(/&quot;/g, '"').replace(/&amp;/g, "&");
      let link = null;
      for (const [p, l] of links) { if (p < m.index && m.index - p < 4000) link = l; if (p > m.index) break; }
      if (link && spec.match(title) && !cand.has(link)) cand.set(link, title);
    }
  }
  // 제목 짝을 못 찾은 오래된순 링크도 자리가 남으면 연다(제목은 기사 페이지에서 다시 거른다)
  for (const { sort, h } of pages) if (sort === 2)
    for (const m of h.matchAll(/https:\/\/n\.news\.naver\.com\/mnews\/article\/\d+\/\d+/g)) if (cand.size < spec.max && !cand.has(m[0])) cand.set(m[0], "");
  const list = [...cand.keys()].slice(0, spec.max);
  budget.left -= list.length;
  const arts = await Promise.all(list.map(async (l) => {
    try {
      const h = await (await fetch(l, { headers: UA, signal: AbortSignal.timeout(5000) })).text();
      const t = /data-date-time="(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}):(\d{2})"/.exec(h);   // 입력 시각 (한국 시간)
      const ti = /<meta property="og:title" content="([^"]+)"/.exec(h);
      if (!t || !ti) return null;
      const sec = (Date.UTC(+t[1], t[2] - 1, +t[3], +t[4], +t[5], +t[6]) - 9 * 3600e3) / 1000;
      return { sec, title: ti[1].replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/&#39;/g, "'"), press: l.split("/")[5], url: l };
    } catch (err) { return { fail: l.split("/").slice(5).join("/") + " " + String((err && err.message) || err) }; }
  }));
  const fails = arts.filter((x) => x && x.fail).map((x) => x.fail);
  const ok = arts.filter((x) => x && !x.fail && spec.match(x.title) && x.sec / 60 >= lo && x.sec / 60 <= hi).sort((x, y) => x.sec - y.sec);
  for (const x of ok) {
    const press = new Set(ok.filter((y) => y.sec >= x.sec && y.sec - x.sec <= 600).map((y) => y.press));
    if (press.size >= spec.minPress) return { t: Math.floor(x.sec / 60), n: press.size, title: x.title, url: x.url, titles: ok.map((y) => y.title), checked: list.length, fails };
  }
  return { t: null, n: ok.length, checked: list.length, fails };
}

// 일본 GDP 실제치: Nasdaq 이 일본 지표 실제치를 반나절 넘게 비워 두는 날이 있다(2026-12-08 2차 속보: 08:50 발표, 10시 넘어도 빈칸).
// 그래서 발표 뒤에도 비어 있으면 그날 네이버 뉴스 검색 결과(제목·요약)에서 '일본 … GDP … 연율 … N% 감소/증가' 문장을 읽는다.
// 예: '일본 내각부가 발표한 … 3분기(7~9월) 연율 환산 실질 국내총생산(GDP) 확정치는 0.8% 감소해 속보치였던 0.1% 감소에서 하향'
// → '연율' 뒤 첫 숫자(0.8% 감소 → -0.8%). 기사 2곳 이상이 같은 값이면 그 값, 1곳뿐이면 그 값(다른 값과 갈리면 쓰지 않음).
function readJpGdp(html) {
  const text = html.replace(/<[^>]+>/g, " ").replace(/&nbsp;|&#\d+;|&[a-z]+;/g, " ").replace(/\s+/g, " ");
  const vals = [];
  for (const s of text.split(/(?<=다)\.\s|(?<=[.!?…])\s(?=[^\d])/)) {
    if (!/일본|日/.test(s) || !/GDP|국내총생산/.test(s)) continue;
    const i = s.indexOf("연율");
    if (i < 0) continue;
    const m = /(마이너스\s*)?([+\-−]?\d+(?:\.\d+)?)\s*%\s*(감소|증가|성장|역성장|하락|상승|위축)?/.exec(s.slice(i, i + 120));
    if (!m) continue;
    let v = parseFloat(m[2].replace("−", "-"));
    if (m[1] || /감소|역성장|하락|위축/.test(m[3] || "")) v = -Math.abs(v);
    vals.push(v.toFixed(1));
  }
  const cnt = {};
  for (const v of vals) cnt[v] = (cnt[v] || 0) + 1;
  const top = Object.entries(cnt).sort((a, b) => b[1] - a[1]);
  if (!top.length || (top.length > 1 && top[0][1] === top[1][1])) return null;
  return { v: top[0][0], n: top[0][1], all: vals.length };
}
async function jpGdpFromNews(ds, budget) {
  if (budget.left < 2) return { skipped: true };
  budget.left -= 2;
  const d = ds.replace(/-/g, ".");
  const pages = await Promise.all([0, 1].map(async (sort) => {
    const r = await fetch(`https://search.naver.com/search.naver?where=news&query=${encodeURIComponent("일본 GDP 연율")}&sort=${sort}&pd=3&ds=${d}&de=${d}`, { headers: UA, signal: AbortSignal.timeout(6000) });
    if (!r.ok) throw new Error(`네이버 검색 HTTP ${r.status}`);
    return r.text();
  }));
  const got = readJpGdp(pages.join(" "));
  return got ? { t: 1, ...got } : { t: null };
}

// 찾은 결과는 엣지 캐시에: 기사를 다 열어 보고 찾았으면 한 달, 일부 못 열었으면 1시간(더 이른 속보가 빠졌을 수 있음),
// 못 찾았으면 5분 뒤 다시(하루 지난 날은 하루 뒤). ?fresh=1 이면 캐시 없이.
async function lookup(ctx, name, fresh, at, run) {
  const key = new Request(`https://cache.usdkrw.local/${name}`);
  const hit = fresh ? null : await caches.default.match(key);
  if (hit) return hit.json();
  let res;
  try { res = await run(); } catch (err) { res = { t: null, error: String((err && err.message) || err) }; }
  if (res.skipped) return null;
  const old = Date.now() / 60000 - at > 1440;
  const ttl = res.t != null ? ((res.fails && res.fails.length) ? 3600 : 30 * 86400) : (old && !res.error ? 86400 : 300);
  ctx.waitUntil(caches.default.put(key, new Response(JSON.stringify(res), { headers: { "content-type": "application/json", "cache-control": `public, max-age=${ttl}` } })));
  return res;
}

export async function onRequestGet(ctx) {
  const u = new URL(ctx.request.url);
  const now = Math.floor(Date.now() / 60000);
  const to = Math.min(+(u.searchParams.get("to") || now + 1440), now + 14 * 1440);
  const from = Math.max(+(u.searchParams.get("from") || now - 1440), to - 8 * 1440); // Cloudflare 무료 한도(요청당 외부 호출 50회) 때문에 최대 8일
  // 필요한 Nasdaq 날짜: 구간의 KST 날짜 앞뒤로 하루씩 넉넉히 (Nasdaq 날짜는 동부시간 +1일)
  const dates = [];
  for (let m = from - 1440; m <= to + 2 * 1440; m += 1440) {
    const ds = new Date(m * 60000 + 9 * 3600e3).toISOString().slice(0, 10);
    if (!dates.includes(ds)) dates.push(ds);
  }
  const cache = caches.default;
  let misses = 0;
  const ckey = (name) => new Request(`https://cache.usdkrw.local/${name}`);
  const put = (name, rows, ttl) => ctx.waitUntil(cache.put(ckey(name), new Response(JSON.stringify(rows), { headers: { "content-type": "application/json", "cache-control": `public, max-age=${ttl}` } })));
  const list = dates.slice(0, 12);
  const got = await Promise.all(list.map(async (ds) => {
    const hit = await cache.match(ckey(`nasdaq-${ds}`));
    if (hit) return { ds, rows: await hit.json() };
    misses++;
    try { return { ds, rows: await day(ds), fresh: true }; } catch (e) { return { ds, error: String((e && e.message) || e) }; }
  }));
  // Nasdaq 은 '오늘' 날짜를 물으면 서버에 따라 다음 날 내용을 그대로 돌려줄 때가 있다(2026-10-22: date=10-22 가 10-23 과 똑같이 와서 한은 금리 결정이 빠짐).
  // 다음 날과 똑같으면 틀린 것으로 보고 두 번까지 다시 받고, 그래도 같으면 마지막으로 맞았던 사본을 쓴다. 맞는 것만 캐시.
  const sig = (rows) => rows.map((r) => `${r.gmt}|${r.country}|${r.eventName}`).join("~");
  const nextDs = (ds) => new Date(Date.parse(ds + "T00:00:00Z") + 86400e3).toISOString().slice(0, 10);
  const same = (g) => { const n = got.find((x) => x.ds === nextDs(g.ds)); return !!(g.rows && n && n.rows && g.rows.length >= 5 && sig(g.rows) === sig(n.rows)); };
  for (const g of got) {
    if (!same(g)) continue;
    g.fresh = false; g.rows = null;
    for (let k = 1; k <= 2 && !g.rows; k++) {
      misses++;
      try { const rows = await day(g.ds, k); if (sig(rows) !== sig(got.find((x) => x.ds === nextDs(g.ds)).rows)) { g.rows = rows; g.fresh = true; } } catch {}
    }
    if (!g.rows) {
      const good = await cache.match(ckey(`nasdaq-good-${g.ds}`));
      if (good) g.rows = await good.json(); else g.error = "Nasdaq 이 다음 날 내용을 보냄";
    }
  }
  for (const g of got) if (g.fresh && g.rows) {
    // 지난 날짜는 1일, 오늘·앞으로는 2분 캐시 (발표 직후 실제치가 들어옴). 맞았던 사본은 1주일
    put(`nasdaq-${g.ds}`, g.rows, g.ds < kstNow().date ? 86400 : 120);
    put(`nasdaq-good-${g.ds}`, g.rows, 7 * 86400);
  }
  const results = got.map((g) => (g.rows ? g.rows.map((x) => ({ ...x, _date: g.ds })) : [{ _error: g.error, _date: g.ds }]));
  const errors = results.flat().filter((x) => x._error).map((x) => x._date + " " + x._error);
  const events = normalize(results.flat().filter((x) => !x._error)).filter((e) => e.t >= from - 240 && e.t <= to + 240);
  // 금리 결정 실제 시각(+한은 의결문 공개)을 차례로 확인. 점검용: ?fresh=1 이면 캐시 없이 다시 찾고 과정(_check)을 보여 줌
  const fresh = u.searchParams.has("fresh") && (await isAdmin(ctx));   // 점검용은 관리자만(아무나 쓰면 외부 호출을 마구 일으킴)
  const nasdaqEmpty = results.flat().filter((x) => !x._error).length === 0;
  let used = 0;
  try {
    used++;
    const fc = await cachedJSON(ctx, "rate-schedule", `${u.origin}/rates/data/forecast.json`, 3600);
    const add = (cc, t, label) => {
      if (t < from - 240 || t > to + 240 || events.some((e) => e.cc === cc && e.k === "rate" && Math.abs(e.t - t) < 720)) return;
      events.push({ t, cc, k: "rate", label, actual: null, forecast: null, previous: null, note: null, approx: true, src: "회의 일정표" });
    };
    for (const ds of (fc && fc.mpc_dates) || []) add("KR", Date.parse(ds + "T10:00:00+09:00") / 60000, "한은 기준금리");
    for (const ds of (fc && fc.fomc_dates) || []) {
      const [y, m, d] = ds.split("-").map(Number), off = nyOffset(Date.UTC(y, m - 1, d, 12));
      add("US", (Date.UTC(y, m - 1, d, 14) - off * 3600e3) / 60000, "美 기준금리(연준)");   // 결정 발표 미국 동부 14:00
    }
  } catch (err) { errors.push("회의 일정표 못 받음: " + String((err && err.message) || err)); }
  {   // Nasdaq 이 빠뜨린 날(일부 날짜만 빌 때도 있음)도 채우도록 늘 합친다. 같은 지표가 이미 있으면 넣지 않음
    used += 2;
    for (const e of await ffEvents(ctx))
      if (e.t >= from - 240 && e.t <= to + 240 && !events.some((x) => x.cc === e.cc && x.k === e.k && Math.abs(x.t - e.t) < 720)) events.push(e);
  }
  const budget = { left: 48 - misses - used };
  for (const e of events.slice()) {
    const cf = CONFIRM[e.cc];
    if (!cf || e.k !== "rate" || now < e.t - cf.before) continue;
    const ds = kstDate(e.t), sched = e.t;
    const c = await lookup(ctx, `confirm-v5-${e.cc}-${ds}`, fresh, sched,
      () => naverSearch({ queries: [[cf.q, [0, 2]]], match: (t) => isFlash(cf, t), minPress: 2, max: 12 }, ds, sched - cf.before, sched + cf.after, budget));
    if (c && fresh) e._check = c;
    if (c && c.t != null && e.cc === "KR" && e.actual == null) { const rd = readDecision(c.titles || [c.title]); if (rd) Object.assign(e, rd); }
    if (c && c.t != null) { e.ts = e.t; e.t = c.t; e.approx = false; e.tsrc = `언론 ${c.n}곳 첫 속보`; e.turl = c.url; }
    else if (c && c.error) errors.push(e.cc + " 발표 시각 확인 실패: " + c.error);
    if (e.cc === "KR" && now >= e.t + 10) {
      const st = await lookup(ctx, `stmt-v2-KR-${ds}`, fresh, e.t, () => naverSearch(STMT, ds, e.t + 5, e.t + 180, budget));
      if (st && st.t != null) {
        const note = voteNote(st.titles || [st.title], (/인상|인하|동결/.exec(e.note || "") || [])[0]);
        events.push({ t: st.t, cc: "KR", k: "stmt", label: "한은 의결문 공개", actual: null, forecast: null, previous: null, note, info: true,
          tsrc: `언론 ${st.n}곳 첫 속보`, turl: st.url, ...(fresh ? { _check: st } : {}) });
      } else if (st && st.error) errors.push("KR 의결문 확인 실패: " + st.error);
    }
  }
  for (const e of events) {   // 일본 GDP: Nasdaq 실제치가 비면 뉴스에서(발표 10분 뒤부터, 사흘 안)
    if (e.cc !== "JP" || e.k !== "gdp" || e.actual || now < e.t + 10 || now > e.t + 3 * 1440) continue;
    const ds = kstDate(e.t);
    const g = await lookup(ctx, `jpgdp-v1-${ds}`, fresh, e.t, () => jpGdpFromNews(ds, budget));
    if (g && fresh) e._check = g;
    if (g && g.v != null) { e.actual = g.v + "%"; e.asrc = `언론 보도 ${g.n}건`; }
    else if (g && g.error) errors.push("日 GDP 실제치 확인 실패: " + g.error);
  }
  for (let i = events.length - 1; i >= 0; i--) if (events[i].t < from || events[i].t > to) events.splice(i, 1);
  events.sort((a, b) => a.t - b.t);
  const diag = fresh ? { nasdaq: list.map((ds, i) => [ds, results[i].length, results[i].filter((x) => x.country === "South Korea").map((x) => `${x.gmt} ${x.eventName} ${x.actual}`)]), budget: budget.left, misses } : undefined;
  return new Response(JSON.stringify({ diag, updated: kstNow().iso, source: (nasdaqEmpty ? "ForexFactory 주간 캘린더(Nasdaq 캘린더가 비어 대신 씀, 실제치 없음) · 금리 결정 일정은 회의 일정표 · " : "Nasdaq 경제 캘린더(빠진 날은 ForexFactory) · ") + "한은·일본은행 결정 시각과 한은 의결문 공개 시각은 언론 첫 속보(네이버 뉴스 입력 시각)", from, to, errors, events }), {
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "access-control-allow-origin": "*" },
  });
}
export const onRequestOptions = options;
