"""분기 넘김 (2026-12-16)

분기가 끝나면(한국 날짜로 새 분기 첫날부터) 원/달러·엔·유로 전망의 5개 분기 열을 한 칸 민다.
  예) 2027-01-01 이후: 4Q26 1Q27 2Q27 3Q27 4Q27 → 1Q27 2Q27 3Q27 4Q27 1Q28

고치는 곳
  - docs/index.html 의 var QD(분기말 날짜)·var QL(분기 이름)
  - forecast/usd.json 의 inst·own·agg 각 행의 v, vnote(칸 번호 키), bloomberg
  - docs/index.html 의 FX2(엔·유로) inst·agg·b 의 v
값은 분기 이름으로 옮긴다(지난 분기 값은 버리고 새 분기는 빈칸). 남은 분기에 값이 하나도 없는 inst 행은
excluded(평균에서 뺀 자료)로 옮기고, own 행은 지운다.
문장(lede·notes·견해 등)은 자동으로 고치지 않는다. 지난 분기 이름이 남은 곳을 usd.json 의 "roll" 에 적어 두면
평일 리서치(관리자 승인)가 고친 뒤 "roll" 을 지운다.

사용: python scripts/quarter_roll.py [--today 2027-01-01] [--root 다른 폴더]
  넘길 게 없으면 아무것도 바꾸지 않고 "분기 넘김 없음" 을 찍는다. 넘겼으면 종료 코드 10.
  이어서 python scripts/forecast_build.py → forecast_check.py 를 돌린다(update.yml 이 함).
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

NQ = 5


def q_of(d):
    return d.year, (d.month - 1) // 3 + 1


def q_label(y, q):
    return f"{q}Q{y % 100:02d}"


def q_end(y, q):
    return dt.date(y, q * 3, 31 if q in (1, 4) else 30).isoformat()


def window(today):
    y, q = q_of(today)
    out = []
    for _ in range(NQ):
        out.append((q_label(y, q), q_end(y, q)))
        q += 1
        if q == 5:
            y, q = y + 1, 1
    return [a for a, _ in out], [b for _, b in out]


def remap(v, old, new):
    return [v[old.index(q)] if q in old and old.index(q) < len(v) else None for q in new]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    a = ap.parse_args()
    root = Path(a.root)
    HTML, DATA = root / "docs" / "index.html", root / "forecast" / "usd.json"
    today = dt.date.fromisoformat(a.today) if a.today else dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()

    s = HTML.read_text(encoding="utf-8")
    mq, md = re.search(r"var QL=\[(.*?)\];", s), re.search(r"var QD=\[(.*?)\];", s)
    old = json.loads("[" + mq.group(1) + "]")
    new, nd = window(today)
    if new == old:
        print(f"분기 넘김 없음 ({old[0]}~{old[-1]})")
        return 0
    if new[0] not in old:   # 뒤로 가거나(시계 오류) 두 분기 넘게 건너뛰면 멈춘다
        sys.exit(f"분기 넘김 중단: 지금 {old} → 계산 {new}. 날짜를 확인하세요.")
    gone = [q for q in old if q not in new]
    print(f"분기 넘김: {old[0]}~{old[-1]} → {new[0]}~{new[-1]} (빠지는 분기 {', '.join(gone)})")

    D = json.loads(DATA.read_text(encoding="utf-8"))
    keep = []
    oldv = lambda r: " / ".join("-" if x is None else f"{x:,}" for x in r["_old"])
    for r in D["inst"]:
        r["_old"] = list(r.get("v") or [])
        r["v"] = remap(r["v"], old, new) if r.get("v") else r.get("v")
        if "vnote" in r:
            vn = {str(new.index(old[int(k)])): t for k, t in r["vnote"].items() if int(k) < len(old) and old[int(k)] in new}
            if vn:
                r["vnote"] = vn
            else:
                del r["vnote"]
        if r.get("v") and all(x is None for x in r["v"]):
            e = {"g": r["g"], "n": r["n"], "pub": r["pub"], "val": f"{oldv(r)} ({old[0]}~{old[-1]})",
                 "why": f"값이 지난 분기({', '.join(gone)})에만 있음. {today.isoformat()} 분기 넘김", "src": r["src"]}
            if r.get("svy"):
                e["svy"] = True
            D["excluded"].insert(0, e)
            print(f"  평균 제외로 옮김: {r['n']}")
            continue
        keep.append(r)
    for r in D["inst"]:
        r.pop("_old", None)
    D["inst"] = keep
    own = []
    for r in D.get("own", []):
        r["v"] = remap(r["v"], old, new)
        if all(x is None for x in r["v"]):
            print(f"  own 에서 지움: {r['n']}")
            continue
        own.append(r)
    if "own" in D:
        D["own"] = own
    for r in D.get("agg", []):
        if isinstance(r.get("v"), list):
            r["v"] = remap(r["v"], old, new)
    if isinstance(D.get("bloomberg"), list):
        D["bloomberg"] = remap(D["bloomberg"], old, new)

    # 지난 분기 이름이 남은 문장(자동으로 못 고침) → 리서치가 고칠 목록
    pat = re.compile("|".join(map(re.escape, gone)))
    stale = []

    def walk(x, p):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in ("excluded", "src", "roll"):
                    walk(v, f"{p}.{k}" if p else k)
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{p}[{i}]")
        elif isinstance(x, str) and pat.search(x):
            stale.append(p)
    walk(D, "")
    D["roll"] = {"date": today.isoformat(), "from": old, "to": new, "gone": gone, "text": stale,
                 "todo": "지난 분기 이름이 남은 문장을 새 분기 기준으로 고치고 이 roll 항목을 지운다"}

    # 엔·유로(FX2)
    m = re.search(r"/\*FX2-DATA\*/var FX2=(.*?);/\*FX2-END\*/", s, re.S)
    if m:
        F = json.loads(m.group(1))
        for c in F.values():
            for r in c.get("inst", []) + c.get("agg", []):
                if isinstance(r.get("v"), list):
                    r["v"] = remap(r["v"], old, new)
            if isinstance(c.get("b"), dict) and isinstance(c["b"].get("v"), list):
                c["b"]["v"] = remap(c["b"]["v"], old, new)
            for r in c.get("inst", []):
                if isinstance(r.get("v"), list) and all(x is None for x in r["v"]):
                    print(f"  {c.get('title')}: 지난 분기 값만 있어 뺌 {r['n']}")
            c["inst"] = [r for r in c.get("inst", []) if not (isinstance(r.get("v"), list) and all(x is None for x in r["v"]))]
            for k in ("notes", "views", "missing", "method"):
                if pat.search(json.dumps(c.get(k, ""), ensure_ascii=False)):
                    D["roll"]["text"].append(f"FX2({c.get('title')}).{k}")
        s = s[:m.start(1)] + json.dumps(F, ensure_ascii=False, separators=(",", ":")) + s[m.end(1):]

    DATA.write_text(json.dumps(D, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  문장 점검 대상 {len(D['roll']['text'])}곳 → usd.json roll.text")
    mq = re.search(r"var QL=\[(.*?)\];", s)
    s = s[:mq.start(1)] + ",".join(json.dumps(q) for q in new) + s[mq.end(1):]
    md = re.search(r"var QD=\[(.*?)\];", s)
    s = s[:md.start(1)] + ",".join(json.dumps(q) for q in nd) + s[md.end(1):]
    HTML.write_text(s, encoding="utf-8")
    return 10


if __name__ == "__main__":
    sys.exit(main())
