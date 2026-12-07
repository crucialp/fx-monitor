"""forecast/usd.json 안전 검사(2026-12-07, 사용자: "AI 해킹 대비").

자동 리서치는 Claude 가 웹 페이지·PDF 를 읽고 usd.json 을 고친다. 읽은 페이지에 숨은 지시(프롬프트 주입)가 있으면
usd.json 문장 칸에 스크립트나 이상한 링크, 엉뚱한 숫자가 들어갈 수 있고, 그 문장은 사이트 HTML 에 그대로 찍힌다.
그래서 반영 전에 기계적으로 막는다. 하나라도 걸리면 종료 코드 1(워크플로가 초안을 만들지 않음).
- 태그: 지금 쓰는 표·강조·링크 태그만. 속성은 class·href·target·rel·colspan 만. on…= 같은 이벤트 속성, style 금지.
- 링크: https:// 또는 페이지 안(#…, /…)만. javascript:·data: 등 금지.
- 출처 목록(src)의 주소도 https:// 만.
- 숫자: 원/달러 전망 값은 1,000~2,000원 사이만.
사용: python scripts/forecast_guard.py [usd.json 경로]
"""
import json
import re
import sys
from pathlib import Path

P = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "forecast" / "usd.json"
TAGS = {"a", "b", "strong", "em", "i", "sup", "sub", "span", "br", "small", "p", "div",
        "table", "thead", "tbody", "tr", "th", "td", "ul", "ol", "li", "code"}
ATTRS = {"class", "href", "target", "rel", "colspan"}
HREF = re.compile(r"^(https://|#|/(?!/))")
LO, HI = 1000, 2000
bad = []


def text(path, s):
    if re.search(r"javascript:|vbscript:|data:text|&#|\\u00|<!--|<\s*script|<\s*iframe|<\s*img|<\s*svg|<\s*style|srcdoc", s, re.I):
        bad.append(f"{path}: 금지된 표현 {s[:80]!r}")
    for m in re.finditer(r"<\s*(/?)\s*([^\s>/]+)([^>]*)>", s):
        tag, rest = m.group(2).lower(), m.group(3)
        if tag not in TAGS:
            bad.append(f"{path}: 허용되지 않은 태그 <{tag}>")
            continue
        body = re.sub(r'([\w-]+)\s*=\s*"[^"]*"', "", rest)
        if re.search(r"[=']", body):
            bad.append(f"{path}: 따옴표 없는 속성 {rest[:60]!r}")
        for a, v in re.findall(r'([\w-]+)\s*=\s*"([^"]*)"', rest):
            if a.lower() not in ATTRS:
                bad.append(f"{path}: 허용되지 않은 속성 {a}= in <{tag}>")
            if a.lower() == "href" and not HREF.match(v):
                bad.append(f"{path}: 링크 주소 {v[:80]!r}")
    if re.search(r"<[^>]*$", s):
        bad.append(f"{path}: 닫히지 않은 태그 {s[:80]!r}")


def walk(x, path):
    if isinstance(x, str):
        text(path, x)
    elif isinstance(x, dict):
        for k, v in x.items():
            walk(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            walk(v, f"{path}[{i}]")


def urls(rows, name):
    for i, r in enumerate(rows or []):
        for s in r.get("src") or []:
            u = s[1] if isinstance(s, list) and len(s) > 1 else None
            if u is not None and not str(u).startswith("https://"):
                bad.append(f"{name}[{i}].src: https 가 아닌 주소 {str(u)[:80]!r}")


def nums(vals, path):
    for j, v in enumerate(vals or []):
        if v is None:
            continue
        if not isinstance(v, (int, float)) or not (LO <= v <= HI):
            bad.append(f"{path}[{j}]: 범위 밖 값 {v!r}")


D = json.loads(P.read_text(encoding="utf-8"))
walk(D, "usd")
for k in ("inst", "own", "agg"):
    urls(D.get(k), k)
    for i, r in enumerate(D.get(k) or []):
        nums(r.get("v"), f"{k}[{i}].v")
urls(D.get("excluded"), "excluded")
nums(D.get("bloomberg"), "bloomberg")

if bad:
    print("안전 검사 실패:")
    print("\n".join("  " + b for b in bad[:50]))
    sys.exit(1)
print("안전 검사 통과")
