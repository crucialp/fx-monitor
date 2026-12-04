/* 화면 밝기: 환율 조회 머리줄에서 고른 값(fx-theme)을 따른다(2026-12-04) */
try { var th = localStorage.getItem('fx-theme'); if (th === 'light' || th === 'dark') document.documentElement.setAttribute('data-theme', th); } catch (e) {}
/* 문의 화면 외국어 — <html lang> 은 서버(functions/contact/_middleware.js)가 접속 나라로 정해 준다. 고르는 칸 없음.
   한국어 화면 글자는 index.html 에 그대로 있고, 여기서는 data-i18n(글자)·data-i18n-ph(입력 안내)·data-i18n-aria(읽기 이름)를 바꾼다.
   배열 값 ["굵은 머리", "나머지"] 은 안내 목록의 <b>머리.</b> 나머지 꼴. 모두 textContent 로만 넣는다.
   app.js 의 알림 문구는 window.CT(키) 로 꺼낸다. 서버 오류 문구는 서버가 lang 을 받아 같은 언어로 돌려준다. */
(function () {
  "use strict";
  var KO = {
    eKind: "문의 종류를 골라 주세요.", eTitle: "제목을 적어 주세요.", eBody: "내용을 조금 더 적어 주세요.",
    eAgree: "개인정보 수집·이용에 동의해야 보낼 수 있습니다.", send: "보내기", sending: "보내는 중…",
    eServer: "잠시 문제가 생겼습니다. 조금 뒤 다시 보내 주세요.", eNet: "보내지 못했습니다. 인터넷 연결을 확인하고 다시 보내 주세요.",
    receipt: "접수 번호 ", replyYes: "적어 주신 이메일로 답장드리겠습니다.",
    replyNo: "이메일을 적지 않으셔서 따로 답장은 드리지 못합니다. 보내 주신 내용은 운영자가 확인합니다."
  };
  var D = {
    en: {
      title: "Contact", sbFx: "Exchange rates", sbRates: "Rate monitor", sbCom: "Community", sbAsk: "Contact",
      eyebrow: "USD/KRW · Rates · Message the operator",
      updmsg: "Only the site operator reads your message. Leave your email if you'd like a reply.",
      tocWrite: "Write a message", tocPrivacy: "Personal information notice", tocLimits: "Replies & limits",
      h2: "Send to the operator",
      lead: "Questions about using the site, errors in exchange-rate or interest-rate data, feature suggestions, or any other feedback. Your message is not shown to other visitors. Please write in English.",
      lead2: "Questions about using the site, errors in exchange-rate or interest-rate data, feature suggestions, advertising and partnerships, or any other feedback. Your message is not shown to other visitors. Please write in English.",
      kindLabel: "Topic", k1: "Using the site", k2: "Report a data error", k3: "Suggestion", k4: "Advertising & partnerships", k5: "Other",
      fTitle: "Subject", fBody: "Message", phBody: "If you're reporting an error, please tell us which page and which number.",
      fName: "Name or nickname", opt: "(optional)", fEmail: "Email for a reply",
      agree: "[Required] I agree to the collection and use of the information listed in the \"Personal information notice\" below so that my message can be handled.",
      sendNote: "Up to 1 per minute, 5 per day", doneH: "Sent", again: "Write another",
      p1: ["What we collect.", "Topic, subject and message; your name (nickname) and email if you give them; and, to fight spam, your IP address and browser information."],
      p2: ["Why.", "To read and answer your message and to block spam and abuse. We don't use it for anything else or give it to anyone."],
      p3: ["How long.", "IP address and browser information for 90 days; your message, name and email are deleted 1 year after we receive them. Ask us and we'll delete them right away."],
      p4: ["Your right to refuse.", "You may decline, but then the message can't be sent. Name and email are optional (without an email we can't reply)."],
      l1: ["Replies.", "The operator replies by email only to messages that include an email address. This site is run by one person, so it may take a few days."],
      l2: ["No investment advice.", "We don't answer personal questions about exchange-rate or interest-rate forecasts or when to buy or sell."],
      l3: ["Limits.", "1 message per minute, 3 per hour, 5 per day. Subject up to 80 characters, message up to 3,000. Promotional content is not accepted."],
      foot1: "Send questions and suggestions to the operator of Exchange rates · Rate monitor.",
      foot1v2: "Send questions and suggestions to the operator of Exchange rates · Rate monitor · Community.",
      foot2: "When you send a message, your IP address and browser information are kept for 90 days to fight spam ·",
      policy: "Privacy policy (Korean)",
      eKind: "Please choose a topic.", eTitle: "Please enter a subject.", eBody: "Please write a little more.",
      eAgree: "You need to agree to the personal information notice to send your message.", send: "Send", sending: "Sending…",
      eServer: "Something went wrong. Please try again in a moment.", eNet: "Couldn't send. Please check your internet connection and try again.",
      receipt: "Reference no. ", replyYes: "We'll reply to the email address you gave.",
      replyNo: "You didn't leave an email address, so we can't reply, but the operator will read your message."
    },
    ja: {
      title: "お問い合わせ", sbFx: "為替レート", sbRates: "金利モニター", sbCom: "コミュニティ", sbAsk: "お問い合わせ",
      eyebrow: "USD/KRW · 金利 · 運営者へのお問い合わせ",
      updmsg: "送信内容は運営者だけが読みます。返信が必要な場合はメールアドレスをご記入ください。",
      tocWrite: "お問い合わせを書く", tocPrivacy: "個人情報の収集・利用について", tocLimits: "対応・制限",
      h2: "運営者に送る",
      lead: "サイトの使い方、為替・金利データの誤り、追加してほしい機能などのご提案、その他のご意見をお送りください。送信内容がほかの利用者に表示されることはありません。日本語でご記入いただけます。",
      lead2: "サイトの使い方、為替・金利データの誤り、追加してほしい機能などのご提案、広告・提携、その他のご意見をお送りください。送信内容がほかの利用者に表示されることはありません。日本語でご記入いただけます。",
      kindLabel: "お問い合わせの種類", k1: "サイトの使い方", k2: "データの誤りを報告", k3: "ご提案", k4: "広告・提携", k5: "その他",
      fTitle: "件名", fBody: "内容", phBody: "誤りの報告の場合は、どのページのどの数値かもお書きください。",
      fName: "お名前またはニックネーム", opt: "（任意）", fEmail: "返信用メールアドレス",
      agree: "［必須］お問い合わせ対応のため、下記「個人情報の収集・利用について」の項目を収集・利用することに同意します。",
      sendNote: "1分に1件、1日5件まで", doneH: "送信しました", again: "もう1件書く",
      p1: ["収集する項目。", "お問い合わせの種類・件名・内容、ご記入いただいた場合はお名前（ニックネーム）・メールアドレス。スパム対策のため接続IPとブラウザ情報。"],
      p2: ["利用目的。", "お問い合わせの確認と返信、連投・悪意ある送信の防止。それ以外の目的に使ったり、第三者に提供したりしません。"],
      p3: ["保管期間。", "IP・ブラウザ情報は90日、お問い合わせ内容とお名前・メールアドレスは受信日から1年保管した後に削除します。削除のご依頼があればすぐに削除します。"],
      p4: ["拒否する権利。", "同意しないこともできますが、その場合はお問い合わせを送信できません。お名前・メールアドレスは書かなくても構いません（その場合は返信できません）。"],
      l1: ["返信。", "メールアドレスが書かれたお問い合わせにのみ、運営者が直接メールで返信します。個人運営のサイトのため、数日かかることがあります。"],
      l2: ["投資相談には応じません。", "為替・金利の見通しや売買のタイミングについての個別のご相談にはお答えしません。"],
      l3: ["制限。", "1分に1件、1時間に3件、1日5件。件名80文字・内容3,000文字まで。宣伝目的の文言は送信できません。"],
      foot1: "為替レート・金利モニターの運営者にお問い合わせ・ご提案を送るページです。",
      foot1v2: "為替レート・金利モニター・コミュニティの運営者にお問い合わせ・ご提案を送るページです。",
      foot2: "送信すると、スパム対策のため接続IPとブラウザ情報が90日間保存されます ·",
      policy: "プライバシーポリシー（韓国語）",
      eKind: "お問い合わせの種類を選んでください。", eTitle: "件名を入力してください。", eBody: "内容をもう少し詳しくお書きください。",
      eAgree: "個人情報の収集・利用に同意しないと送信できません。", send: "送信", sending: "送信中…",
      eServer: "問題が発生しました。少し時間をおいてもう一度お送りください。", eNet: "送信できませんでした。インターネット接続を確認して、もう一度お送りください。",
      receipt: "受付番号 ", replyYes: "ご記入のメールアドレスに返信いたします。",
      replyNo: "メールアドレスのご記入がないため返信はできませんが、内容は運営者が確認します。"
    },
    "zh-Hans": {
      title: "联系我们", sbFx: "汇率查询", sbRates: "利率监测", sbCom: "社区", sbAsk: "联系我们",
      eyebrow: "USD/KRW · 利率 · 联系运营者",
      updmsg: "您发送的内容只有运营者能看到。如需回复，请留下电子邮箱。",
      tocWrite: "填写留言", tocPrivacy: "个人信息收集与使用说明", tocLimits: "处理与限制",
      h2: "发送给运营者",
      lead: "网站使用方法、汇率或利率数据错误、功能建议及其他意见，欢迎发送。您的留言不会显示给其他用户。可以用中文填写。",
      lead2: "网站使用方法、汇率或利率数据错误、功能建议、广告与合作及其他意见，欢迎发送。您的留言不会显示给其他用户。可以用中文填写。",
      kindLabel: "留言类型", k1: "网站使用", k2: "报告数据错误", k3: "建议", k4: "广告与合作", k5: "其他",
      fTitle: "标题", fBody: "内容", phBody: "如果是报告错误，请写明是哪个页面、哪个数字。",
      fName: "姓名或昵称", opt: "（选填）", fEmail: "回复用电子邮箱",
      agree: "［必选］为处理留言，我同意收集和使用下方“个人信息收集与使用说明”中列出的信息。",
      sendNote: "每分钟1条，每天最多5条", doneH: "已发送", again: "再写一条",
      p1: ["收集项目。", "留言类型、标题、内容；如有填写，还包括姓名（昵称）和电子邮箱。为防范垃圾信息，另收集访问IP和浏览器信息。"],
      p2: ["使用目的。", "确认并回复留言，防止刷屏和恶意发送。不会用于其他用途，也不会提供给他人。"],
      p3: ["保存期限。", "IP和浏览器信息保存90天；留言内容及姓名、电子邮箱自收到之日起保存1年后删除。如您要求删除，我们会立即删除。"],
      p4: ["拒绝的权利。", "您可以不同意，但这样将无法发送留言。姓名和电子邮箱可以不填（不填则无法回复）。"],
      l1: ["回复。", "只有留下电子邮箱的留言，运营者才会通过邮件直接回复。本站由个人运营，可能需要几天时间。"],
      l2: ["不提供投资咨询。", "不回答有关汇率、利率走势或买卖时机的个人咨询。"],
      l3: ["限制。", "每分钟1条、每小时3条、每天5条。标题最多80字，内容最多3,000字。不能发送推广内容。"],
      foot1: "向“汇率查询”和“利率监测”运营者发送咨询与建议的页面。",
      foot1v2: "向“汇率查询”“利率监测”和“社区”运营者发送咨询与建议的页面。",
      foot2: "发送留言后，为防范垃圾信息，访问IP和浏览器信息将保存90天 ·",
      policy: "隐私政策（韩文）",
      eKind: "请选择留言类型。", eTitle: "请填写标题。", eBody: "请再多写一些内容。",
      eAgree: "须同意个人信息的收集与使用才能发送。", send: "发送", sending: "正在发送…",
      eServer: "出现了问题，请稍后再试。", eNet: "发送失败。请检查网络连接后重试。",
      receipt: "受理编号 ", replyYes: "我们会回复到您填写的电子邮箱。",
      replyNo: "您没有留下电子邮箱，因此无法回复，但运营者会阅读您的留言。"
    },
    "zh-Hant": {
      title: "聯絡我們", sbFx: "匯率查詢", sbRates: "利率監測", sbCom: "社群", sbAsk: "聯絡我們",
      eyebrow: "USD/KRW · 利率 · 聯絡營運者",
      updmsg: "您送出的內容只有營運者看得到。如需回覆，請留下電子郵件。",
      tocWrite: "填寫留言", tocPrivacy: "個人資料蒐集與使用說明", tocLimits: "處理與限制",
      h2: "傳送給營運者",
      lead: "網站使用方式、匯率或利率資料錯誤、功能建議及其他意見，歡迎傳送。您的留言不會顯示給其他使用者。可以用中文填寫。",
      lead2: "網站使用方式、匯率或利率資料錯誤、功能建議、廣告與合作及其他意見，歡迎傳送。您的留言不會顯示給其他使用者。可以用中文填寫。",
      kindLabel: "留言類型", k1: "網站使用", k2: "回報資料錯誤", k3: "建議", k4: "廣告與合作", k5: "其他",
      fTitle: "標題", fBody: "內容", phBody: "如果是回報錯誤，請寫明是哪個頁面、哪個數字。",
      fName: "姓名或暱稱", opt: "（選填）", fEmail: "回覆用電子郵件",
      agree: "［必選］為處理留言，我同意蒐集及使用下方「個人資料蒐集與使用說明」中列出的資料。",
      sendNote: "每分鐘1則，每天最多5則", doneH: "已送出", again: "再寫一則",
      p1: ["蒐集項目。", "留言類型、標題、內容；如有填寫，另包括姓名（暱稱）與電子郵件。為防範垃圾訊息，另蒐集連線IP與瀏覽器資訊。"],
      p2: ["使用目的。", "確認並回覆留言，防止洗版與惡意傳送。不會用於其他用途，也不會提供給他人。"],
      p3: ["保存期限。", "IP與瀏覽器資訊保存90天；留言內容及姓名、電子郵件自收到之日起保存1年後刪除。如您要求刪除，我們會立即刪除。"],
      p4: ["拒絕的權利。", "您可以不同意，但這樣將無法送出留言。姓名與電子郵件可以不填（不填則無法回覆）。"],
      l1: ["回覆。", "只有留下電子郵件的留言，營運者才會以郵件直接回覆。本站由個人營運，可能需要幾天時間。"],
      l2: ["不提供投資諮詢。", "不回答有關匯率、利率走勢或買賣時機的個人諮詢。"],
      l3: ["限制。", "每分鐘1則、每小時3則、每天5則。標題最多80字，內容最多3,000字。不能傳送推廣內容。"],
      foot1: "向「匯率查詢」與「利率監測」營運者傳送諮詢與建議的頁面。",
      foot1v2: "向「匯率查詢」「利率監測」與「社群」營運者傳送諮詢與建議的頁面。",
      foot2: "送出留言後，為防範垃圾訊息，連線IP與瀏覽器資訊將保存90天 ·",
      policy: "隱私權政策（韓文）",
      eKind: "請選擇留言類型。", eTitle: "請填寫標題。", eBody: "請再多寫一些內容。",
      eAgree: "須同意個人資料的蒐集與使用才能送出。", send: "送出", sending: "傳送中…",
      eServer: "發生問題，請稍後再試。", eNet: "傳送失敗。請檢查網路連線後重試。",
      receipt: "受理編號 ", replyYes: "我們會回覆到您填寫的電子郵件。",
      replyNo: "您沒有留下電子郵件，因此無法回覆，但營運者會閱讀您的留言。"
    }
  };
  var root = document.documentElement, L = root.lang, T = D[L];
  window.CT = function (k) { return T && T[k] != null ? T[k] : KO[k]; };
  if (T) {
    var sep = L === "en" ? " " : "";
    var each = function (sel, fn) { [].forEach.call(document.querySelectorAll(sel), fn); };
    each("[data-i18n]", function (e) {
      var v = T[e.getAttribute("data-i18n")];
      if (v == null) return;
      if (typeof v === "string") { e.textContent = v; return; }
      e.textContent = "";
      var b = document.createElement("b"); b.textContent = v[0];
      e.appendChild(b); e.appendChild(document.createTextNode(sep + v[1]));
    });
    each("[data-i18n-ph]", function (e) { var v = T[e.getAttribute("data-i18n-ph")]; if (v) e.setAttribute("placeholder", v); });
    each("[data-i18n-aria]", function (e) { var v = T[e.getAttribute("data-i18n-aria")]; if (v) e.setAttribute("aria-label", v); });
    [["sb-fx", "sbFx"], ["sb-rates", "sbRates"], ["sb-com", "sbCom"], ["sb-ask", "sbAsk"]].forEach(function (p) {   // 사이트 바(ver2 빌드가 커뮤니티 칸을 끼워 넣어 id 로 찾는다)
      var e = document.getElementById(p[0]); if (e) e.textContent = T[p[1]];
    });
    document.title = T.title;
  }
  root.classList.remove("i18n");
})();
