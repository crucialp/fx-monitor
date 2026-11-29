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

export default {
  async scheduled(event, env) {
    const m = Math.floor((event.scheduledTime || Date.now()) / 60000);
    const [vals, yq] = await Promise.all([Promise.all(CURS.map(live)), Promise.all(YSYM.map((y) => yquote(y, m)))]);
    const st = env.DB.prepare("INSERT OR REPLACE INTO fx_backup (cur, m, v) VALUES (?, ?, ?)");
    const batch = [];
    CURS.forEach((c, i) => { if (vals[i] !== null) batch.push(st.bind(c, m, vals[i])); });
    YSYM.forEach((y, i) => { if (yq[i]) batch.push(st.bind("Y:" + y, yq[i][0], yq[i][1])); });
    if (m % 60 === 7) batch.push(env.DB.prepare("DELETE FROM fx_backup WHERE m < ?").bind(m - 5 * 1440));
    if (batch.length) await env.DB.batch(batch);
    // 앱 환율 알림(목표 환율·급변·아침 요약) 확인·발송 — 기록이 먼저, 알림 실패는 기록에 영향 없게
    try { await runAlerts(env, m); } catch (e) { console.log("alerts 실패: " + (e && e.message || e)); }
    if (m % 1440 === 1000) await sweepSubs(env, m).catch(() => {});
  },
};
