// /contact/* — 접속한 나라(Cloudflare 가 요청마다 알려 주는 cf.country)로 문의 화면 언어를 정한다.
// 언어 고르는 칸은 두지 않는다(사용자 2026-11-30: "언어 선택 말고 국가 위치별로, 대표적인 나라만").
//  한국 → 한국어 / 일본 → 日本語 / 중국 → 简体中文 / 대만·홍콩·마카오 → 繁體中文 / 그 밖의 모든 나라 → English
//  예외: 브라우저 첫 언어가 한국어면 어느 나라에서든 한국어(해외 거주 한국인), 한국 안에서 브라우저가 영·일·중이면 그 언어(국내 외국인).
// 화면 글자 바꾸기는 public/contact/i18n.js 가 한다. 여기서는 <html lang> 만 정해 준다.
// ver2(fx-monitor-v2)도 이 파일을 그대로 쓴다(v2/functions/contact/_middleware.js).
const BY_CC = { KR: "ko", JP: "ja", CN: "zh-Hans", TW: "zh-Hant", HK: "zh-Hant", MO: "zh-Hant" };

export function pickLang(cc, acceptLang) {
  const first = String(acceptLang || "").split(",")[0].split(";")[0].trim().toLowerCase();
  const prim = first.split("-")[0];
  if (prim === "ko") return "ko";
  if (cc === "KR") {
    if (prim === "en") return "en";
    if (prim === "ja") return "ja";
    if (prim === "zh") return /-(tw|hk|mo|hant)\b/.test(first) ? "zh-Hant" : "zh-Hans";
    return "ko";
  }
  return BY_CC[cc] || "en";
}

export async function onRequest(ctx) {
  const res = await ctx.next();
  if (!/text\/html/i.test(res.headers.get("content-type") || "")) return res;
  const req = ctx.request;
  const lang = pickLang((req.cf && req.cf.country) || "", req.headers.get("accept-language"));
  const out = new HTMLRewriter().on("html", {
    element(e) {
      e.setAttribute("lang", lang);
      if (lang !== "ko") e.setAttribute("class", ((e.getAttribute("class") || "") + " i18n").trim());   // 글자를 바꾸기 전 한국어가 잠깐 보이지 않게(i18n.js 가 지움)
    },
  }).transform(res);
  const r = new Response(out.body, out);
  r.headers.delete("etag");                                   // 나라마다 다른 화면이라 예전 판을 304 로 다시 쓰지 않게
  r.headers.set("cache-control", "private, no-cache");
  r.headers.append("vary", "accept-language");
  return r;
}
