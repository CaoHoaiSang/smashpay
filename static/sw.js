/* SmashPay service worker (Đợt 4.8): makes the site installable, nothing more.
 *
 * It stores NOTHING: no page, no API answer, no amount, no "đã trả" state. Every request
 * goes to the network as before, so money is always fresh. The only extra is a short
 * offline page when a page cannot load at all (no network at the court).
 */
const OFFLINE_HTML = `<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" /><title>SmashPay · mất mạng</title>
<style>body{font-family:system-ui,sans-serif;background:#ecfdf5;color:#065f46;display:flex;min-height:100vh;
align-items:center;justify-content:center;margin:0;text-align:center;padding:24px}
.box{background:#fff;border-radius:20px;padding:28px 22px;box-shadow:0 10px 30px rgba(5,150,105,.15);max-width:340px}
button{margin-top:14px;border:0;border-radius:12px;background:#059669;color:#fff;font-weight:700;padding:12px 20px;font-size:16px}</style>
</head><body><div class="box"><h2>Mất kết nối mạng 📶</h2>
<p>SmashPay cần mạng để lấy số tiền mới nhất của nhóm. Bật lại Wi-Fi hoặc 4G rồi thử lại nhé.</p>
<button onclick="location.reload()">Thử lại</button></div></body></html>`;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (event) => {
  const req = event.request;
  // Only page loads get the offline fallback; API calls, images and scripts are left to the
  // browser exactly as without a service worker.
  if (req.mode !== "navigate") return;
  event.respondWith(
    fetch(req).catch(
      () => new Response(OFFLINE_HTML, { status: 503, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } })
    )
  );
});
