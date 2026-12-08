// 봇(자동 접속) 판정 — 금리 모니터(rate-monitor/worker/src/admin.js 의 isBot)와 똑같은 규칙을 복사해 둔 것.
// 두 사이트 방문 수를 같은 기준으로 세려는 것이므로, 금리 모니터 규칙을 바꾸면 여기도 같이 바꾼다.
// 1) UA 에 봇·스캐너 이름 2) 위장된 UA 3) 데이터센터·클라우드 회선(AWS, Google Cloud 등)에서 온 접속.
const BOT_UA = /bot|crawl|spider|slurp|preview|scrap|facebookexternalhit|embedly|discord|slack|telegram|whatsapp|headless|curl|wget|python|go-http|java\/|okhttp|axios|node-fetch|monitor|uptime|measurement|checker|discovery|enricher|research|scanner|httpx|zgrab|masscan|nmap|nuclei/i;
const FAKE_UA = /^Mozilla\/5\.0 \([^)]*\) Chrome\/[\d.]+$/; // AppleWebKit 없이 Chrome 만 붙인 위장 UA
const DATACENTER = /amazon|google|microsoft|azure|ovh|hetzner|digitalocean|scaleway|linode|akamai|vultr|choopa|oracle|alibaba|tencent|huawei cloud|contabo|leaseweb|m247|driftnet|techoff|virtualine|egihosting|interserver|datacamp|cdn77|hostinger|ionos|netcup|colocrossing|psychz|quadranet|tc datacenter|techties|code200|cloudflare|fastly|wgix|ipxo|aeza|stark industries|zenlayer|gcore|g-core|constant company|data ?center|hosting|server|vps|cloud|naukowa|badawczy|research|^us isp$|feo prest|ipv netblock/i;

// Chrome 은 4주마다 새 버전(131 = 2024-11-12)이고 휴대폰·PC 모두 자동 업데이트된다. 지금 버전보다 24개(약 2년) 넘게 뒤처진 Chrome 을
// 내세우면 UA 를 고정해 둔 수집기로 본다(2026-12-08: 'Android 10; K … Chrome/131' 고정 UA 가 한 달 넘게 9일마다 금리 화면을 열고 감).
// 삼성 인터넷은 Chromium 을 늦게 따라가므로 뺀다.
function staleChrome(ua) {
  const m = /Chrome\/(\d+)\./.exec(ua);
  if (!m || /SamsungBrowser/i.test(ua)) return false;
  const now = Math.floor((Date.now() - Date.UTC(2024, 10, 12)) / (28 * 86400e3)) + 131;
  return +m[1] < now - 24;
}

export function isBot(ua, org) {
  if (!ua || BOT_UA.test(ua) || FAKE_UA.test(ua)) return true;
  if (/\(compatible;/i.test(ua) && !/MSIE|Trident/.test(ua)) return true; // "(compatible; 무슨봇/1.0; +주소)" 형식
  if (staleChrome(ua)) return true;
  return !!org && DATACENTER.test(org);
}
