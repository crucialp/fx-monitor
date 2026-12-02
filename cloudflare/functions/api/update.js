// '업데이트' 버튼: 환율(매매기준율, fx-monitor update.yml)·금리(rate-monitor update.yml) 수집 작업을 지금 바로 실행한다.
// GitHub 토큰은 금리 모니터 Worker 에만 있고, 여기서는 서비스 바인딩 RATEW(Worker 의 Dispatch RPC)로 부탁만 한다.
// 장중 시세·브리핑·뉴스는 원래 열 때마다 1~2분 캐시로 새로 받으므로 따로 할 일이 없다.
// 연타 방지: 누구든 한 번 누르면 10분 동안 다시 못 누른다(KV upd-last). ECOS 호출 제한(3분 300회) 보호도 겸함.
// 기관 전망 리서치(2026-12-02 사용자 결정 "관리자만 누르고 승인 후 반영"): 관리자 쿠키가 있을 때만
//   POST ?job=research → fx-monitor research.yml(Claude 무인 리서치) → research/날짜 브랜치(초안, 요약은 커밋 메시지)
//   POST ?job=approve&n=브랜치 / ?job=reject&n=브랜치 → 초안 합치기(main 반영) / 닫기. 하루 3회 실행 제한(KV rsch-날짜).
import { isAdmin } from "../../lib/auth.js";
import { json, kstNow, options } from "../../lib/common.js";

const COOL = 10 * 60e3;
const OK_ORIGIN = /^https:\/\/((\w+\.)?fx-monitor\.pages\.dev|crucialp\.github\.io)$/;

async function last(env) {
  try { return JSON.parse((await env.KV.get("upd-last")) || "null"); } catch { return null; }
}

async function runs(env) {
  // 상태는 15초 캐시(방문자마다 GitHub API 를 부르지 않게)
  const key = new Request("https://cache.usdkrw.local/upd-status-v1");
  const hit = await caches.default.match(key);
  if (hit) return hit.json();
  let st = null;
  try { st = await env.RATEW.status(); } catch (e) { st = { error: String(e).slice(0, 120) }; }
  await caches.default.put(key, new Response(JSON.stringify(st), { headers: { "cache-control": "public, max-age=15" } }));
  return st;
}

export const onRequestGet = async (ctx) => {
  const { env } = ctx, l = await last(env), now = Date.now(), body = { now, last: l, wait: l ? Math.max(0, l.at + COOL - now) : 0, runs: await runs(env) };
  if (await isAdmin(ctx)) {
    body.admin = true;
    try { body.research = await env.RATEW.researchStatus(); } catch (e) { body.research = { error: String(e).slice(0, 120) }; }
  }
  return json(body);
};

const RMAX = 3;
async function adminJob(ctx, job) {
  const { env, request } = ctx;
  if (!(await isAdmin(ctx))) return json({ ok: false, error: "admin only" }, 403);
  if (job === "research") {
    const k = "rsch-" + kstNow().date, n = +((await env.KV.get(k)) || 0);
    if (n >= RMAX) return json({ ok: false, error: `오늘은 ${RMAX}번 실행해서 더 못 합니다` }, 429);
    const st = await env.RATEW.researchStatus().catch(() => ({}));
    if (st.run && st.run.status !== "completed") return json({ ok: false, error: "이미 리서치가 진행 중입니다" }, 409);
    if (st.pr) return json({ ok: false, error: "승인 대기 중인 초안이 있습니다. 먼저 승인하거나 거절하세요" }, 409);
    await env.KV.put(k, String(n + 1), { expirationTtl: 2 * 86400 });
    const code = await env.RATEW.research();
    return json({ ok: code === 204, status: code }, code === 204 ? 200 : 502);
  }
  if (job === "approve" || job === "reject") {
    const n = new URL(request.url).searchParams.get("n");
    if (!/^research\/[\w-]+$/.test(n || "")) return json({ ok: false, error: "n" }, 400);
    const r = await env.RATEW.decide(n, job === "approve");
    return json(r, r.ok ? 200 : 502);
  }
  return json({ ok: false, error: "job" }, 400);
}

export const onRequestPost = async (ctx) => {
  const { request, env } = ctx;
  const o = request.headers.get("origin");
  if (o && !OK_ORIGIN.test(o)) return json({ ok: false, error: "origin" }, 403);
  const job = new URL(request.url).searchParams.get("job");
  if (job) return o && OK_ORIGIN.test(o) ? adminJob(ctx, job) : json({ ok: false, error: "origin" }, 403);   // 관리자 작업은 출처 필수
  const l = await last(env), now = Date.now();
  if (l && now - l.at < COOL) return json({ ok: false, last: l, wait: l.at + COOL - now }, 409);
  const rec = { at: now, kst: kstNow().iso.replace("T", " ") };
  await env.KV.put("upd-last", JSON.stringify(rec), { expirationTtl: 86400 });
  let r;
  try { r = await env.RATEW.run(); } catch (e) { return json({ ok: false, error: "dispatch " + String(e).slice(0, 120) }, 502); }
  await caches.default.delete(new Request("https://cache.usdkrw.local/upd-status-v1"));
  const ok = r.fx === 204 && r.rates === 204;
  return json({ ok, last: rec, dispatched: r }, ok ? 200 : 502);
};

export const onRequestOptions = options;
