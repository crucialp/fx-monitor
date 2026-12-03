import { runAlerts, sweepSubs } from "./alerts.js";

// 1분마다 Wise 시장 중간 환율(USD·JPY·EUR → KRW)과 Yahoo 현재가(Y:KRW=X·Y:JPY=X·Y:EURUSD=X)를 D1 fx_backup 에 기록. 5일 지난 기록은 매시 7분에 지운다.
// 이어서 앱(/app/) 환율 알림 조건을 확인해 보낸다(alerts.js, Secret VAPID_PRIVATE).
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)";
const CURS = ["USD", "JPY", "EUR"];

// rates/live 는 Workers 에서 값이 안 와서(2026-11-19 확인) history+live 의 마지막 항목(= 지금 값)을 쓴다.
async function live(src) {
  let why = "";
  for (let i = 0; i < 2; i++) {
    try {
      const r = await fetch(`https://wise.com/rates/history+live?source=${src}&target=KRW&length=1&resolution=hourly&unit=day`, {
        headers: { "user-agent": UA, accept: "application/json" }, signal: AbortSignal.timeout(8000),
      });
      if (!r.ok) { why = "HTTP " + r.status; continue; }
      const a = await r.json(), x = Array.isArray(a) && a[a.length - 1];
      if (x && Number.isFinite(x.value) && x.value > 0) return x.value;
      why = "빈 응답";
    } catch (e) { why = String(e && e.message || e); }
  }
  console.log(`wise ${src} 실패: ${why}`);
  return null;
}

// Yahoo 현재가(차트 meta 의 regularMarketPrice): 월요일 아침처럼 Yahoo 1분 차트 자료가 비어 있어도 현재가는 매분 바뀐다(2026-11-30 확인).
// 그 값을 '시세 시각' 분으로 기록해 두면 /api/intraday 가 Wise 보다 먼저 이것으로 빈칸을 채운다(같은 Yahoo 시세라 진한 선).
const YSYM = ["KRW=X", "JPY=X", "EURUSD=X"];
async function yquote(sym, m) {
  for (const h of ["query1", "query2"]) {
    try {
      const r = await fetch(`https://${h}.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=1d&range=1d`, {
        headers: { "user-agent": UA, accept: "application/json" }, signal: AbortSignal.timeout(6000),
      });
      if (!r.ok) continue;
      const meta = (await r.json()).chart.result[0].meta, at = Math.floor(meta.regularMarketTime / 60), v = meta.regularMarketPrice;
      if (Number.isFinite(v) && v > 0 && m - at <= 10 && at <= m + 1) return [at, v];
      return null;   // 오래된 값(주말 등)은 기록하지 않음
    } catch {}
  }
  return null;
}

// TradingView 공개 스캐너 현재가(로그인·특수 헤더 없이 받는 공개 시세): 같은 ICE 시세(FX_IDC)와 다른 회사 시세(IG)·주요 통화(FX:)를 매분 기록.
// 2026-11-30 월요일 아침 Yahoo·Wise 가 평평할 때 Investing.com 은 매분 움직였음 → 다른 회사 호가로 빈칸을 메우려는 것.
// 스캐너 값에는 시각이 없어 기록 분 = 받은 분. FX:USDKRW·페퍼스톤 등은 멈춰 있어 쓰지 않는다(2026-11-30 확인).
const TSYM = ["FX_IDC:USDKRW", "IG:USDKRW", "FX:USDJPY", "FX:EURUSD"];
async function tvq() {
  try {
    const r = await fetch("https://scanner.tradingview.com/forex/scan", {
      method: "POST", headers: { "user-agent": UA, "content-type": "application/json" }, signal: AbortSignal.timeout(6000),
      body: JSON.stringify({ symbols: { tickers: TSYM }, columns: ["close"] }),
    });
    if (!r.ok) return [];
    return ((await r.json()).data || []).filter((x) => Number.isFinite(x.d[0]) && x.d[0] > 0).map((x) => [x.s, x.d[0]]);
  } catch { return []; }
}

export default {
  async scheduled(event, env) {
    const m = Math.floor((event.scheduledTime || Date.now()) / 60000);
    const [vals, yq, tq] = await Promise.all([Promise.all(CURS.map(live)), Promise.all(YSYM.map((y) => yquote(y, m))), tvq()]);
    const st = env.DB.prepare("INSERT OR REPLACE INTO fx_backup (cur, m, v) VALUES (?, ?, ?)");
    const batch = [];
    CURS.forEach((c, i) => { if (vals[i] !== null) batch.push(st.bind(c, m, vals[i])); });
    YSYM.forEach((y, i) => { if (yq[i]) batch.push(st.bind("Y:" + y, yq[i][0], yq[i][1])); });
    for (const [sym, v] of tq) batch.push(st.bind("T:" + sym, m, v));
    // 5일 지난 기록 삭제: 심볼마다 기본 키(cur, m) 범위로 지운다(표 전체를 훑지 않음, m 색인 없이 — 색인은 쓰기량을 1.4배로 늘려 12/04 뺌)
    if (m % 60 === 7) { const del = env.DB.prepare("DELETE FROM fx_backup WHERE cur = ? AND m < ?");
      for (const c of [...CURS, ...YSYM.map((y) => "Y:" + y), ...TSYM.map((t) => "T:" + t)]) batch.push(del.bind(c, m - 5 * 1440)); }
    if (batch.length) await env.DB.batch(batch);
    // 앱 환율 알림(목표 환율·급변·아침 요약) 확인·발송 — 기록이 먼저, 알림 실패는 기록에 영향 없게
    try { await runAlerts(env, m); } catch (e) { console.log("alerts 실패: " + (e && e.message || e)); }
    if (m % 1440 === 1000) await sweepSubs(env, m).catch(() => {});
  },
};
