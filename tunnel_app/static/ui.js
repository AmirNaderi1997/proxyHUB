"use strict";
const $ = (s) => document.querySelector(s),
  all = (s) => [...document.querySelectorAll(s)],
  roles = ["iran", "foreign"];
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const paths = {
  plus: "M12 5v14M5 12h14",
  history: "M3 11a9 9 0 1 1 2.4 7M3 4v7h6M12 7v5l3 2",
  exit: "M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h5M9 12h12m-5-5 5 5-5 5",
  globe:
    "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3c-5 5-5 13 0 18 5-5 5-13 0-18",
  server:
    "M5 3h14q2 0 2 2v3q0 2-2 2H5q-2 0-2-2V5q0-2 2-2ZM5 14h14q2 0 2 2v3q0 2-2 2H5q-2 0-2-2v-3q0-2 2-2ZM7 6.5h2M7 17.5h2",
  key: "M21 8a5 5 0 1 1-10 0 5 5 0 1 1 10 0Zm-9 4-9 9M6 18l2 2m1-5 2 2",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
  eye: "M2 12Q12 -3 22 12 12 27 2 12ZM15 12a3 3 0 1 0-6 0 3 3 0 1 0 6 0",
  hidden: "M3 3l18 18M9 5q7-2 13 7l-3 4M5 8l-3 4q6 9 14 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  chevron: "M6 9l6 6 6-6",
  check: "M5 12l5 5L20 6",
  close: "M6 6l12 12M6 18 18 6",
  upload: "M4 15v5h16v-5M12 16V4M7 9l5-5 5 5",
  download: "M4 15v5h16v-5M12 3v12M7 10l5 5 5-5",
  help: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9a3 3 0 1 1 4 2.8q-1 .4-1 1.7M12 17v.1",
  shield: "M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 12l3 3 5-6",
  copy: "M9 9h12v12H9zM15 5V3H3v12h2",
  filter: "M3 8h4m4 0h10M3 16h10m4 0h4M7 6h4v4H7zm6 8h4v4h-4z",
  route:
    "M8 6a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Zm8 12a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0ZM8 6h9a3 3 0 0 1 0 6H7a3 3 0 0 0 0 6h9",
  qr: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14v3h3v4m4-7v2m0 4v1m-7 0v-.5",
  link: "M8 12h8M9 6H7a6 6 0 0 0 0 12h2M15 6h2a6 6 0 0 1 0 12h-2",
  file: "M6 3h8l5 5v13H6zM14 3v6h5M10 13h5m-5 4h4",
  music:
    "M9 18V6l11-3v12M9 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0M20 15a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
};
const icon = (n) =>
  `<svg class="icon ico-${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[n]}"/></svg>`;
let lang =
  localStorage.getItem("relaydesk.language") ||
  (navigator.language.startsWith("fa") ? "fa" : "en");
const t = (en, fa) => (lang === "fa" ? fa : en);
const tr = (en, fa) =>
  `<span data-en="${esc(en)}" data-fa="${esc(fa)}">${esc(t(en, fa))}</span>`;
const label = (en, fa) =>
  `data-enlabel="${esc(en)}" data-falabel="${esc(fa)}" aria-label="${esc(t(en, fa))}"`;
const ph = (en, fa) =>
  `data-enph="${esc(en)}" data-faph="${esc(fa)}" placeholder="${esc(t(en, fa))}"`;
const number = (n) => Number(n).toLocaleString(t("en-US", "fa-IR"));
function localize() {
  document.documentElement.lang = lang;
  document.documentElement.dir = t("ltr", "rtl");
  document.title = t("Relaydesk · Tunnel hub", "رله‌دسک · مدیریت تونل‌ها");
  all("[data-en]").forEach((x) => (x.textContent = x.dataset[lang]));
  all("[data-enlabel]").forEach((x) =>
    x.setAttribute("aria-label", x.dataset[lang + "label"]),
  );
  all("[data-enph]").forEach((x) => (x.placeholder = x.dataset[lang + "ph"]));
  all("[data-lang]").forEach((x) =>
    x.setAttribute("aria-pressed", String(x.dataset.lang === lang)),
  );
  all("time[datetime]").forEach(
    (x) =>
      (x.textContent = new Date(x.dateTime).toLocaleString(
        t("en-US", "fa-IR"),
        {
          dateStyle: x.classList.contains("date") ? "medium" : undefined,
          timeStyle: "short",
        },
      )),
  );
  window.webkit?.messageHandlers?.locale?.postMessage(lang);
}
const methods = {
  native: [
    "Native reverse",
    "معکوس بومی",
    "Xray reverse over TLS with a dokodemo-door entry.",
    "اتصال معکوس Xray با رمزنگاری TLS و ورودی dokodemo-door.",
    "route",
  ],
  backpack: [
    "BackPack",
    "بک‌پک",
    "Multiple streams share one encrypted WebSocket connection.",
    "چند جریان داده روی یک اتصال رمزگذاری‌شدهٔ وب‌سوکت.",
    "link",
  ],
  both: [
    "Native + BackPack",
    "بومی و بک‌پک",
    "Two separate routes with five profiles each.",
    "دو مسیر مستقل، هر کدام با پنج پروفایل.",
    "server",
  ],
  rakhsh: [
    "Rakhsh + Shabdiz",
    "رخش و شبدیز",
    "Four QUIC lanes with WebSocket fallback and stream recovery.",
    "چهار مسیر QUIC با وب‌سوکت پشتیبان و بازیابی جریان داده.",
    "route",
  ],
  ctunnel: [
    "C-Tunnel",
    "سی‌تونل",
    "Reverse DTLS with a dedicated network interface.",
    "اتصال معکوس DTLS با رابط شبکهٔ اختصاصی.",
    "link",
  ],
  music: [
    "Music",
    "موسیقی",
    "Filters known ad domains. In-stream ads may still play.",
    "دامنه‌های تبلیغاتی شناخته‌شده را فیلتر می‌کند. ممکن است تبلیغات داخل ویدیو پخش شوند.",
    "music",
  ],
  warp: [
    "WARP exit",
    "خروجی وارپ",
    "Requires WARP SOCKS on port 40000 of the foreign server.",
    "به پروکسی WARP SOCKS روی پورت ۴۰۰۰۰ سرور خارج نیاز دارد.",
    "globe",
  ],
  "openvpn-tcp": [
    "OpenVPN · TCP",
    "OpenVPN · TCP",
    "TCP client with a reverse WireGuard link between servers.",
    "کلاینت TCP با اتصال معکوس وایرگارد بین دو سرور.",
    "lock",
  ],
  "openvpn-udp": [
    "OpenVPN · UDP",
    "OpenVPN · UDP",
    "UDP client with a reverse WireGuard link between servers.",
    "کلاینت UDP با اتصال معکوس وایرگارد بین دو سرور.",
    "lock",
  ],
  wireguard: [
    "WireGuard",
    "وایرگارد",
    "A private UDP connection for one device with a foreign IPv4 exit.",
    "اتصال اختصاصی UDP برای یک دستگاه با خروجی IPv4 سرور خارج.",
    "shield",
  ],
};
const nameOf = (m) => tr(...methods[m || "both"]);
const description = (m) => tr(...methods[m].slice(2));
const vpn = (m) => m.startsWith("openvpn") || m === "wireguard";
const output = (m) =>
  vpn(m)
    ? m === "wireguard"
      ? "WireGuard · .conf"
      : "OpenVPN · .ovpn"
    : m === "both"
      ? tr("2 subscriptions · 10 profiles", "۲ اشتراک · ۱۰ پروفایل")
      : tr("5 VLESS profiles + QR", "۵ پروفایل VLESS و کد QR");
const serverLabel = (r) =>
  r === "iran" ? tr("Iran VPS", "سرور ایران") : tr("Foreign VPS", "سرور خارج");
const statuses = {
  queued: ["Queued", "در صف"],
  running: ["Deploying", "در حال راه‌اندازی"],
  complete: ["Ready", "آماده"],
  failed: ["Failed", "ناموفق"],
  cancelled: ["Cancelled", "لغو شده"],
  interrupted: ["Interrupted", "متوقف شده"],
};
const badge = (s) =>
  `<span class="badge ${esc(s)}">${tr(...(statuses[s] || [s, s]))}</span>`;
const errors = {
  "Incorrect username or password.": "نام کاربری یا رمز عبور درست نیست.",
  "Check your username and password length.": "نام کاربری و طول رمز عبور را بررسی کنید.",
  "Check the invitation or choose another username.": "کد دعوت را بررسی کنید یا نام کاربری دیگری انتخاب کنید.",
  "This transport is unavailable. Ask the operator to install its binary.": "این روش در این نسخه موجود نیست. از مدیر بخواهید فایل اجرایی آن را نصب کند.",
  "The operator password is incorrect.": "رمز عبور مدیر درست نیست.",
  "Enter the operator password.": "رمز عبور مدیر را وارد کنید.",
  "Sign in to continue.": "برای ادامه وارد شوید.",
  "Your session changed. Refresh the page and try again.":
    "نشست شما تغییر کرده است. صفحه را تازه کنید.",
  "Too many sign-in attempts. Try again in five minutes.":
    "تعداد تلاش‌ها زیاد است. پنج دقیقه دیگر دوباره امتحان کنید.",
  "Check the VPS addresses, domains, SSH ports, and selected credentials.":
    "آدرس سرورها، دامنه‌ها، پورت‌ها و اطلاعات ورود SSH را بررسی کنید.",
  "Iran and foreign VPSs must be different servers.":
    "سرور ایران و سرور خارج باید متفاوت باشند.",
  "The connection review expired. Enter the credentials again.":
    "زمان بررسی تمام شد. اطلاعات ورود را دوباره وارد کنید.",
  "DNS lookup failed. Check both VPS addresses and domains.":
    "آدرس سرورها و دامنه‌ها را بررسی کنید. استعلام DNS ناموفق بود.",
  "Only public VPS destinations are allowed. Private and local networks are blocked.":
    "فقط آدرس عمومی سرور مجاز است.",
  "The VPS address must resolve to one public IPv4 address.":
    "آدرس هر سرور باید به یک IPv4 عمومی اشاره کند.",
  "SSH handshake failed. Check the address, SSH port, and network firewall.":
    "ارتباط SSH برقرار نشد. آدرس، پورت و فایروال را بررسی کنید.",
  "SSH authentication failed. Check root access, the credential, and its passphrase.":
    "ورود با SSH ناموفق بود. دسترسی روت، رمز و کلید را بررسی کنید.",
  "The SSH host key changed. Stop and verify it with your VPS provider.":
    "کلید میزبان تغییر کرده است. قبل از ادامه با ارائه‌دهندهٔ سرور تماس بگیرید.",
  "The SSH key could not be opened. Use an OpenSSH or PEM key and its correct passphrase.":
    "کلید باز نشد. کلید OpenSSH یا PEM و عبارت عبور آن را بررسی کنید.",
  "A deployment or connection review is already active. Finish or discard it first.":
    "ابتدا بررسی یا راه‌اندازی قبلی را تمام یا لغو کنید.",
  "Wait for the current deployment to finish.":
    "منتظر بمانید تا راه‌اندازی فعلی تمام شود.",
  "Failed to fetch": "ارتباط با رله‌دسک برقرار نشد. دوباره تلاش کنید.",
  "Load failed": "ارتباط با رله‌دسک برقرار نشد. دوباره تلاش کنید.",
  "Choose one key source per server.":
    "برای هر سرور فقط یکی از دو روش بارگذاری یا جای‌گذاری کلید را انتخاب کنید.",
  "Choose or paste the Iran SSH private key.":
    "کلید خصوصی سرور ایران را بارگذاری یا جای‌گذاری کنید.",
  "Choose or paste the foreign SSH private key.":
    "کلید خصوصی سرور خارج را بارگذاری یا جای‌گذاری کنید.",
  "Use an SSH key smaller than 32 KiB.":
    "حجم کلید باید کمتر از ۳۲ کیلوبایت باشد.",
  "DNS changed. Review the connection again.":
    "اطلاعات DNS تغییر کرده است. اتصال را دوباره بررسی کنید.",
};
function message(s, log = false) {
  const a = [
    [/^Checking both/, "بررسی سرورها و پورت‌های آزاد"],
    [/^Preparing missing/, "آماده‌سازی بسته‌های مورد نیاز"],
    [/^Starting the isolated/, "راه‌اندازی ورودی و خروجی مستقل"],
    [/^Checking the new/, "بررسی سرویس‌ها، پورت‌ها و تنظیمات قبلی"],
    [/^Preparing cert/, "آماده‌سازی گواهی‌های TLS"],
    [/^Installing separate/, "نصب پنل‌های مستقل سنایی"],
    [/^Configuring the private/, "تنظیم مسیر و اتصال VLESS"],
    [/^Building independent/, "ایجاد سرویس‌های مستقل بک‌پک"],
    [/^Installing the selected/, "نصب روش انتقال انتخاب‌شده"],
    [/^Adding firewall/, "افزودن قوانین فایروال فقط برای پورت‌های جدید"],
    [/^Publishing/, "انتشار پنج پروفایل برای هر اشتراک"],
    [/^Testing every/, "آزمایش مسیرها و تنظیم نوسازی خودکار پروفایل‌ها"],
    [
      /^DNS check/,
      "دامنه باید فقط به IPv4 همین سرور اشاره کند. رکوردهای A و AAAA را بررسی کنید.",
    ],
    [/^Iran unused ports/, "پورت‌های آزاد سرور ایران"],
    [/^Foreign unused ports/, "پورت‌های آزاد سرور خارج"],
    [
      /isolated .* failed/,
      "راه‌اندازی این سرویس ناموفق بود. گزارش فنی را بررسی کنید.",
    ],
    [/WARP requires/, "پروکسی وارپ را روی پورت ۴۰۰۰۰ سرور خارج فعال کنید."],
  ];
  if (errors[s]) return tr(s, errors[s]);
  const fa = a.find(([r]) => r.test(s))?.[1];
  if (log && fa && !s.includes("ports:")) return tr(s, fa);
  return (
    tr(s, fa || "عملیات انجام نشد. جزئیات فنی را بررسی کنید.") +
    `<bdi class="tech" dir="ltr">${esc(s)}</bdi>`
  );
}
