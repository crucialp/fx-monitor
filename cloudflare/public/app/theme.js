/* 화면 밝기(2026-12-04): 사이트와 같은 저장값 fx-theme(light|dark, 없으면 휴대폰 설정)을 그리기 전에 적용.
   CSP 가 인라인 스크립트를 막아 별도 파일로 <head> 에서 동기 로드한다. */
try { var th = localStorage.getItem("fx-theme"); if (th === "light" || th === "dark") document.documentElement.setAttribute("data-theme", th); } catch (e) {}
