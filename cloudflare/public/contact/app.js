/* 문의 화면 — 보내기만 한다(읽기는 운영자 /admin/inquiries). 화면 글자는 모두 textContent 로 넣는다.
   알림 문구는 i18n.js 의 CT(키) — 접속 나라에 맞춘 언어(한국어·English·日本語·简体中文·繁體中文). 서버에도 lang 을 보내 오류 문구를 같은 언어로 받는다. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var CT = window.CT || function (k) { return k; };
  var LANG = document.documentElement.lang || "ko";
  var f = $("f"), err = $("ferr"), send = $("fsend");
  function count() { $("fcount").textContent = $("fbody").value.length.toLocaleString("en-US") + " / 3,000"; }
  $("fbody").addEventListener("input", count);
  count();
  f.addEventListener("submit", function (ev) {
    ev.preventDefault();
    err.textContent = "";
    var k = f.querySelector('input[name="kind"]:checked');
    var b = { kind: k ? k.value : "", title: $("ftitle").value, body: $("fbody").value, name: $("fname").value, email: $("femail").value, agree: $("fagree").checked, hp: $("fhp").value, lang: LANG };
    if (!b.kind) { err.textContent = CT("eKind"); return; }
    if (!b.title.trim()) { err.textContent = CT("eTitle"); $("ftitle").focus(); return; }
    if (b.body.trim().length < 5) { err.textContent = CT("eBody"); $("fbody").focus(); return; }
    if (!b.agree) { err.textContent = CT("eAgree"); return; }
    send.disabled = true; send.textContent = CT("sending");
    fetch("/api/contact", { method: "POST", headers: { "content-type": "application/json" }, credentials: "same-origin", body: JSON.stringify(b) })
      .then(function (r) { return r.json().catch(function () { return { error: CT("eServer") }; }); })
      .then(function (j) {
        if (j.error) { err.textContent = j.error; return; }
        f.hidden = true; $("done").hidden = false;
        $("donemsg").textContent = (j.id ? CT("receipt") + j.id + " · " : "") + (b.email.trim() ? CT("replyYes") : CT("replyNo"));
        f.reset(); count();
      })
      .catch(function () { err.textContent = CT("eNet"); })
      .then(function () { send.disabled = false; send.textContent = CT("send"); });
  });
  $("again").addEventListener("click", function () { $("done").hidden = true; f.hidden = false; $("ftitle").focus(); });
})();
