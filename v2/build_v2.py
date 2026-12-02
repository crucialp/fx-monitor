"""ver2(상업용 시안) 사이트 만들기 → v2/dist/

지금 운영 중인 사이트(docs/index.html, 금리 모니터 docs/index.html)를 바탕으로, 광고를 붙이는 상업 사이트가 될 때
약관상 바꿔야 하는 부분만 바꾼 시안을 만든다(2026-10-26 약관 점검 결과).
  - 장중 시세(Yahoo)·지표 일정(Nasdaq)·월요일 보충(Wise)·결정 시각 확인(네이버) → TradingView 위젯(공개 사이트 무료, 표시 유지)
  - 뉴스 자동 목록(연합뉴스 RSS: 비상업 용도만 허용) → 언론사·포털 링크 모음
  - 기관 전망: 연합인포맥스 월례 설문·블룸버그·한경·로이터 집계 제외, 기관이 직접 공개한 수치만(평균 다시 계산)
  - 광고 자리(예시), 개인정보처리방침 페이지, 검색 노출 막음(시안)
실행: python v2/build_v2.py   배포: cd v2 && npx wrangler pages deploy --branch main --commit-dirty=true
"""
import json
import re
import shutil
import subprocess
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
RATE_REPO = Path(r"C:/Users/박도담/rate-monitor")
OUT = ROOT / "v2" / "dist"
sys.path.insert(0, str(ROOT / "scripts"))
import forecast_build as FB   # 본 사이트 원/달러 전망 생성기(build 함수)
LIVE = "https://fx-monitor.pages.dev"
QL = ["4Q26", "1Q27", "2Q27", "3Q27", "4Q27"]


def rep(s, a, b, cnt=1):
    assert s.count(a) == cnt, (a[:90], s.count(a))
    return s.replace(a, b)


def cut(s, start, end, include_end=True):
    a = s.index(start)
    b = s.index(end, a) + (len(end) if include_end else 0)
    return a, b


def fmt(v):
    return f"{round(v):,}"


# ------------------------------------------------------------------ 공통 조각
V2CSS = """<style>
.v2bar{background:#1c3d8f;color:#fff;font-family:'Pretendard Variable',Pretendard,'Malgun Gothic',system-ui,sans-serif;font-size:13px;line-height:1.5}
.v2bar-in{max-width:1180px;margin:0 auto;padding:8px 16px;display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline}
.v2bar b{font-weight:700}
.v2bar a{color:#fff;text-decoration:underline}
.v2bar details{flex-basis:100%}
.v2bar summary{cursor:pointer;color:#dfe6ff}
.v2bar ul{margin:6px 0 4px;padding-left:18px}
.v2bar li{margin:2px 0}
.adslot{display:grid;place-items:center;min-height:90px;margin:18px auto;max-width:1180px;border:1px solid #c9cdd5;border-radius:6px;
  background:repeating-linear-gradient(135deg,rgba(120,120,120,.06) 0 12px,rgba(120,120,120,.0) 12px 24px);color:#8a8f99;
  font-family:'Pretendard Variable',Pretendard,'Malgun Gothic',system-ui,sans-serif;font-size:12.5px;text-align:center;padding:8px}
.adslot b{display:block;font-size:13px;color:#6b7280}
.v2note{border:1px solid #c9cdd5;border-radius:8px;padding:12px 14px;background:rgba(28,61,143,.05);font-size:13.5px;line-height:1.6}
.v2note b{font-weight:600}
.tvbox{border:1px solid var(--rule,#e3e5ea);border-radius:6px;overflow:hidden;background:var(--surface,#fff)}
.tradingview-widget-copyright{font-size:12px;text-align:right;margin:4px 2px 0;color:var(--muted,#6b7280)}
.tradingview-widget-copyright a{color:inherit;text-decoration:none}.tradingview-widget-copyright .blue-text{color:#2962ff}
</style>
"""
def v2bar(here):
    return V2CSS   # 안내 막대 없음 — 스타일만


def ad(label="광고"):
    return f'<div class="adslot" role="complementary" aria-label="광고"><div><b>{label}</b></div></div>'


def side_ads(w, top=56):
    # 양옆 세로 광고(스크롤해도 따라오는 고정 칸). 본문(최대 폭 w)을 가리지 않게 자리가 있을 때만 보인다:
    # 300×600(하프 페이지) 이 들어가면 300, 아니면 160×600(와이드 스카이스크래퍼), 그보다 좁은 화면은 숨김.
    gap, edge = 24, 16
    bp1, bp2 = w + 2 * (160 + gap + edge), w + 2 * (300 + gap + edge)
    half = w // 2
    return f"""<style>
.v2side{{display:none}}
@media (min-width:{bp1}px){{
  .v2side{{display:block;position:fixed;top:{top}px;z-index:4;width:160px}}
  .v2side.l{{left:calc(50% - {half}px - {gap}px - 160px)}}
  .v2side.r{{right:calc(50% - {half}px - {gap}px - 160px)}}
  .v2side .adslot{{min-height:600px;margin:0}}
  .v2side .s300{{display:none}}
}}
@media (min-width:{bp2}px){{
  .v2side{{width:300px}}
  .v2side.l{{left:calc(50% - {half}px - {gap}px - 300px)}}
  .v2side.r{{right:calc(50% - {half}px - {gap}px - 300px)}}
  .v2side .s160{{display:none}}.v2side .s300{{display:inline}}
}}
</style>
<div class="v2side l"><div class="adslot" role="complementary" aria-label="광고"><div><b>측면 광고</b><span class="s160">160×600</span><span class="s300">300×600</span></div></div></div>
<div class="v2side r"><div class="adslot" role="complementary" aria-label="광고"><div><b>측면 광고</b><span class="s160">160×600</span><span class="s300">300×600</span></div></div></div>
"""


TV_ADV = """<div class="tvbox" style="height:560px"><div class="tradingview-widget-container" style="height:100%"><div class="tradingview-widget-container__widget" style="height:100%"></div>
<script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" async>
{"autosize":true,"symbol":"FX_IDC:USDKRW","interval":"1","timezone":"Asia/Seoul","theme":"light","style":"2","locale":"kr","allow_symbol_change":false,"hide_side_toolbar":true,"calendar":false,"support_host":"https://www.tradingview.com"}
</script></div></div>"""
TV_QUOTE = """<div class="tradingview-widget-container"><div class="tradingview-widget-container__widget"></div>
<script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-single-quote.js" async>
{"symbol":"FX_IDC:USDKRW","width":"100%","isTransparent":true,"colorTheme":"light","locale":"kr"}
</script></div>"""
TV_CAL = """<div class="tvbox" style="height:560px"><div class="tradingview-widget-container" style="height:100%"><div class="tradingview-widget-container__widget"></div>
<script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-events.js" async>
{"colorTheme":"light","isTransparent":false,"width":"100%","height":"560","locale":"kr","importanceFilter":"0,1","countryFilter":"us,kr,jp,eu"}
</script></div></div>"""


# ================================================================== 환율 조회 ver2
# ================================================================== 원/달러 기관 전망(ver2)
def v2_usd(D):
    """본 사이트 forecast/usd.json → ver2 용 데이터. 설문(svy) 행·자료를 빼고 같은 기관 자체 보고서(own)를 넣는다."""
    D = json.loads(json.dumps(D))
    own = D.get("own", [])
    names = {r["n"] for r in own}
    svy_urls = {u for r in D["inst"] + D["excluded"] if r.get("svy") for _, u in r["src"]}
    svy_urls -= {u for r in own for _, u in r["src"]}   # 설문 행에 같이 적힌 자체 보고서 링크(KB국민 11/28)는 남긴다
    D["inst"] = [r for r in D["inst"] if not r.get("svy") and r["n"] not in names] + [{k: v for k, v in r.items() if k != "ex"} for r in own]
    exn = {r["ex"] for r in own if r.get("ex")}
    D["excluded"] = [e for e in D["excluded"] if not e.get("svy") and e["n"] not in exn]
    for g in ("foreign", "domestic"):
        for v in D[g]["views"]:
            v.update(v.pop("v2", {}))
            v["src"] = [x for x in v["src"] if x[1] not in svy_urls]
    D["domestic"]["foot"] = []
    no_svy = lambda t: "설문" not in t and "#aggregates" not in t
    sent = lambda t: " ".join(x for x in re.split(r"(?<=\.) ", t) if no_svy(x))   # 설문 이야기 문장만 빼기
    for k in ("up", "down"):
        D["now"][k] = [sent(t) for t in D["now"][k]]
    D["aggNotes"] = [x for x in (sent(t) for t in D.get("aggNotes", [])) if x]
    D["next"] = [t for t in D["next"] if no_svy(t)]
    D["notes"] = [t for t in D["notes"] if no_svy(t) and "국내" not in t]   # 국내 평균 숫자를 말하는 해설은 v2_text 가 새로
    D["method"] = [t.replace("견해 표·기타 집계에만", "견해 표에만") for t in D["method"] if no_svy(t) or t.startswith("<b>기준이 섞여")]   # 기준 줄은 v2_text 가 다시 씀
    D["method"] = ["<b>집계치 분리.</b> 블룸버그 컨센서스는 공개 보고서가 인용한 값을 비교용으로만 싣고 평균에는 넣지 않는다." if t.startswith("<b>집계치 분리") else t for t in D["method"]]
    D["_svy_urls"] = sorted(svy_urls)
    return D


def v2_text(D, info):
    """설문을 뺀 평균으로 ver2 의 제목 요약·카드 꼬리말·해설·국내 표 머리를 만든다(숫자는 생성기 계산값)."""
    ST, QL, G = info["ST"], info["QL"], info["G"]
    w = lambda x: f"{x['mean']:,}" if x else "–"
    f0, d0, fl, dl = ST["f"][0], ST["d"][0], ST["f"][-1], ST["d"][-1]
    nf, nd = len(G["f"]), len(G["d"])
    def way(a, b):
        return "하락" if a and b and b["mean"] < a["mean"] else "상승" if a and b and b["mean"] > a["mean"] else "보합"
    wf, wd = way(f0, fl), way(d0, dl)
    MOVE = {"하락": "내려가고(원화 강세)", "상승": "올라가(원화 약세)", "보합": "제자리여서"}
    tail = ("두 그룹 모두 2027년 말로 갈수록 완만한 원화 강세(환율 하락)를 예상한다." if wf == wd == "하락" else
            "두 그룹 모두 2027년 말로 갈수록 원화 약세(환율 상승)를 예상한다." if wf == wd == "상승" else
            f"2027년 말로 갈수록 외국계 평균은 {MOVE[wf]}, 국내 평균은 {MOVE[wd]} 방향이 엇갈린다.")
    D["lede"] = (f"외국계 {nf}곳과 국내 {nd}곳이 직접 공개한 분기별 원/달러 전망(보고서 또는 그 수치를 인용한 보도)을 기관당 하나씩 모아 평균을 냈다. "
                 f"{QL[0]} 평균은 외국계 {w(f0)}원·국내 {w(d0)}원, {QL[-1]}은 외국계 {w(fl)}원·국내 {w(dl)}원이다. {tail}")
    D["lastFoot"] = f"{QL[-1]}까지 낸 곳은 외국계 {fl['n'] if fl else 0}곳·국내 {dl['n'] if dl else 0}곳"
    BN = {"eop": "분기말", "avg": "분기평균", "": "미표기"}
    by = {}
    for g in ("f", "d"):
        for r in G[g]:
            by.setdefault(BN.get(r.get("basis", ""), r.get("basis", "")), []).append(r["n"])
    basis = ", ".join(f"{k}: {'·'.join(v)}" for k, v in by.items())
    D["notes"] = [f"<b>국내 평균은 기관 자체 보고서 기준이다.</b> {'·'.join(r['n'] for r in G['d'])}이 직접 낸 보고서(또는 그 수치를 인용한 보도)의 분기 경로다. 같은 기관이 여러 번 냈으면 가장 최근 것을 쓴다."] + D["notes"]
    D["method"] = [f"<b>기준이 섞여 있다.</b> {basis}." if t.startswith("<b>기준이 섞여") else t for t in D["method"]]
    q1 = ST["d"][1] if len(ST["d"]) > 1 else None
    D["domestic"]["head"] = (f"국내 증권사·은행 {nd}곳이 직접 낸 2027 전망의 분기 경로다. 평균은 {QL[0]} {w(d0)}원에서 {QL[-1]} {w(dl)}원으로 간다."
                             + (f" {QL[1]}은 {q1['lo']:,}~{q1['hi']:,}원 사이다." if q1 else ""))


def build_fx():
    s = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")

    pass  # 제목은 그대로 '환율 조회'
    s = s.replace("<head>", '<head>\n<meta name="robots" content="noindex,nofollow">', 1)

    # 맨 위 전환 막대 다음에 시안 안내 + 광고 자리
    i = s.index('<nav class="sitebar"')
    j = s.index("</script>\n", i) + len("</script>\n")      # 전환 막대 + 예비 주소용 짧은 스크립트
    sitebar = s[i:j]
    s = s[:i] + sitebar + v2bar("/") + s[j:]

    # 방문 기록 신호 제거(시안은 기록하지 않음)
    a, b = cut(s, "  /* 방문 기록(사이트 주인만 /admin 에서 조회): 화면을 열 때 한 번 보낸다 */\n", "  })();\n")
    s = s[:a] + s[b:]

    # ---------------- 1페이지: TradingView 위젯으로 ----------------
    a, b = cut(s, '<main id="p1"', "</main>", include_end=False)   # </main> 은 바깥에 남김(숨김 상자 안에 들어가면 뒤 페이지 구조가 깨짐)
    p1 = s[a:b]
    head_end = p1.index(">") + 1
    # 지금 사이트와 같은 ①②③ 고르기 카드(같은 class), 각 방식은 TradingView 위젯을 처음 고를 때 만든다(숨겨진 채 만들면 크기가 0)
    new_p1 = (p1[:head_end] + '''
    <section id="rt2">
    <div class="rt-bar">
      <div class="head">
        <h2 id="rt2Title">실시간 달러/원</h2>
        <p class="muted small">국제 외환시장 시세 · 한국 시간 기준 · 통화와 그래프 방식을 고르세요</p>
        <div class="seg curseg" role="group" aria-label="통화">
          <button type="button" data-c2="usd" aria-pressed="true">달러/원</button>
          <button type="button" data-c2="jpy" aria-pressed="false">엔/원 <small>1엔당</small></button>
          <button type="button" data-c2="eur" aria-pressed="false">유로/원</button>
        </div>
      </div>
      <div class="modes" role="radiogroup" aria-label="그래프 방식">
        <label class="mode"><input type="radio" name="rtmode2" value="drag"><span><b>① 드래그로 보기</b><small>1분봉 · 확대·이동</small></span></label>
        <label class="mode"><input type="radio" name="rtmode2" value="range"><span><b>② 기간 설정</b><small>1일·5일·1개월</small></span></label>
        <label class="mode"><input type="radio" name="rtmode2" value="day" checked><span><b>③ 하루</b><small>오늘 흐름 한눈에</small></span></label>
      </div>
    </div>
    <div id="tv2quote" style="min-height:72px"></div><div class="tradingview-widget-copyright"><a href="https://www.tradingview.com/" rel="noopener nofollow" target="_blank"><span class="blue-text">Track all markets on TradingView</span></a></div>
    <div class="mp2" data-mode="drag" hidden><p class="spec"><b>1분봉</b> · 끌어서 이동, 휠·두 손가락으로 확대. 위쪽 메뉴에서 봉 간격과 그래프 모양을 바꿀 수 있습니다.</p><div class="tvbox" style="height:560px" id="tv2drag"></div><div class="tradingview-widget-copyright"><a href="https://www.tradingview.com/" rel="noopener nofollow" target="_blank"><span class="blue-text">Track all markets on TradingView</span></a></div></div>
    <div class="mp2" data-mode="range" hidden><div class="ctl"><div class="seg" role="group" aria-label="기간"><button type="button" data-r2="1D">1일</button><button type="button" data-r2="5D" aria-pressed="true">5일</button><button type="button" data-r2="1M">1개월</button></div></div>
      <p class="spec">고른 기간 전체를 한 화면에 보여 줍니다. 봉 간격은 기간에 맞춰 자동으로 정해집니다.</p><div class="tvbox" style="height:520px" id="tv2range"></div><div class="tradingview-widget-copyright"><a href="https://www.tradingview.com/" rel="noopener nofollow" target="_blank"><span class="blue-text">Track all markets on TradingView</span></a></div></div>
    <div class="mp2" data-mode="day"><p class="spec"><b>오늘 하루</b>의 1분 흐름을 화면 폭 전체에 그립니다.</p><div class="tvbox" style="height:460px" id="tv2day"></div><div class="tradingview-widget-copyright"><a href="https://www.tradingview.com/" rel="noopener nofollow" target="_blank"><span class="blue-text">Track all markets on TradingView</span></a></div></div>
    <h3 style="margin:22px 0 8px">주요 지표·금리 결정 (미국·한국·일본·유로존, 중요도 높음)</h3>
    <p class="muted small" style="margin:0 0 8px">발표 · 예상 · 이전 값, 한국 시간.</p>
    <div class="tvbox" style="height:560px" id="tv2cal"></div><div class="tradingview-widget-copyright"><a href="https://www.tradingview.com/" rel="noopener nofollow" target="_blank"><span class="blue-text">Track all markets on TradingView</span></a></div>
    ''' + ad() + '''
    </section>
    <script>
    (function(){
      var dark=window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches, th=dark?"dark":"light";
      function tv(id,file,cfg){var el=document.getElementById(id);if(!el)return;el.innerHTML="";
        var c=document.createElement("div");c.className="tradingview-widget-container";c.style.height="100%";
        var w=document.createElement("div");w.className="tradingview-widget-container__widget";w.style.height="100%";c.appendChild(w);
        var sc=document.createElement("script");sc.type="text/javascript";sc.async=true;sc.src="https://s3.tradingview.com/external-embedding/"+file;sc.text=JSON.stringify(cfg);c.appendChild(sc);el.appendChild(c)}
      var C2={usd:["FX_IDC:USDKRW","달러/원"],jpy:["FX_IDC:JPYKRW","엔/원(1엔당)"],eur:["FX_IDC:EURKRW","유로/원"]}, CUR2="usd";
      try{var c20=localStorage.getItem("fx2-cur");if(C2[c20])CUR2=c20}catch(e){}
      function base(x){var o={autosize:true,symbol:C2[CUR2][0],timezone:"Asia/Seoul",theme:th,locale:"kr",allow_symbol_change:false,hide_side_toolbar:true,calendar:false,support_host:"https://www.tradingview.com"};for(var k in x)o[k]=x[k];return o}
      var R2="5D", made={};
      function build(m){
        if(m==="drag")tv("tv2drag","embed-widget-advanced-chart.js",base({interval:"1",style:"2"}));
        if(m==="range")tv("tv2range","embed-widget-advanced-chart.js",base({interval:R2==="1D"?"5":R2==="5D"?"15":"60",range:R2,style:"1",hide_top_toolbar:true}));
        if(m==="day")tv("tv2day","embed-widget-advanced-chart.js",base({interval:"1",range:"1D",style:"3",hide_top_toolbar:true,hide_legend:false,hide_volume:true}));
        made[m]=1}
      var radios=[].slice.call(document.querySelectorAll('input[name="rtmode2"]'));
      function show(m){[].forEach.call(document.querySelectorAll(".mp2"),function(p){p.hidden=p.getAttribute("data-mode")!==m});
        radios.forEach(function(r){r.checked=r.value===m});try{localStorage.setItem("fx2-mode",m)}catch(e){}
        if(!made[m])setTimeout(function(){build(m)},0)}
      radios.forEach(function(r){r.addEventListener("change",function(){if(r.checked)show(r.value)})});
      [].forEach.call(document.querySelectorAll("[data-r2]"),function(b){b.addEventListener("click",function(){R2=b.getAttribute("data-r2");
        [].forEach.call(document.querySelectorAll("[data-r2]"),function(x){x.setAttribute("aria-pressed",String(x===b))});build("range")})});
      var M="day";try{M=localStorage.getItem("fx2-mode")||"day"}catch(e){}
      function quote(){tv("tv2quote","embed-widget-single-quote.js",{symbol:C2[CUR2][0],width:"100%",isTransparent:true,colorTheme:th,locale:"kr"})}
      function curUI(){document.getElementById("rt2Title").textContent="실시간 "+C2[CUR2][1];
        [].forEach.call(document.querySelectorAll("[data-c2]"),function(b){b.setAttribute("aria-pressed",String(b.getAttribute("data-c2")===CUR2))})}
      [].forEach.call(document.querySelectorAll("[data-c2]"),function(b){b.addEventListener("click",function(){var c=b.getAttribute("data-c2");if(c===CUR2)return;
        CUR2=c;try{localStorage.setItem("fx2-cur",c)}catch(e){}curUI();quote();made={};
        var cur=null;radios.forEach(function(r){if(r.checked)cur=r.value});if(cur)build(cur)})});
      curUI();quote();
      tv("tv2cal","embed-widget-events.js",{colorTheme:th,isTransparent:false,width:"100%",height:"100%",locale:"kr",importanceFilter:"0,1",countryFilter:"us,kr,jp,eu"});
      show(M);
    })();
    </script>
'''
              '    <div hidden aria-hidden="true">' + p1[head_end:] + "</div>\n  ")
    s = s[:a] + new_p1 + s[b:]
    s = rep(s, "  function renderP1(){\n", "  function renderP1(){return;   /* ver2: 1페이지는 TradingView 위젯 */\n")
    s = rep(s, "  function loadID(){\n", "  function loadID(){return Promise.resolve();   /* ver2: Yahoo 장중 시세 안 씀 */\n")
    s = rep(s, "  function drawDay(){\n", "  function drawDay(){if(!ID)return;\n")
    s = rep(s, "  function drawRange(){\n", "  function drawRange(){if(!ID)return;\n")

    # ---------------- 상단 '업데이트' 버튼(/api/update, 본 사이트 GitHub 수집·관리자 리서치용): ver2 에는 API 가 없어 숨김 ----------------
    s = rep(s, "  loadUpd();\n", "  /* ver2: 업데이트 버튼 없음 */\n")
    s = rep(s, '<div class="updbox">', '<div class="updbox" hidden style="display:none">')

    # ---------------- 새 기능 알림(업데이트 내역 팝업): 본 사이트 기능 기준이라 ver2 에서는 뺀다 ----------------
    s, nwn = re.subn(r"<!--whatsnew-->.*?<!--/whatsnew-->\n?", "", s, flags=re.S)
    assert nwn >= 2, "whatsnew 표시를 못 찾음"

    # ---------------- 5페이지: 비교 차트 → TradingView 비교 차트(compareSymbols) ----------------
    # 본 사이트는 금리·주가까지 넓힌 고르기 화면(Yahoo·각국 공식 자료)이지만, ver2 는 예전 환율 8개 고르기 화면을 그대로 쓴다
    a, b = cut(s, '  <main id="p5" data-page="5" hidden>', "      <!--cmp-area-->", include_end=False)
    s = s[:a] + (Path(__file__).parent / "p5_controls_v2.html").read_text(encoding="utf-8") + s[b:]
    a, b = cut(s, "      <!--cmp-area-->", "      <!--/cmp-area-->\n")
    s = s[:a] + '''      <div class="sumrow" id="cmpSum"></div>
      <div class="tvbox" style="height:600px" id="cmpTv"></div><div class="tradingview-widget-copyright"><a href="https://www.tradingview.com/" rel="noopener nofollow" target="_blank"><span class="blue-text">Track all markets on TradingView</span></a></div>
      <div>''' + ad() + "</div>\n" + s[b:]   # 바깥 div: 격자 안에서 광고 칸이 좁아지지 않게
    a, b = cut(s, '      <ul class="notes" id="cmpnotes"', "</ul>")
    s = s[:a] + '''      <ul class="notes" id="cmpnotes" style="margin-top:16px">
        <li><b>변화율.</b> 처음 고른 계열을 기준으로 나머지를 같은 축에 겹치면 TradingView 가 기간 시작 대비 변화율(%) 눈금으로 바꿔 그립니다.</li>
        <li><b>실제 값.</b> 계열마다 아래에 칸을 따로 만들어 각자의 단위로 그립니다.</li>
        <li><b>시세.</b> TradingView 위젯(FX_IDC·FX 시세)이며 차트 안에서 확대·이동할 수 있습니다. 엔/원은 1엔당입니다. 달러인덱스는 유로·엔·파운드 등 6개 통화 대비 달러 가치로, 위젯에서 ICE 원본을 쓸 수 없어 이를 따르는 Capital.com 시세로 그립니다.</li>
      </ul>''' + s[b:]
    s = rep(s, '<button type="button" data-cr="3y">3년</button>', '<button type="button" data-cr="3y">5년</button>')
    s = rep(s, '<button type="button" data-cr="10y">10년</button>', '<button type="button" data-cr="10y">전체</button>')
    s = rep(s, "한 번에 4개까지 고를 수 있습니다.</p>", "한 번에 4개까지 고를 수 있습니다. 차트는 TradingView 입니다.</p>")
    a, b = cut(s, "  /* ---------- 5페이지: 비교 차트(직접 고른 계열을 한 그래프에) ---------- */", "  /* ---------- 5페이지 끝 ---------- */\n")
    s = s[:a] + r'''  /* ---------- 5페이지: 비교 차트 — ver2 는 TradingView 비교 차트(compareSymbols) ---------- */
  var CMPS={usdkrw:{n:"달러/원",c:"var(--k1)",tv:"FX_IDC:USDKRW"},jpykrw:{n:"엔/원(1엔)",c:"var(--k2)",tv:"FX_IDC:JPYKRW"},eurkrw:{n:"유로/원",c:"var(--k3)",tv:"FX_IDC:EURKRW"},
    cnykrw:{n:"위안/원",c:"var(--k4)",tv:"FX_IDC:CNYKRW"},dxy:{n:"달러인덱스",c:"var(--k5)",tv:"CAPITALCOM:DXY"},usdjpy:{n:"달러/엔",c:"var(--k6)",tv:"FX_IDC:USDJPY"},
    eurusd:{n:"유로/달러",c:"var(--k7)",tv:"FX:EURUSD"},usdcny:{n:"달러/위안",c:"var(--k8)",tv:"FX_IDC:USDCNY"}};
  var CMPR={"1d":["1D","5"],"1w":["5D","15"],"1m":["1M","60"],"3m":["3M","D"],"1y":["12M","D"],"3y":["60M","W"],"10y":["ALL","M"]};
  var CMP={s:["dxy","usdkrw"],r:"1y",v:"pct"};
  try{var cm0=JSON.parse(localStorage.getItem("fx2-cmp")||"null");
    if(cm0&&cm0.s&&cm0.s.length){CMP.s=cm0.s.filter(function(k){return CMPS[k]}).slice(0,4);if(CMPR[cm0.r])CMP.r=cm0.r;if(cm0.v==="abs")CMP.v="abs"}
    if(!CMP.s.length)CMP.s=["dxy","usdkrw"]}catch(e){}
  function cmpSave(){try{localStorage.setItem("fx2-cmp",JSON.stringify(CMP))}catch(e){}}
  function cmpChips(){
    var box=$("cmpSer"); box.textContent="";
    Object.keys(CMPS).forEach(function(k){
      var S=CMPS[k], on=CMP.s.indexOf(k)>=0;
      var b=document.createElement("button"); b.type="button"; b.className="cmp-chip"; b.setAttribute("aria-pressed",String(on)); b.style.setProperty("--c",S.c);
      var kk=document.createElement("span"); kk.className="k"; var nm=document.createElement("span"); nm.className="nm"; nm.textContent=S.n;
      var sb=document.createElement("span"); sb.className="sb"; sb.textContent=S.tv; b.append(kk,nm,sb);
      b.addEventListener("click",function(){var i=CMP.s.indexOf(k);
        if(i>=0){if(CMP.s.length>1)CMP.s.splice(i,1)}else{if(CMP.s.length>=4)return;CMP.s.push(k)}
        cmpSave();renderCmp()});
      box.appendChild(b);
    });
    [].forEach.call(document.querySelectorAll("[data-cr]"),function(b){b.setAttribute("aria-pressed",String(b.dataset.cr===CMP.r))});
    [].forEach.call(document.querySelectorAll("[data-cv]"),function(b){b.setAttribute("aria-pressed",String(b.dataset.cv===CMP.v))});
    [].forEach.call(document.querySelectorAll("[data-pre]"),function(b){b.setAttribute("aria-pressed",String(b.dataset.pre===CMP.s.join(",")))});
  }
  [].forEach.call(document.querySelectorAll("[data-cr]"),function(b){b.addEventListener("click",function(){CMP.r=b.dataset.cr;cmpSave();renderCmp()})});
  [].forEach.call(document.querySelectorAll("[data-cv]"),function(b){b.addEventListener("click",function(){CMP.v=b.dataset.cv;cmpSave();renderCmp()})});
  [].forEach.call(document.querySelectorAll("[data-pre]"),function(b){b.addEventListener("click",function(){CMP.s=b.dataset.pre.split(",");cmpSave();renderCmp()})});
  var CMPLAST="";
  function renderCmp(){
    if($("p5").hidden)return;
    cmpChips();
    var key=CMP.s.join(",")+"|"+CMP.r+"|"+CMP.v; if(key===CMPLAST)return; CMPLAST=key;
    var r=CMPR[CMP.r], dark=isDark(), box=$("cmpTv"); box.innerHTML="";
    var c=document.createElement("div"); c.className="tradingview-widget-container"; c.style.height="100%";
    var w=document.createElement("div"); w.className="tradingview-widget-container__widget"; w.style.height="100%"; c.appendChild(w);
    var sc=document.createElement("script"); sc.type="text/javascript"; sc.async=true; sc.src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
    sc.text=JSON.stringify({autosize:true,symbol:CMPS[CMP.s[0]].tv,range:r[0],interval:r[1],timezone:"Asia/Seoul",theme:dark?"dark":"light",style:"2",locale:"kr",
      allow_symbol_change:false,hide_side_toolbar:true,hide_volume:true,calendar:false,withdateranges:true,support_host:"https://www.tradingview.com",
      compareSymbols:CMP.s.slice(1).map(function(k){return {symbol:CMPS[k].tv,position:CMP.v==="abs"?"NewPane":"SameScale"}})});
    c.appendChild(sc); box.appendChild(c);
    $("cmpSum").innerHTML='<span>고른 계열 <b>'+CMP.s.map(function(k){return CMPS[k].n}).join(" · ")+'</b></span><span>'+(CMP.v==="abs"?"실제 값(칸 나눔)":"변화율(%)")+'</span>';
  }
  /* ---------- 5페이지 끝 ---------- */
''' + s[b:]

    # ---------------- 2페이지 달러/엔·유로/달러: 설문(svy, 예: 로이터 외환 설문) 집계는 상업용에서 뺀다(원/달러 쪽 설문 인용 삭제와 같은 기준)
    m = re.search(r"/\*FX2-DATA\*/var FX2=(\{.*?\});/\*FX2-END\*/", s, re.S)
    fx2 = json.loads(m.group(1))
    for c in fx2.values():
        c["agg"] = [a for a in c.get("agg", []) if not a.get("svy")]
    s = s[:m.start()] + "/*FX2-DATA*/var FX2=" + json.dumps(fx2, ensure_ascii=False, separators=(",", ":")) + ";/*FX2-END*/" + s[m.end():]

    # ---------------- 2·3페이지 원/달러 기관 전망: 본 사이트와 같은 생성기(scripts/forecast_build.py)에 설문을 뺀 데이터를 넣는다 ----------------
    # 연합인포맥스 월말 설문(svy) 행 대신 같은 기관의 자체 보고서(usd.json 의 own)를 쓰고, 설문을 말하는 문장은 평균에서 다시 만든다(2026-11-30)
    D = v2_usd(json.loads((ROOT / "forecast" / "usd.json").read_text(encoding="utf-8")))
    _, info = FB.build(s, D, log=lambda *a: None)          # 1차: 평균만 계산
    v2_text(D, info)
    s, info = FB.build(s, D, log=lambda *a: None)          # 2차: 평균으로 만든 문장까지 넣어 다시
    s = rep(s, "가장 최근의 분기 경로만 쓴다. 설문 응답과 자체 보고서가 함께 있으면 더 늦게 나온 것을 쓴다.",
            "가장 최근의 분기 경로만 쓴다. 기관이 직접 공개한 보고서나 그 수치를 인용한 보도만 쓴다.")
    ga, gb = cut(s, '  <!-- ============ 기타 집계 ============ -->', "  </section>\n")   # 설문·포지션 집계 칸 삭제
    s = s[:ga] + s[gb:]
    s = s.replace('<li><a href="#aggregates">기타 집계</a></li>', "")   # 없앤 칸으로 가는 바로가기도 빼기
    a, b = cut(s, '<main id="p3"', "</main>")
    p3 = s[a:b].replace('<div class="pagefoot">', ad() + '\n    <div class="pagefoot">', 1)
    s = s[:a] + p3 + s[b:]

    # ---------------- 4페이지: 자동 목록 화면은 그대로, 출처만 공식 기관 발표(v2/functions/api/news.js) ----------------
    a, b = cut(s, '  <main id="p4" data-page="4" hidden>', "  </main>")
    p4 = s[a:b]
    p4 = rep(p4, '<span class="eyebrow">4페이지</span><h2>환율 뉴스</h2>', '<span class="eyebrow">4페이지</span><h2>환율 뉴스 · 공식 발표</h2>')
    i = p4.index('<p class="muted small">연합뉴스 RSS에서 환율에 영향을')
    j = p4.index("</p>", i) + 4
    p4 = p4[:i] + ('<p class="muted small">한국은행·미 연준·유럽중앙은행(ECB)의 보도자료와 연설을 자동으로 모아 분류합니다. 제목과 원문 링크만 보여 주며, '
                   '언론 기사는 아래 링크로 각 언론사·포털에서 보세요. 화면을 열어 두면 1분마다 새 발표를 확인합니다.</p>') + p4[j:]
    i = p4.index("<li><b>분류 기준(키워드 자동 분류).</b>")
    j = p4.index("</li>", i) + 5
    p4 = p4[:i] + ("<li><b>분류 기준.</b> 긴급·속보 = 금리 결정·통화정책방향·FOMC 성명, 외환 시황 = 외환·국제수지·외환보유액, "
                   "영향 요인 = 물가·경기·금융안정·총재 연설 등. 최근 30일 발표.</li>") + p4[j:]
    p4 = p4.replace('<div class="pagefoot">', ad() + '\n    <div class="pagefoot">', 1)
    s = s[:a] + p4 + s[b:]
    s = rep(s, '" · 출처: 연합뉴스 RSS · 굵은 제목은 안 읽은 기사"', '" · 출처: 한국은행·미 연준·ECB 보도자료 RSS · 굵은 제목은 안 읽은 발표"')
    s = rep(s, 'placeholder="제목 검색 (예: 외환-마감)"', 'placeholder="제목 검색 (예: 기준금리, FOMC)"')
    s = rep(s, '$("ncredit").textContent="기사 "+L.length+"건', '$("ncredit").textContent="발표 "+L.length+"건')

    # 2페이지 끝 광고 자리
    a = s.index('<main id="p2"')
    pf = s.index('<div class="pagefoot">', a)
    s = s[:pf] + ad() + "\n    " + s[pf:]
    # 머리 아래 광고 자리
    s = s.replace("</header>", "</header>\n" + ad("상단 광고 영역"), 1)

    # ---- 상업 이용 점검(10/26): 로이터 포지션 설문·연합인포맥스 설문 인용, 원문 미확인 2차 출처(SNS·블로그) 줄 삭제 ----
    s = re.sub(r'<a href="https://kbthink\.com[^"]*"[^>]*>설문[^<]*</a>\s*·\s*', '', s)
    left = [u for u in D["_svy_urls"] if u in s] + re.findall(r'kbthink[^"]*"[^>]*>[^<]*설문', s)
    assert not left, ("설문 출처가 남음", left[:5])

    # 아래쪽 안내
    s = rep(s, '<span>방문 통계를 위해 접속 IP·대략적 위치·브라우저 정보를 90일간 기록합니다(사이트 운영자만 열람).</span>',
            '<span>이 사이트에는 광고가 표시되며 광고 사업자가 쿠키를 사용할 수 있습니다 · <a href="/privacy.html">개인정보처리방침</a></span>')
    s = s.replace("실시간 시세: TradingView (FX_IDC:USDKRW)", "실시간 시세·경제 캘린더: TradingView 위젯 (FX_IDC:USDKRW)")
    s = s.replace("시세·뉴스는 자동 갱신", "시세는 TradingView 실시간")
    return s


# ================================================================== 금리 모니터 ver2
def build_rates():
    # 지금 금리 모니터 화면(뉴스 받은편지함 포함) 그대로, 뉴스 출처만 공식 기관 발표(v2 의 /rates/data/news.json)
    s = (RATE_REPO / "docs" / "index.html").read_text(encoding="utf-8")
    TXT = {
        "ko": ("한국은행·미 연준·유럽중앙은행(ECB)의 보도자료와 연설 가운데 금리 관련 발표를 자동으로 모읍니다. 제목·게시 시각·원문 링크만 보여 주며, 이 화면은 10분마다 새 발표를 확인합니다. 아래에는 언론사·포털로 가는 링크를 두었습니다.",
               "각 발표의 저작권은 해당 기관에 있습니다. 제목·시각·원문 링크만 보여 주며 본문은 옮기지 않습니다. 읽음 표시는 이 브라우저에만 저장됩니다. 단축키: j/k 또는 ↑/↓ 이동, Enter 원문 열기.",
               "데이터: 한국은행 ECOS Open API 817Y002(시장금리 일별), 722Y001(기준금리) — 공공데이터. 발표: 한국은행·미 연준·ECB 보도자료 RSS(제목·링크만)."),
        "en": ("Rate-related press releases and speeches from the Bank of Korea, the US Federal Reserve and the ECB, collected automatically. Only the title, posting time and a link to the original are shown; this page checks for new releases every 10 minutes. Links to publishers and portals are below.",
               "Copyright of each release belongs to the issuing institution. Only the title, time and a link to the original are shown. Read marks are stored only in this browser. Shortcuts: j/k or ↑/↓ to move, Enter to open the original.",
               "Data: Bank of Korea ECOS Open API 817Y002 (daily Korean market rates), 722Y001 (BOK base rate) — public data. Releases: Bank of Korea, Federal Reserve and ECB press-release RSS (titles and links only)."),
        "ja": ("韓国銀行・米連邦準備制度（FRB）・欧州中央銀行（ECB）の報道資料と講演のうち金利関連の発表を自動で集めます。タイトル・掲載時刻・原文リンクのみを表示し、この画面は10分ごとに新着を確認します。下に報道機関・ポータルへのリンクがあります。",
               "各発表の著作権は発表機関に帰属します。タイトル・時刻・原文リンクのみを表示し、本文は転載しません。既読の記録はこのブラウザにだけ保存されます。ショートカット：j/k または ↑/↓ で移動、Enter で原文を開く。",
               "データ：韓国銀行 ECOS Open API 817Y002（韓国市場金利・日次）、722Y001（韓国銀行 基準金利）— 公共データ。発表：韓国銀行・FRB・ECBの報道資料RSS（タイトルとリンクのみ）。"),
        "zh": ("自动收集韩国银行、美联储和欧洲央行（ECB）新闻稿与讲话中与利率相关的发布。仅显示标题、发布时间和原文链接，本页每10分钟检查一次新发布。下方提供媒体和门户网站链接。",
               "各发布的版权归发布机构所有。仅显示标题、时间和原文链接，不转载正文。已读记录仅保存在本浏览器中。快捷键：j/k 或 ↑/↓ 移动，Enter 打开原文。",
               "数据：韩国银行 ECOS Open API 817Y002（韩国市场利率·日度）、722Y001（韩国银行基准利率）— 公共数据。发布：韩国银行、美联储、ECB新闻稿RSS（仅标题和链接）。"),
    }
    blocks = [m.start() for m in re.finditer(r"\n    nlMore: ", s)]
    assert len(blocks) == 4, blocks
    order = ["ko", "en", "ja", "zh"]
    for idx in range(3, -1, -1):
        lede, note, foot = TXT[order[idx]]
        start = blocks[idx]
        end = blocks[idx + 1] if idx < 3 else s.index("\n  },", start)
        seg = s[start:end]
        for key, val in (("ledeNews", lede), ("noteNews", note), ("footer1", foot)):
            seg, n = re.subn(r'(\b' + key + r': )"(?:[^"\\]|\\.)*"', lambda m, v=val: m.group(1) + '"' + v + '"', seg, count=1)
            assert n == 1, (order[idx], key)
        s = s[:start] + seg + s[end:]
    s = s.replace("<head>", '<head>\n<meta name="robots" content="noindex,nofollow">', 1)
    i = s.index('<nav class="sitebar"')
    j = s.index("</script>\n", i) + len("</script>\n")
    s = s[:i] + s[i:j] + v2bar("/rates/") + s[j:]
    s = s.replace("<main>", "<main>\n" + ad("상단 광고 영역"), 1)
    s = s.replace("</section>\n</main>", "</section>\n" + ad() + "\n</main>", 1)
    s = s.replace('<span data-i18n="footer2">', '<span><a href="/privacy.html">개인정보처리방침</a> · 이 사이트에는 광고가 표시되며 광고 사업자가 쿠키를 사용할 수 있습니다.</span>\n  <span data-i18n="footer2">', 1)
    return s


# ================================================================== 커뮤니티 ver2
def build_com():
    # 본 사이트 커뮤니티 화면 그대로(같은 API·같은 D1), 광고 자리·처리방침 연결만 더하고 방문 기록 신호는 뺀다
    s = (ROOT / "cloudflare" / "public" / "community" / "index.html").read_text(encoding="utf-8")
    s = s.replace("<head>", '<head>\n<meta name="robots" content="noindex,nofollow">', 1)
    s = rep(s, '</div></nav>\n<div class="wrap">', '</div></nav>\n' + v2bar("/community/") + '<div class="wrap">')
    s = rep(s, '  </header>\n', '  </header>\n' + ad("상단 광고 영역") + '\n')
    s = rep(s, '    <div class="pagefoot"><span class="muted small">1 / 2</span>', '    ' + ad() + '\n    <div class="pagefoot"><span class="muted small">1 / 2</span>')
    assert '<script src="/community/app.js"></script>' in s
    s = rep(s, '<span id="visitline">방문 통계를 위해 접속 IP·대략적 위치·브라우저 정보를 90일간 기록합니다(사이트 운영자만 열람).</span>',
            '<span>이 사이트에는 광고가 표시되며 광고 사업자가 쿠키를 사용할 수 있습니다 · <a href="/privacy.html">개인정보처리방침</a></span>')
    s = rep(s, '수사기관이 법령에 따른 절차로 요청하면 보관 중인 정보를 제공할 수 있습니다.</li>\n      </ul>',
            '수사기관이 법령에 따른 절차로 요청하면 보관 중인 정보를 제공할 수 있습니다.</li>\n        <li><b>자세한 내용.</b> <a href="/privacy.html">개인정보처리방침</a>에 항목·목적·보관 기간·국외 이전까지 모두 적어 두었습니다.</li>\n      </ul>')
    return s


def addcom(s):
    # 본 사이트(비상업)는 2026-11-17 커뮤니티를 뺐다(사이트 바: 환율 조회·금리 모니터·문의). ver2 는 커뮤니티를 두므로 바에 다시 넣는다
    for a, b in (('<a href="/contact/" id="sb-ask" data-i18n="siteAsk">', '<a href="/community/" id="sb-com" data-i18n="siteCom">커뮤니티</a><a href="/contact/" id="sb-ask" data-i18n="siteAsk">'),
                 ('<a href="/contact/" id="sb-ask" aria-current="page">', '<a href="/community/" id="sb-com">커뮤니티</a><a href="/contact/" id="sb-ask" aria-current="page">'),
                 ('<a href="/contact/" id="sb-ask">', '<a href="/community/" id="sb-com">커뮤니티</a><a href="/contact/" id="sb-ask">')):
        if a in s and 'id="sb-com"' not in s:
            return s.replace(a, b, 1)
    return s


def build_contact():
    # 본 사이트 문의 화면 그대로(같은 API·같은 D1, 들어온 곳은 site=v2 로 구분). 검색 제외, 처리방침 연결만 더한다
    s = (ROOT / "cloudflare" / "public" / "contact" / "index.html").read_text(encoding="utf-8")
    s = s.replace("<head>", '<head>\n<meta name="robots" content="noindex,nofollow">', 1)
    s = rep(s, '</div></nav>\n<div class="wrap">', '</div></nav>\n' + v2bar("/contact/") + '<div class="wrap">')
    s = rep(s, '<a href="#privacy" data-i18n="tocPrivacy">개인정보 수집·이용 안내</a></span>', '<a href="#privacy" data-i18n="tocPrivacy">개인정보 수집·이용 안내</a> · <a href="/privacy.html" data-i18n="policy">개인정보처리방침</a></span>')
    assert '<script src="/contact/i18n.js"></script>\n<script src="/contact/app.js"></script>' in s   # 외국어(접속 나라별) — v2/functions/contact/_middleware.js
    s = rep(s, '<span data-i18n="foot1">환율 조회 · 금리 모니터 운영자에게 문의·건의사항을 보내는 곳입니다.</span>', '<span data-i18n="foot1v2">환율 조회 · 금리 모니터 · 커뮤니티 운영자에게 문의·건의사항을 보내는 곳입니다.</span>')
    s = rep(s, '<label><input type="radio" name="kind" value="건의사항"><span data-i18n="k3">건의사항</span></label>\n', '<label><input type="radio" name="kind" value="건의사항"><span data-i18n="k3">건의사항</span></label>\n                <label><input type="radio" name="kind" value="광고·제휴"><span data-i18n="k4">광고·제휴</span></label>\n')   # 상업용은 광고·제휴 문의를 받는다
    s = rep(s, '<p class="muted small" data-i18n="lead">사이트 이용 방법, 환율·금리 데이터 오류, 있었으면 하는 기능 같은 건의, 그 밖의', '<p class="muted small" data-i18n="lead2">사이트 이용 방법, 환율·금리 데이터 오류, 있었으면 하는 기능 같은 건의, 광고·제휴, 그 밖의')
    return addcom(s)


# 개인정보처리방침 원문은 v2/privacy.html (개인정보 보호법 제30조·시행령 제31조·제28조의8 항목)
PRIVACY = (Path(__file__).resolve().parent / "privacy.html").read_text(encoding="utf-8")


# 글꼴(Pretendard, SIL OFL)은 ver2 가 스스로 갖고 있는다 — 나중에 도메인을 옮겨도 다른 사이트에 기대지 않게
FONT_ABS = "https://fx-monitor.pages.dev/fonts/pretendard/"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rates").mkdir(exist_ok=True)
    shutil.copytree(ROOT / "cloudflare" / "public" / "fonts", OUT / "fonts", dirs_exist_ok=True)
    (OUT / "_headers").write_text((ROOT / "cloudflare" / "public" / "_headers").read_text(encoding="utf-8"), encoding="utf-8")
    fx, rates = addcom(build_fx()), addcom(build_rates())
    assert FONT_ABS in fx and FONT_ABS in rates
    com = build_com()
    # 양옆 광고: 환율 조회·커뮤니티 본문 1120px, 금리 모니터 1180px(흰 상단 바가 붙어 있어 그 아래 108px 부터)
    def sides(page, w, top=56):
        assert page.count("<body>") == 1
        return page.replace("<body>", "<body>\n" + side_ads(w, top), 1)
    fx, rates, com = sides(fx, 1120), sides(rates, 1180, 108), sides(com, 1120)
    (OUT / "community").mkdir(exist_ok=True)
    js = (ROOT / "cloudflare" / "public" / "community" / "app.js").read_text(encoding="utf-8")
    js, n = re.subn(r"\s*/\*<visit>\*/.*?/\*</visit>\*/", "", js, flags=re.S)   # ver2 는 방문 기록을 남기지 않음
    assert n == 1, n
    (OUT / "community" / "app.js").write_text(js, encoding="utf-8")
    (OUT / "community" / "index.html").write_text(com, encoding="utf-8")
    (OUT / "contact").mkdir(exist_ok=True)
    (OUT / "contact" / "index.html").write_text(sides(build_contact(), 1120), encoding="utf-8")
    for js in ("app.js", "i18n.js"):
        (OUT / "contact" / js).write_text((ROOT / "cloudflare" / "public" / "contact" / js).read_text(encoding="utf-8"), encoding="utf-8")
    (OUT / "index.html").write_text(fx.replace(FONT_ABS, "/fonts/pretendard/"), encoding="utf-8")
    (OUT / "rates" / "index.html").write_text(rates.replace(FONT_ABS, "/fonts/pretendard/"), encoding="utf-8")
    (OUT / "privacy.html").write_text(PRIVACY, encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    print("ok", [p.name for p in OUT.rglob("*.html")])


if __name__ == "__main__":
    main()
