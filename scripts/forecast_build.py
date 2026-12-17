"""달러/원 기관 전망 화면 생성기 (2026-11-30)

forecast/usd.json 한 파일을 고치면 docs/index.html 의 2·3페이지 달러/원 전망 부분이 모두 다시 만들어진다.
기관 목록은 고정이 아니다. json 의 inst 에 있는 기관만 표·평균·차트에 들어간다.
  - 새 기관이 전망을 내면 inst 에 추가하고, 같은 기관의 예전 행은 excluded(평균에서 뺀 자료)로 옮긴다.
  - 기준일(asof)에서 36일이 넘은 발표분은 평균에서 자동으로 빠지고 '평균에서 뺀 자료' 표 맨 위에 붙는다.

다시 만드는 곳(HTML 주석 <!--FC:이름--> … <!--/FC:이름--> 사이):
  p2intro(제목·요약) · stats(4Q 카드 2개) · avg(분기별 평균) · consensus(블룸버그 비교) · now(최근 월평균·요인)
  · p3(3페이지 외국계·국내·기타 집계·평균 제외·산출 기준·다음 일정)
그리고 JS 의 var INST, SER 블룸버그 배열, 바닥글 기준일.

사용: python scripts/forecast_build.py   → 이어서 python scripts/forecast_check.py
"""
import datetime as dt
import html
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "docs" / "index.html"
DATA = ROOT / "forecast" / "usd.json"
WINDOW = 36  # 기준일로부터 며칠 안에 나온 전망만 평균


def build(s, D, log=print):
    """s = docs/index.html 글자, D = usd.json 내용 → (고친 글자, 계산 결과). ver2(v2/build_v2.py)도 설문을 뺀 D 로 이 함수를 쓴다."""
    Q = re.search(r"var QL=\[(.*?)\]", s)
    QL = json.loads("[" + Q.group(1) + "]") if Q else ["4Q26", "1Q27", "2Q27", "3Q27", "4Q27"]
    NQ = len(QL)
    # 연말 분기 = 목록의 마지막 4분기(분기 넘김 뒤에도 '그해 말' 카드·문구가 따라감, 2026-12-16)
    YE = max((i for i, q in enumerate(QL) if q.startswith("4Q")), default=NQ - 1)
    YEAR = "20" + QL[YE][-2:]
    asof = dt.date.fromisoformat(D["asof"])
    cut = asof - dt.timedelta(days=WINDOW)
    esc = lambda x: html.escape(str(x), quote=True)


    def r0(x):
        return int(math.floor(x + 0.5))


    def won(x):
        return f"{r0(x):,}"


    def src(lst):
        if isinstance(lst, str):
            return lst
        return " · ".join(f'<a href="{esc(u)}" target="_blank" rel="noopener">{esc(t)}</a>' for t, u in (lst or []))


    def pill(b, note=""):
        m = {"eop": '<span class="pill eop">분기말</span>', "avg": '<span class="pill">분기평균</span>', "": '<span class="pill">미명시</span>'}
        p = m.get(b, f'<span class="pill">{esc(b)}</span>')
        return p + (f' <span class="small muted">{esc(note)}</span>' if note else "")


    def cell(v, extra=""):
        if v is None:
            return '<td class="n empty">–</td>'
        return f'<td class="n">{won(v)}{extra}</td>'


    def pubdate(r):
        return dt.date.fromisoformat(r["pub"][:10])


    # ---- 평균에 들어갈 기관 / 기간이 지나 빠지는 기관
    inst = [r for r in D["inst"] if r.get("in", True)]
    stale = [r for r in inst if pubdate(r) < cut]
    inst = [r for r in inst if pubdate(r) >= cut]
    G = {g: [r for r in inst if r["g"] == g] for g in ("f", "d")}


    def stat(g, i):
        v = sorted(r["v"][i] for r in G[g] if r["v"][i] is not None)
        n = len(v)
        if not n:
            return None
        med = v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2
        return {"mean": r0(sum(v) / n), "med": r0(med), "lo": r0(v[0]), "hi": r0(v[-1]), "n": n,
                "who": [r["n"] for r in G[g] if r["v"][i] is not None]}


    ST = {g: [stat(g, i) for i in range(NQ)] for g in ("f", "d")}


    def short(name):
        return name


    def who_lines(g):
        out, i = [], 0
        while i < NQ:
            k = ", ".join(ST[g][i]["who"]) if ST[g][i] else ""
            j = i
            while j + 1 < NQ and (", ".join(ST[g][j + 1]["who"]) if ST[g][j + 1] else "") == k:
                j += 1
            lab = QL[i] + (f"~{QL[j]}" if j > i else "")
            out.append(f"<span>{lab}: {esc(k)} ({ST[g][i]['n']}곳)</span>" if k else f"<span>{lab}: 없음</span>")
            i = j + 1
        return "\n        ".join(out)


    def md(d):
        return f"{d.month}/{d.day}"


    def span_dates(rows):
        ds = sorted(pubdate(r) for r in rows)
        return f"{md(ds[0])}~{md(ds[-1])} 발표" if ds else "–"


    # ---- 2페이지 머리
    nf, nd = len(G["f"]), len(G["d"])
    LEDE = f'      <p class="lede">{D["lede"]}</p>\n' if D.get("lede") else ""   # 12/17 사용자: 요약 문단 삭제(비우면 안 그림)
    p2intro = f'''    <div class="p2intro">
      <div class="pagehead" style="padding-top:0"><h2>원/달러 분기 전망 {YEAR}</h2><span class="muted small">전망 작성 기준일 {D["asof"]}</span></div>
{LEDE}      <div class="meta">
        <span>단위: 원/달러 (1달러당 원)</span>
        <span>환율 기준: 서울외국환중개 매매기준율</span>
        <span>평균 대상: {cut.isoformat()} 이후 발표된 분기별 수치</span>
      </div>
    </div>'''


    def pair(i):
        a, b = ST["f"][i], ST["d"][i]
        return f'''      <div class="pair">
        <span class="k"><span class="sw f"></span>외국계 ({a["n"] if a else 0}곳)</span><span class="v">{won(a["mean"]) if a else "–"}</span>
        <span class="k"><span class="sw d"></span>국내 ({b["n"] if b else 0}곳)</span><span class="v">{won(b["mean"]) if b else "–"}</span>
      </div>'''


    last = YE
    stats = f'''    <div class="stat">
      <span class="label">20{QL[0][-2:]}년 {QL[0][0]}분기 평균 전망</span>
{pair(0)}
      <span class="foot" id="gap4q"></span>
    </div>
    <div class="stat">
      <span class="label">20{QL[last][-2:]}년 {QL[last][0]}분기 평균 전망</span>
{pair(last)}
      <span class="foot">{D.get("lastFoot", "")}</span>
    </div>'''


    def statcells(x, sep=False):
        c = ' sep' if sep else ''
        if not x:
            return f'<td class="n big{c}">–</td><td class="n">–</td><td class="n">–</td><td class="n">0</td>'
        return f'<td class="n big{c}">{won(x["mean"])}</td><td class="n">{won(x["med"])}</td><td class="n">{won(x["lo"])}~{won(x["hi"])}</td><td class="n">{x["n"]}</td>'


    avg_rows = "\n".join(f'          <tr><td class="q">{q}</td>{statcells(ST["f"][i])}{statcells(ST["d"][i], True)}</tr>' for i, q in enumerate(QL))
    notes = "\n".join(f"      <li>{t}</li>" for t in D.get("notes", []))
    avg = f'''  <section id="avg">
    <div class="head">
      <h2>분기별 평균 전망치</h2>
      <p class="muted small">단순평균은 1원 단위 반올림. 기관당 가장 최근 분기 경로 한 세트만 사용(기준일에서 {WINDOW}일 이내 발표분). 기관 목록은 고정이 아니라 새 전망이 나오면 바뀐다. IB 평균 같은 집계치는 중복 집계를 피하려고 넣지 않았다.</p>
      <div class="seg dlbar" role="group" aria-label="전망 표 저장"><button type="button" data-fcdl="csv">표 저장(CSV)</button><button type="button" data-fcdl="xlsx">표 저장(엑셀)</button></div>
    </div>

    <div class="tbl">
      <table>
        <thead>
          <tr>
            <th rowspan="2" style="vertical-align:bottom">분기</th>
            <th class="grp" colspan="4"><span class="sw f"></span>외국계 기관</th>
            <th class="grp sep" colspan="4"><span class="sw d"></span>국내 기관</th>
          </tr>
          <tr>
            <th class="n">평균</th><th class="n">중앙값</th><th class="n">최저~최고</th><th class="n">N</th>
            <th class="n sep">평균</th><th class="n">중앙값</th><th class="n">최저~최고</th><th class="n">N</th>
          </tr>
        </thead>
        <tbody>
{avg_rows}
        </tbody>
      </table>
    </div>

    <div class="two">
      <div class="card incl">
        <span><span class="sw f" style="margin-right:6px;vertical-align:-1px"></span><b>외국계 평균에 들어간 기관</b></span>
        {who_lines("f")}
      </div>
      <div class="card incl">
        <span><span class="sw d" style="margin-right:6px;vertical-align:-1px"></span><b>국내 평균에 들어간 기관</b></span>
        {who_lines("d")}
      </div>
    </div>

    <ul class="notes">
{notes}
    </ul>
  </section>'''

    # ---- 블룸버그 비교
    QH = "".join(f'<th class="n">{q}</th>' for q in QL)


    def agg_row(a):
        lab = ('<span class="sw b dia" style="margin-right:8px;vertical-align:0"></span>' if a.get("chart") else "") + esc(a["n"]) + (f'<span class="sub">{esc(a["sub"])}</span>' if a.get("sub") else "")
        fn = a.get("fn", {})
        cells = "".join(cell(v, f'<sup class="fn">{fn[str(i)]}</sup>' if str(i) in fn else "") for i, v in enumerate(a["v"]))
        return f'          <tr><td class="inst">{lab}</td><td class="date">{esc(a["date"])}</td>{cells}<td class="src">{src(a["src"])}</td></tr>'


    def ours(lab, sw, g, href):
        cnt = "·".join(str(x["n"] if x else 0) for x in ST[g])
        cells = "".join(f'<td class="n">{won(x["mean"])}</td>' if x else '<td class="n empty">–</td>' for x in ST[g])
        return f'          <tr class="ours"><td class="inst"><span class="sw {sw}" style="margin-right:8px;vertical-align:0"></span>{lab}<span class="sub">{cnt}곳</span></td><td class="date">{span_dates(G[g])}</td>{cells}<td class="src"><a href="{href}">{"외국계" if g == "f" else "국내"} 기관 표</a></td></tr>'


    cons_rows = "\n".join(agg_row(a) for a in D["agg"])
    # 12/07 사용자: 외국계 기관 중 가장 최근 발표 5곳을 최신순으로(빌드할 때마다 inst 에서 자동으로 고름)
    IND_N = 5
    fresh = sorted((r for r in D["inst"] if r["g"] == "f" and not r.get("svy")), key=lambda r: r["pub"], reverse=True)[:IND_N]
    ind = [{"n": r["n"], "sub": " · ".join(x for x in (r.get("sub", ""), r.get("note", "")) if x), "date": f'{int(r["pub"][5:7])}/{int(r["pub"][8:10])} 발표',
            "v": r["v"], "src": r["src"][:1]} for r in fresh]
    ind_rows = (f'          <tr class="subhead"><td colspan="{NQ + 3}">비교용: 최근 발표된 외국계 기관 {len(ind)}곳(최신순)</td></tr>\n'
                + "".join(agg_row(a) + "\n" for a in ind)) if ind else ""
    consensus = f'''  <section id="consensus">
    <div class="head">
      <h2>집계·기관 비교</h2>
      <p class="muted small">{D.get("aggHead", "집계치는 개별 기관 응답을 이미 포함하므로 기관 평균에 넣지 않았다.")}</p>
    </div>

    <h3>분기별 비교</h3>
    <div class="tbl">
      <table>
        <thead><tr><th>집계</th><th>기준일</th>{QH}<th>출처</th></tr></thead>
        <tbody>
{cons_rows}
{ind_rows}          <tr class="subhead"><td colspan="{NQ + 3}">비교용: 이 자료의 기관 평균</td></tr>
{ours("외국계 평균", "f", "f", "#foreign")}
{ours("국내 평균", "d sq", "d", "#domestic")}
        </tbody>
      </table>
    </div>
{"".join(f'    <p class="small muted">{t}</p>' + chr(10) for t in D.get("aggNotes", []))}  </section>'''

    # ---- 최근 월평균·요인
    def factor_card(title, items):
        li = "\n".join(f"          <li>{t}</li>" for t in items)
        return f'''      <div class="card">
        <h3 style="margin-bottom:10px">{title}</h3>
        <ul class="plain">
{li}
        </ul>
      </div>'''


    now = f'''  <section id="now">
    <div class="head">
      <h2>최근 월평균 매매기준율</h2>
      <p class="muted small">{D["now"]["head"]}</p>
    </div>
    <div class="strip" id="strip"></div>

    <div class="two">
{factor_card("원화 강세 요인", D["now"]["up"])}
{factor_card("원화 약세(달러 강세) 요인", D["now"]["down"])}
    </div>
  </section>'''

    # ---- 3페이지
    HEAD = f'<thead><tr><th>기관</th><th>발표일</th><th>기준</th>{QH}<th>출처</th></tr></thead>'


    def inst_row(r):
        vn = r.get("vnote", {})
        cells = "".join(cell(v, f'<br><span class="muted small">{esc(vn[str(i)])}</span>' if str(i) in vn else "") for i, v in enumerate(r["v"]))
        return (f'          <tr><td class="inst">{esc(r["n"])}' + (f'<span class="sub">{esc(r["sub"])}</span>' if r.get("sub") else "")
                + f'</td><td class="date">{esc(r.get("pubShow", r["pub"]))}</td><td>{pill(r.get("basis", ""), r.get("note", ""))}</td>{cells}<td class="src">{src(r["src"])}</td></tr>')


    def view_row(v):
        return (f'          <tr><td class="inst">{esc(v["n"])}' + (f'<span class="sub">{esc(v["sub"])}</span>' if v.get("sub") else "")
                + f'</td><td class="dir"><span class="dirtag">{esc(v["dir"])}</span></td><td class="view">{v["view"]}</td><td class="src">{src(v["src"])}</td></tr>')


    FOLD_N = 5   # 12/07 사용자: 표는 최신순 5곳만, 나머지는 '전체 보기'로
    # 12/07 사용자: 분기 값이 다 있는 기관이 먼저, 같은 개수면 최신순
    FULL_FIRST = lambda r: (sum(v is not None for v in r["v"]), r["pub"])

    def vdate(v):   # 견해 표 sub 의 "M/D" 중 가장 늦은 날(9월 이후는 기준일 해, 그 전은 다음 해로 봄)
        ds = [(int(a), int(b)) for a, b in re.findall(r"(\d{1,2})/(\d{1,2})", v.get("sub", ""))]
        if not ds:
            return ""
        y = int(D["asof"][:4])
        return max(f"{y if m >= 7 else y + 1}-{m:02d}-{dd:02d}" for m, dd in ds)

    def fold(rows, tid):
        out = "\n".join(r if i < FOLD_N else r.replace("<tr>", '<tr class="x">', 1) for i, r in enumerate(rows))
        if len(rows) <= FOLD_N:
            return out, "", ""
        more = f"전체 보기 · {len(rows) - FOLD_N}곳 더"
        btn = (f'    <button type="button" class="tmore" aria-controls="{tid}" aria-expanded="false" data-more="{more}" data-less="접기">'
               f'<span>{more}</span><svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></button>\n')
        return out, f' fold" id="{tid}', btn

    def grp_section(g, sec, title, P):
        rows, fa, fb = fold([inst_row(r) for r in sorted(G[g], key=FULL_FIRST, reverse=True)], f"{sec}-inst")
        views, va, vb = fold([view_row(v) for v in sorted(P.get("views", []), key=vdate, reverse=True)], f"{sec}-views")
        foot = "".join(f'    <p class="small muted">{t}</p>\n' for t in P.get("foot", []))
        vfoot = "".join(f'    <p class="small muted">{t}</p>\n' for t in P.get("viewFoot", []))
        return f'''  <section id="{sec}">
    <div class="head">
      <h2><span class="sw {g}" style="width:12px;height:12px;margin-right:8px;vertical-align:2px"></span>{title}</h2>
      <p class="muted small">{P["head"]}</p>
    </div>
    <div class="tbl{fa}">
      <table>
        {HEAD}
        <tbody>
{rows}
        </tbody>
      </table>
    </div>
{fb}{foot}
    <h3>{P.get("viewTitle", "기관별 견해 요약")}</h3>
    <div class="tbl{va}">
      <table>
        <thead><tr><th>기관</th><th>방향</th><th>핵심 근거·수준</th><th>출처</th></tr></thead>
        <tbody>
{views}
        </tbody>
      </table>
    </div>
{vb}{vfoot}  </section>'''


    def ex_row(e):
        return (f'          <tr><td><span class="sw {e["g"]}"></span></td><td class="inst">{esc(e["n"])}</td><td class="date">{esc(e["pub"])}</td>'
                f'<td class="num small">{esc(e["val"])}</td><td class="small">{esc(e["why"])}</td><td class="src">{src(e["src"])}</td></tr>')


    def stale_ex(r):
        vals = " / ".join("–" if v is None else won(v) for v in r["v"])
        return {"g": r["g"], "n": r["n"], "pub": r["pub"], "val": f"{vals} ({QL[0]}~{QL[-1]})", "why": f"기준일 {WINDOW}일 전({cut.isoformat()})보다 이전 발표", "src": r["src"]}


    excluded_rows = "\n".join(ex_row(e) for e in [stale_ex(r) for r in stale] + D["excluded"])
    # 12/07: 표 저장(CSV·엑셀)용 자료. 화면 JS 가 이걸로 파일을 만든다(서버 없이, ver2 는 ver2 자료로 따로 생성됨)
    BAS = {"eop": "분기말", "avg": "분기평균", "": "미명시"}
    def surl(lst):
        return " ".join(u for _, u in (lst or [])) if not isinstance(lst, str) else ""
    DL = {"asof": D["asof"], "q": QL,
          "rows": [["외국계" if g == "f" else "국내", r["n"], r.get("sub", ""), r["pub"], BAS.get(r.get("basis", ""), r.get("basis", "")),
                    r.get("note", ""), r["v"], surl(r["src"])]
                   for g in ("f", "d") for r in sorted(G[g], key=FULL_FIRST, reverse=True)],
          "avg": [[lab, [x["mean"] if x else None for x in ST[g]], [x["n"] if x else 0 for x in ST[g]]] for g, lab in (("f", "외국계"), ("d", "국내"))],
          "agg": [[a["n"], a.get("sub", ""), a["date"], a["v"], surl(a["src"])] for a in D["agg"]]}
    dl_json = json.dumps(DL, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    method = "\n".join(f"      <li>{t}</li>" for t in D["method"])
    nxt = "\n".join(f"      <li>{t}</li>" for t in D["next"])
    p3 = f'''<script type="application/json" id="fcdl">{dl_json}</script>
{grp_section("f", "foreign", "외국계 기관", D["foreign"])}

  <!-- ============ 국내 ============ -->
{grp_section("d", "domestic", "국내 기관", D["domestic"])}

  <!-- ============ 기타 집계 ============ -->
  <section id="aggregates">
    <div class="head">
      <h2>기타 집계</h2>
      <p class="muted small">분기별 수치가 아닌 설문·포지션·기간형 집계. 개별 응답을 이미 포함하므로 기관 평균에는 넣지 않았다.</p>
    </div>
    <div class="two">
{D["aggregatesHtml"]}
    </div>
{"".join(f'    <p class="small muted">{t}</p>' + chr(10) for t in D.get("aggregatesNotes", []))}  </section>

  <!-- ============ 제외 ============ -->
  <section id="excluded">
    <div class="head">
      <h2>평균에서 뺀 자료</h2>
      <p class="muted small">출처는 있지만 기준일({D["asof"]})에서 {WINDOW}일이 넘었거나({cut.isoformat()} 이전), 같은 기관의 더 새 자료로 바뀌었거나, 분기 수치가 아니어서 평균에 넣지 않았다.</p>
    </div>
    <div class="tbl">
      <table>
        <thead><tr><th>구분</th><th>기관</th><th>발표일</th><th>수치</th><th>제외 사유</th><th>출처</th></tr></thead>
        <tbody>
{excluded_rows}
        </tbody>
      </table>
    </div>
    <p class="small muted">구분 점: <span class="sw f" style="vertical-align:-1px"></span> 외국계 · <span class="sw d" style="vertical-align:-1px"></span> 국내</p>
  </section>

  <!-- ============ 방법 ============ -->
  <section id="method">
    <div class="head">
      <h2>산출 기준과 한계</h2>
    </div>
    <ul class="plain">
      <li><b>기관 목록은 고정하지 않는다.</b> 기준일에서 {WINDOW}일 안({cut.isoformat()} 이후)에 분기 경로를 낸 기관만 평균에 넣는다. 새 기관이 전망을 내면 들어오고, 오래된 전망은 자동으로 '평균에서 뺀 자료'로 옮겨진다.</li>
      <li><b>기관당 한 세트.</b> 가장 최근의 분기 경로만 쓴다. 설문 응답과 자체 보고서가 함께 있으면 더 늦게 나온 것을 쓴다.</li>
{method}
    </ul>
  </section>

  <!-- ============ 다음 ============ -->
  <section id="next">
    <div class="head">
      <h2>다음 업데이트 일정</h2>
      <p class="muted small">작년 발표일 기준 추정.</p>
    </div>
    <ul class="plain">
{nxt}
    </ul>
  </section>'''


    # ---- 끼워 넣기
    def put(name, body):
        nonlocal s
        a, b = f"<!--FC:{name}-->", f"<!--/FC:{name}-->"
        assert s.count(a) == 1 and s.count(b) == 1, name
        i, j = s.index(a) + len(a), s.index(b)
        s = s[:i] + "\n" + body + "\n" + s[j:]


    put("p2intro", p2intro)
    put("stats", stats)
    put("avg", avg)
    put("consensus", consensus)
    put("now", now)
    put("p3", p3)
    BA = f'({D["bloombergAsof"]} 기준)' if D.get("bloombergAsof") else ""   # 12/07: 새 인용이 없어 가장 최근 값을 기준일 붙여 그림
    BL = f'        <span><span class="sw dash b"></span><span class="sw b dia"></span>블룸버그 컨센서스{BA}</span>'
    put("blg", BL if any(v is not None for v in D["bloomberg"]) else "")

    js_inst = "  var INST={\n" + ",\n".join(
        f"    {g}:{{" + ",".join(f'"{r["n"]}":[' + ",".join("null" if v is None else str(r0(v)) for v in r["v"]) + "]" for r in G[g]) + "}" for g in ("f", "d")) + "\n  };"
    s = re.sub(r"  var INST=\{.*?\n  \};", lambda m: js_inst, s, count=1, flags=re.S)
    b = D["bloomberg"]
    s = re.sub(r'\{key:"b",label:"블룸버그 컨센서스[^"]*",short:"블룸버그[^"]*",shape:"r",st:\[[^\]]*\]', lambda m: '{key:"b",label:"블룸버그 컨센서스' + BA + '",short:"블룸버그' + BA + '",shape:"r",st:[' + ",".join("null" if v is None else str(v) for v in b) + "]", s, count=1)
    s = re.sub(r"전망 작성 기준일 \d{4}-\d{2}-\d{2} · 공개 웹 출처", f"전망 작성 기준일 {D['asof']} · 공개 웹 출처", s)
    log(f"기준일 {D['asof']} · 평균 대상 {cut} 이후 · 외국계 {nf}곳 · 국내 {nd}곳 · 기간 지나 빠짐 {len(stale)}곳")
    for g in ("f", "d"):
        log(g, " | ".join(f"{q} {won(x['mean'])} N{x['n']}" if x else f"{q} –" for q, x in zip(QL, ST[g])))
    return s, {"G": G, "ST": ST, "QL": QL, "YE": YE, "cut": cut, "stale": stale}


if __name__ == "__main__":
    out, _ = build(HTML.read_text(encoding="utf-8"), json.loads(DATA.read_text(encoding="utf-8")))
    HTML.write_text(out, encoding="utf-8")
