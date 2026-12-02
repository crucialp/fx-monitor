// 기관 전망 자동 리서치의 승인 칸(관리자 전용). 2026-12-02 사용자: "업데이트 버튼은 없애고 전망은 자동으로".
// - 리서치 실행은 금리 모니터 Worker 의 예약 실행(평일 KST 09·13·18시)이 fx-monitor research.yml 을 돌린다.
//   결과는 research/날짜 브랜치(초안, 요약은 커밋 메시지).
// - 여기서는 관리자(/admin 로그인 쿠키)에게 상태·초안을 보여 주고, POST ?job=approve|reject&n=브랜치 로 합치기/버리기.
//   GitHub 토큰은 Worker 에만 있고 서비스 바인딩 RATEW(Dispatch RPC)로 부탁만 한다.
// - 실시간 시세·브리핑·뉴스·매매기준율·금리 수집은 원래 자동이라 여기서 하지 않는다(예전 공개 '업데이트' 버튼은 삭제).
import { isAdmin } from "../../lib/auth.js";
import { json, options } from "../../lib/common.js";

const OK_ORIGIN = /^https:\/\/((\w+\.)?fx-monitor\.pages\.dev|crucialp\.github\.io)$/;

export const onRequestGet = async (ctx) => {
  if (!(await isAdmin(ctx))) return json({ admin: false });
  let research;
  try { research = await ctx.env.RATEW.researchStatus(); } catch (e) { research = { error: String(e).slice(0, 120) }; }
  // 화면에 GitHub 주소를 내보내지 않는다(사용자 요청: 조회 사이트에서 GitHub 연결 숨김)
  if (research.run) delete research.run.url;
  if (research.pr) delete research.pr.files;
  return json({ admin: true, research });
};

export const onRequestPost = async (ctx) => {
  const { request, env } = ctx;
  const o = request.headers.get("origin");
  if (!o || !OK_ORIGIN.test(o)) return json({ ok: false, error: "origin" }, 403);
  if (!(await isAdmin(ctx))) return json({ ok: false, error: "admin only" }, 403);
  const u = new URL(request.url), job = u.searchParams.get("job"), n = u.searchParams.get("n");
  if (job !== "approve" && job !== "reject") return json({ ok: false, error: "job" }, 400);
  if (!/^research\/[\w-]+$/.test(n || "")) return json({ ok: false, error: "n" }, 400);
  const r = await env.RATEW.decide(n, job === "approve");
  return json(r, r.ok ? 200 : 502);
};

export const onRequestOptions = options;
