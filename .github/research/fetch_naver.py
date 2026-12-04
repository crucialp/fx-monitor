"""네이버 리서치(국내 증권사 보고서)를 리서치 작업 전에 미리 받아 텍스트로 둔다(2026-12-04).

GitHub Actions 안의 Claude 는 네이버 리서치 JSON 을 WebFetch 로 열지 못했다(12/03 실행 기록 "접속이 막혀").
그래서 이 스크립트가 curl 처럼 직접 받아 research_inputs/naver/ 에 놓고, Claude 는 Read 로 읽기만 한다.
- 목록: stock.naver.com/api/stockSecurity/researches/v2/{economy|invest|debenture|market}?size=N (page 는 안 먹음, size 만 먹고 최대 50)
- 상세: .../{분류}/{nid} → attachUrl(PDF) → pdftotext
- forecast/usd.json 의 asof(직전 기준일) 2일 전부터 올라온 보고서만. 본문에 원/달러 낱말이 있는 것만 텍스트를 남기고
  나머지는 목록(index.md)에만 적는다(읽을 양 줄이기).
사용: python .github/research/fetch_naver.py   (pdftotext 필요: apt-get install poppler-utils)
"""
import datetime as dt
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research_inputs" / "naver"
API = "https://stock.naver.com/api/stockSecurity/researches/v2/"
CATS = ["economy", "invest", "debenture", "market"]
FX = re.compile(r"원/달러|달러/원|원/\$|원달러|원·달러|달러-원|원-달러|USD/KRW|USDKRW|달러원|환율")
UA = {"user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
      "accept-language": "ko-KR,ko;q=0.9", "referer": "https://stock.naver.com/"}


def get(url, binary=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
    return b if binary else json.loads(b.decode("utf-8"))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    asof = json.loads((ROOT / "forecast" / "usd.json").read_text(encoding="utf-8"))["asof"]
    cut = (dt.date.fromisoformat(asof) - dt.timedelta(days=2)).isoformat()
    rows, kept, errs = [], 0, []
    for cat in CATS:
        items = []
        try:   # 최근 순 50개(최대치, 60 이상은 400 오류). 분류마다 보통 1~3주치
            items = get(f"{API}{cat}?size=50").get("items") or []
        except Exception as e:
            errs.append(f"{cat}: {e}")
        if items and (items[-1].get("writeDate") or "") >= cut:
            errs.append(f"{cat}: 최근 50건이 {items[-1].get('writeDate')} 까지라 그 전({cut}~) 보고서는 빠졌을 수 있음")
        seen = set()
        for x in items:
            if (x.get("writeDate") or "") < cut or x["nid"] in seen:
                continue
            seen.add(x["nid"])
            nid, title, broker, date = x["nid"], x.get("title", ""), x.get("brokerName", ""), x.get("writeDate", "")
            pdf, note = "", ""
            try:
                d = get(f"{API}{cat}/{nid}")
                pdf = d.get("attachUrl") or ""
                if pdf:
                    p = OUT / f"{cat}_{nid}.pdf"
                    p.write_bytes(get(pdf, binary=True))
                    try:
                        txt = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(p), "-"], capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
                    finally:
                        p.unlink()
                    if FX.search(txt):
                        (OUT / f"{cat}_{nid}.txt").write_text(f"# {broker} · {title} · {date}\n# 원문 PDF: {pdf}\n\n{txt}", encoding="utf-8")
                        note = f"텍스트 {cat}_{nid}.txt"
                        kept += 1
                    else:
                        note = "원/달러 언급 없음"
                else:
                    note = "PDF 없음"
            except Exception as e:
                note = f"받기 실패: {e}"
            rows.append(f"| {date} | {broker} | {title} | {cat} | {note} | {pdf} |")
            time.sleep(0.3)
    idx = [f"# 네이버 리서치 {cut} 이후 ({len(rows)}건, 원/달러 언급 텍스트 {kept}건)", "",
           "| 날짜 | 증권사 | 제목 | 분류 | 결과 | PDF |", "|---|---|---|---|---|---|", *rows]
    if errs:
        idx += ["", "## 목록 받기 실패", *[f"- {e}" for e in errs]]
    (OUT / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    print(f"naver: {len(rows)}건, 텍스트 {kept}건, 실패 {len(errs)}")


if __name__ == "__main__":
    sys.exit(main())
