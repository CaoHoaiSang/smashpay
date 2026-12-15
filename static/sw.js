/* SmashPay service worker (Đợt 4.8): makes the site installable, and (Đợt 8.5) shows the
 * pushes a phone asked for in the app: "Đến lượt bạn" and (15/12/2026) "Kho cầu sắp hết".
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

// Đợt 8.5 Web Push: the server sends {title, body, tag, url, actions?}; nothing is stored here.
// `actions` = up to 2 buttons [{action, title, url}] (Android / desktop show them; iPhone
// shows none, there a tap opens `url`).
self.addEventListener("push", (event) => {
  let msg = {};
  try {
    msg = event.data ? event.data.json() : {};
  } catch (_) {
    msg = { body: event.data ? event.data.text() : "" };
  }
  const title = msg.title || "SmashPay";
  const buttons = (Array.isArray(msg.actions) ? msg.actions : []).filter((a) => a && a.action && a.title).slice(0, 2);
  const links = {};
  buttons.forEach((a) => {
    if (a.url) links[a.action] = a.url;
  });
  event.waitUntil(
    self.registration.showNotification(title, {
      body: msg.body || "",
      tag: msg.tag || "smashpay",
      renotify: true,
      icon: "/static/icon-192.png",
      badge: "/static/icon-192.png",
      vibrate: [120, 60, 120],
      actions: buttons.map((a) => ({ action: String(a.action), title: String(a.title) })),
      data: { url: msg.url || "/", links },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const data = event.notification.data || {};
  // A button of the notification (event.action) has its own page; a tap on the body opens `url`.
  const path = (event.action && data.links && data.links[event.action]) || data.url || "/";
  const url = new URL(path, self.location.origin).href;
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
      const open = list.find((c) => c.url.startsWith(self.location.origin));
      if (open) {
        open.navigate(url).catch(() => {});
        return open.focus();
      }
      return self.clients.openWindow(url);
    })
  );
});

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
