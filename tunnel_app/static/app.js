"use strict";
const operatorPage = location.pathname === "/operator/login";
let csrf = "",
  review = "",
  poll,
  epoch = 0,
  method = "native",
  remember = {};
const view = $("#view");
function clearError() {
  $("#error").hidden = true;
}
function error(e) {
  const box = $("#error");
  box.innerHTML =
    "<div>" +
    message(e.message) +
    "</div><button>" +
    icon("close") +
    "</button>";
  box.hidden = false;
  box.querySelector("button").onclick = clearError;
}
async function api(url, body, verb) {
  const r = await fetch("/api/" + url, {
    method: verb || (body ? "POST" : "GET"),
    headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
    body: body ? JSON.stringify(body) : undefined,
  });
  const j = await r.json();
  if (!r.ok) {
    if (r.status === 401 && csrf) login();
    throw Error(j.detail || "Request failed. Please retry.");
  }
  return j;
}
function action(el, fn, event = "click") {
  el["on" + event] = async (e) => {
    e.preventDefault();
    clearError();
    const b = e.submitter || el;
    if (b.disabled) return;
    b.disabled = true;
    try {
      await fn(e);
    } catch (err) {
      error(err);
    } finally {
      b.disabled = false;
    }
  };
}
function render(html, active = "new") {
  clearTimeout(poll);
  epoch++;
  clearError();
  document.body.classList.toggle("guest", !csrf);
  $("header").innerHTML =
    `<nav><div class="brand" dir="ltr"><img width="37" src="/static/mark.svg" alt="">Relaydesk</div>
 ${csrf ? `<div id="nav"><button id="new">${icon("plus")}${tr("New tunnel", "تونل جدید")}</button><button id="history">${icon("history")}${tr("Deployments", "سوابق نصب")}</button></div>` : ""}
 ${csrf ? "" : `<a class="nav-install" href="#packages">${tr("Downloads","دانلود اپ")}</a><a class="nav-code" href="https://github.com/AmirNaderi1997/proxyHUB">GitHub ↗</a>`}
 <div class="langs" dir="ltr"><button data-lang="en">EN</button><button data-lang="fa">فارسی</button></div>
 <button id="help" ${label("Guide", "راهنما")}>${icon("help")}${tr("Guide","راهنما")}</button>
 ${csrf ? `<button id="logout" ${label("Sign out", "خروج")}>${icon("exit")}</button>` : operatorPage ? "" : `<button id="sign-in">${tr("Sign in","ورود")}${icon("arrow")}</button>`}</nav>`;
  $("#get-app").hidden = !!csrf;
  view.innerHTML = html;
  localize();
  if (csrf) {
    $("#" + active).classList.add("active");
    action($("#new"), async () => {
      await discard();
      setup();
    });
    action($("#history"), historyView);
    action($("#logout"), async () => {
      await api("logout", {});
      login();
    });
  }
  all("[data-lang]").forEach(
    (b) =>
      (b.onclick = () => {
        lang = b.dataset.lang;
        localStorage.setItem("relaydesk.language", lang);
        localize();
        localizeTour();
      }),
  );
  if ($("#sign-in")) $("#sign-in").onclick = () => login(false, true);
  $("#help").onclick = () => openGuide();
  all("[data-desktop]").forEach(b => b.onclick = () => openGuide(Number(b.dataset.desktop)));
  all(".reveal").forEach(
    (b) =>
      (b.onclick = () => {
        const f = b.previousElementSibling;
        f.type = f.type === "password" ? "text" : "password";
        b.innerHTML = icon(f.type === "password" ? "eye" : "hidden");
        b.setAttribute("aria-pressed", String(f.type === "text"));
      }),
  );
  window.scrollTo(0, 0);
}
function modal(title, body) {
  const m = $("#modal");
  m.innerHTML = `<div class="row"><h2 id="modal-title">${title}</h2><button ${label("Close", "بستن")}>${icon("close")}</button></div>${body}`;
  m.querySelector("button").onclick = () => m.close();
  m.showModal();
}
const secret = (n, title) =>
  `<label class="secret">${title}<span><input type="password" id="${n}" name="${n.split("-").pop()}" required autocomplete="${csrf ? "off" : "current-password"}" dir="ltr" placeholder="••••••••"><button class="reveal" type="button" ${label("Show or hide password", "نمایش یا مخفی کردن رمز")}>${icon("eye")}</button></span></label>`;
function enter(s) {
  csrf = s.csrf || "";
  if (operatorPage && csrf && s.username !== "operator") {
    login();
    return;
  }
  csrf ? setup() : login();
}
function localizeTour() {
  const film = $(".art video");
  if (!film || !$("#cinema").open) return;
  const root = "/static/" + t("tour", "tour-fa");
  if (film.getAttribute("poster") === root + ".webp") return;
  const playing = !film.paused;
  const time = film.currentTime;
  film.poster = root + ".webp";
  $(".tour-gif").href = root + ".gif";
  film.src = root + ".mp4";
  if (time) film.currentTime = time;
  if (playing) film.play().catch(() => {});
}
function initTour() {
  const film = $(".art video");
  const control = $(".tour-control");
  function sync() {
    control.innerHTML = film.paused
      ? tr("▶ Play tour", "▶ پخش فیلم")
      : tr("Ⅱ Pause", "Ⅱ مکث");
  }
  film.onpause = film.onplay = sync;
  film.onerror = () => {
    control.hidden = true;
    $(".tour-gif").removeAttribute("download");
  };
  control.onclick = () => {
    if (film.paused) film.play().catch(sync);
    else film.pause();
  };
  film.muted = true;
  localizeTour();
  sync();

}
function routePreview() {
  const steps = [
    ["server", "Add both servers and their domains", "دو سرور و دامنه‌هایشان را وارد کنید"],
    ["shield", "Verify both SSH fingerprints", "اثر انگشت SSH هر دو سرور را بررسی کنید"],
    ["route", "Deploy Native or BackPack on free ports", "تونل Native یا BackPack را روی پورت آزاد بسازید"],
    ["qr", "Get five VLESS profiles or a VPN file", "پنج پروفایل VLESS یا فایل VPN بگیرید"],
  ];
  return `<div class="route-preview" role="group" ${label("How Relaydesk works","رله‌دسک چگونه کار می‌کند")}>
    <button class="motion-toggle" type="button"></button>
    <div class="route-steps">${steps.map(([symbol,en,fa],i) =>
      `<div class="route-caption" ${i ? "hidden" : ""}>${icon(symbol)}${tr(en,fa)}</div>`).join("")}
    <div class="route-track">${steps.map(([,en,fa],i) =>
      `<button type="button" ${label(en,fa)} aria-pressed="${!i}"></button>`).join("")}</div></div>
  </div>`;
}
function animateRoute() {
  const section = $(".flight");
  const toggle = $(".motion-toggle");
  const steps = all(".route-track button");
  const captions = all(".route-caption");
  let current = 0;
  function show(index) {
    current = index;
    section.dataset.step = index;
    steps.forEach((button,i) => {
      button.setAttribute("aria-pressed", String(i === index));
      captions[i].hidden = i !== index;
    });
  }
  function play(active) {
    section.classList.toggle("running",active);
    toggle.innerHTML = active ? "Ⅱ" : "▶";
    toggle.setAttribute("data-enlabel",active ? "Pause animation" : "Play animation");
    toggle.setAttribute("data-falabel",active ? "توقف پویانمایی" : "پخش پویانمایی");
    toggle.setAttribute("aria-label",toggle.dataset[lang + "label"]);
  }
  toggle.onclick = () => play(!section.classList.contains("running"));
  steps.forEach((button,i) => button.onclick = () => { play(false); show(i); });
  $(".signal-clock").onanimationiteration = () => show((current+1)%steps.length);
  show(0);
  play(!matchMedia("(prefers-reduced-motion: reduce)").matches);
}
function login(signup = false, auth = operatorPage) {
  csrf = review = "";
  remember = {};
  const title = signup ? tr("Create account", "ساخت حساب") : tr("Sign in", "ورود");
  render(`<section class="flight">
  ${auth ? "" : `<svg class="flight-motion" aria-hidden="true" viewBox="0 0 1774 887" preserveAspectRatio="none">
    <g fill="none" stroke="#81fff1">
      <circle class="beacon" cx="1001" cy="450" r="13"/>
      <circle class="beacon echo" cx="1583" cy="386" r="13"/>
      <path class="packet signal-clock" pathLength="1000" d="M1001 450 Q1280 665 1583 386"/>
      <path class="packet return" pathLength="1000" d="M1583 386 Q1615 532 1001 450"/>
    </g>
  </svg>`}
  <div class="flight-copy" ${auth ? "hidden" : ""}>
  <h1>${tr("Two servers.", "دو سرور،")}<br>${tr("One private route.", "یک مسیر خصوصی")}</h1>
  <p>${tr("Connect your servers and create VLESS subscriptions, WireGuard profiles or OpenVPN files in one place.", "سرورهایتان را به هم وصل کنید و در یک‌جا اشتراک VLESS یا فایل اتصال WireGuard و OpenVPN بسازید.")}</p>
  <div class="flight-actions"><button class="begin">${tr("Create account","ساخت حساب")}${icon("arrow")}</button>
  <button class="watch"><svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true"><path fill="currentColor" d="M5 3L17 10 5 17Z"/></svg>${tr("Full tour","نمایش بزرگ")}<small dir="ltr">1:00</small></button></div>
  ${auth ? "" : routePreview()}
  </div>
  <dialog id="cinema" ${label("Pip’s first delivery","اولین مأموریت پیپ")}><div class="art">
  <video width="600" height="744" muted loop playsinline preload="none" ${label("Pip connects two servers and delivers VLESS or VPN profiles", "پیپ دو سرور را به هم وصل می‌کند و پروفایل‌ها را تحویل می‌دهد")}></video>
  <a class="tour-gif" dir="ltr" download ${label("Download the 60-second GIF", "دانلود گیف ۶۰ ثانیه‌ای")}>GIF ↓</a>
  <button type="button" class="tour-control"></button>
  </div><button class="end-film" ${label("Close","بستن")}>${icon("close")}</button></dialog>
  <div class="access-box" ${auth ? "" : "hidden"}>
  ${operatorPage ? "" : `<button class="back-home" ${label("Back to homepage","بازگشت به خانه")}>${icon("close")}</button>`}
  <form><h2>${operatorPage ? tr("Operator sign-in","ورود مدیر") : signup ? title : tr("Welcome back", "خوش آمدید")}</h2>
  <p>${signup ? tr("Use 3–32 English letters, numbers, underscores or hyphens.", "برای نام کاربری از ۳ تا ۳۲ حرف انگلیسی، عدد، زیرخط یا خط تیره استفاده کنید.") : tr("Sign in to your Relaydesk workspace.", "وارد فضای کاری رله‌دسک شوید.")}</p>
  <label>${tr("Username","نام کاربری")}<input dir="ltr" id="username" name="username" required pattern="[A-Za-z0-9_\\-]{3,32}" maxlength="32" autocomplete="username" autocapitalize="off" spellcheck="false" ${operatorPage ? 'value="operator" readonly' : ""}></label>
  ${secret("password",signup ? tr("Password · 16 characters minimum","رمز عبور · دست‌کم ۱۶ نویسه") : tr("Password", "رمز عبور"))}
  <button class="primary">${title}${icon("arrow")}</button>
  ${operatorPage ? "" : `<button type="button" class="auth-switch">${signup ? tr("Already registered? Sign in","حساب دارید؟ وارد شوید") : tr("Create account","ساخت حساب")}</button>`}
  <a class="account-route" href="${operatorPage ? "/" : "/operator/login"}">${operatorPage ? tr("Back to user sign-in","بازگشت به ورود کاربران") : tr("Operator sign-in","ورود مدیر")}</a>
  </form></div></section>`);
  const cinema = $("#cinema");
  const video = cinema.querySelector("video");
  if (!auth) animateRoute();
  $(".watch").onclick = () => {
    cinema.showModal();
    initTour();
    video.currentTime = 0;
    video.play().catch(() => {});
  };
  $(".end-film").onclick = () => cinema.close();
  cinema.onclose = () => video.pause();
  $(".begin").onclick = () => login(true, true);
  if ($(".back-home")) $(".back-home").onclick = () => login();
  if (auth) (operatorPage ? $("#password") : $("#username")).focus({preventScroll:true});
  const password = $("#password");
  password.maxLength = 256;
  if (signup) {
    password.minLength = 16;
    password.autocomplete = "new-password";
  }
  if (!operatorPage) $(".auth-switch").onclick = () => login(!signup,true);
  action($("form"), async () => {
    const body = { username: $("#username").value.trim(), password: password.value };
    enter(await api(operatorPage ? "operator/login" : signup ? "signup" : "login", body));
  }, "submit");
}
function banner(title, info, n = 0) {
  return (
    `<div class="banner"><h1>${title}</h1><p>${info}</p></div>` +
    (n
      ? `<div class="steps">${[
          ["Servers", "سرورها"],
          ["Review", "بررسی"],
          ["Deploy", "نصب"],
          ["Access", "دسترسی"],
        ]
          .map(
            ([en, fa], i) =>
              `<div class="${i < n ? "on" : ""}" ${i + 1 === n ? 'aria-current="step"' : ""}><i>${i + 1 < n ? icon("check") : tr(i + 1, "۱۲۳۴"[i])}</i>${tr(en, fa)}</div>`,
          )
          .join("<hr>")}</div>`
      : "")
  );
}
function server(r) {
  const a = remember[r] || {},
    ir = r === "iran";
  return `<fieldset class="card" id="${r}" aria-labelledby="${r}-name">
 <div class="row"><div class="symbol">${icon(ir ? "server" : "globe")}</div><h2 id="${r}-name">${serverLabel(r)}</h2><small>${ir ? tr("Entry", "ورودی") : tr("Exit", "خروجی")}</small></div>
 <div class="details"><label>${tr("Server address", "آدرس سرور")}<input name="address" dir="ltr" placeholder="root@host" value="${esc(a.address)}" required autocapitalize="off" spellcheck="false"></label><label>${tr("SSH port", "پورت SSH")}<input dir="ltr" type="number" min="1" max="65535" name="port" required value="${a.port || 22}"></label></div>
 <label>${tr("Connected domain", "دامنهٔ متصل")}<input name="domain" dir="ltr" required autocapitalize="off" spellcheck="false" placeholder="${ir ? "ir" : "exit"}.example.com" value="${esc(a.domain)}"></label>
 <div class="switch">${["key", "password"].map((k) => `<label><input type="radio" name="${r}Auth" value="${k}" ${k === (a.auth || "key") ? "checked" : ""}>${icon(k === "key" ? "key" : "lock")}${k === "key" ? tr("SSH key", "کلید SSH") : tr("Password", "رمز عبور")}</label>`).join("")}</div>
 <div class="key"><label class="filebox">${icon("upload")}<b>${tr("Choose a private key", "انتخاب کلید خصوصی")}</b><input type="file" name="file"></label><button type="button" class="reset" hidden>${tr("Remove file", "حذف فایل")}</button>
 <details><summary>${tr("Paste key or add passphrase", "جای‌گذاری کلید یا افزودن عبارت عبور")}</summary>
 <label>${tr("Private key", "کلید خصوصی")}<textarea dir="ltr" name="key" rows="3" spellcheck="false" autocomplete="off"></textarea></label>
 <label>${tr("Passphrase (optional)", "عبارت عبور (اختیاری)")}<input type="password" name="passphrase" dir="ltr" autocomplete="off"></label></details></div>
 <div class="pass">${secret(r + "-password", tr("Root password", "رمز عبور روت"))}</div></fieldset>`;
}
function setup() {
  render(
    banner(
      tr("Create a tunnel", "ساخت تونل"),
      tr(
        "Choose a method and connect your servers.",
        "روش اتصال را انتخاب و سرورها را به هم وصل کنید.",
      ),
      1,
    ) +
      `<form autocomplete="off"><button type="button" class="choice card" id="method" aria-haspopup="dialog"></button>
 <div class="two">${roles.map(server).join("")}</div><div class="foot"><p>${icon("shield")}${tr("SSH credentials stay in memory only.", "اطلاعات ورود SSH فقط در حافظه نگهداری می‌شود.")}</p><button class="primary" id="review"></button></div></form>`,
  );
  const select = $("#method");
  function update() {
    select.innerHTML = `<div class="symbol">${icon(methods[method][4])}</div><div><small>${tr("Tunnel method", "روش اتصال")}</small><h3>${nameOf(method)} ${icon("chevron")}</h3></div><p>${description(method)}</p><b>${icon(vpn(method) ? "file" : "qr")}${output(method)}</b>`;
  }
  update();
  select.onclick = () => {
    modal(
      tr("Choose a tunnel method", "انتخاب روش اتصال"),
      Object.keys(methods)
        .map(
          (m) =>
            `<button class="option ${method === m ? "current" : ""}" data-method="${m}">${icon(methods[m][4])}<div><strong>${nameOf(m)}</strong><p>${description(m)}</p></div>${method === m ? icon("check") : ""}</button>`,
        )
        .join(""),
    );
    all("[data-method]").forEach(
      (b) =>
        (b.onclick = () => {
          method = b.dataset.method;
          update();
          $("#modal").close();
        }),
    );
  };
  const reviewButton = () =>
    tr("Review servers", "بررسی سرورها") + icon("arrow");
  $("#review").innerHTML = reviewButton();
  for (const r of roles) {
    const box = $("#" + r),
      file = box.querySelector("[name=file]"),
      reset = box.querySelector(".reset");
    function sync() {
      const key = box.querySelector(":checked").value === "key";
      box.querySelector(".key").hidden = !key;
      box.querySelector(".pass").hidden = key;
      box.querySelector("[name=password]").required = !key;
      reset.hidden = !file.files.length;
      box.querySelector(".filebox b").innerHTML = reset.hidden
        ? tr("Choose a private key", "انتخاب کلید خصوصی")
        : esc(file.files[0].name);
    }
    reset.onclick = () => {
      file.value = "";
      sync();
    };
    box.onchange = sync;
    sync();
  }
  action(
    $("form"),
    async () => {
      const pair = { deployment_mode: "alongside", method };
      for (const r of roles) {
        const f = (n) => $("#" + r + " [name=" + n + "]"),
          auth = $("#" + r + " :checked").value;
        const a = {
          address: f("address").value.trim(),
          port: +f("port").value,
          domain: f("domain").value.trim(),
          auth,
        };
        remember[r] = { ...a };
        pair[r] = a;
        if (auth === "key") {
          const file = f("file").files[0];
          if (file?.size > 32768)
            throw Error("Use an SSH key smaller than 32 KiB.");
          if (file && f("key").value.trim())
            throw Error("Choose one key source per server.");
          a.private_key = file ? await file.text() : f("key").value;
          if (!a.private_key.trim())
            throw Error(
              "Choose or paste the " +
                (r === "iran" ? "Iran" : r) +
                " SSH private key.",
            );
          a.passphrase = f("passphrase").value;
        } else a.password = f("password").value;
      }
      const was = epoch;
      $("#review").innerHTML = tr("Checking DNS and SSH…", "بررسی DNS و SSH…");
      try {
        const res = await api("preflight", pair);
        if (epoch !== was) {
          await api("reviews/" + res.review_id, null, "DELETE");
          return;
        }
        method = pair.method;
        review = res.review_id;
        confirmHosts(res.servers);
      } finally {
        if ($("#review")) $("#review").innerHTML = reviewButton();
      }
    },
    "submit",
  );
}
async function discard() {
  if (review) {
    await api("reviews/" + review, null, "DELETE");
    review = "";
  }
}
function confirmHosts(servers) {
  render(
    banner(
      tr("Verify server identities", "تأیید هویت سرورها"),
      tr(
        "Compare both SSH fingerprints with your VPS provider.",
        "اثر انگشت هر دو سرور را با اطلاعات ارائه‌دهنده مطابقت دهید.",
      ),
      2,
    ) +
      '<div class="two">' +
      roles
        .map((r) => {
          const s = servers[r];
          return `<section class="card"><h2>${serverLabel(r)}</h2><p dir="ltr">${esc(s.domain)} · root@${esc(s.address)}:${s.port}</p><code>${esc(s.algorithm)}<br>${esc(s.fingerprint)}</code></section>`;
        })
        .join("") +
      `</div><section class="card plan"><h3>${nameOf(method)} · ${output(method)}</h3><p>${tr("Relaydesk will use root access to reserve free ports, install missing packages, create separate services and add firewall rules for the new ports.", "رله‌دسک با دسترسی روت، پورت‌های آزاد را رزرو می‌کند، بسته‌های لازم را نصب می‌کند و سرویس‌ها و قوانین فایروال جدید می‌سازد.")}</p>
 <p>${vpn(method) ? tr("The foreign server needs TUN and network namespace support.", "سرور خارج باید از TUN و فضای نام شبکه پشتیبانی کند.") : tr("Each server needs a TLS certificate or free TCP port 80. Profiles rotate every 72 hours with a 2-hour overlap.", "هر سرور به گواهی TLS یا پورت آزاد ۸۰ نیاز دارد. پروفایل‌ها هر ۷۲ ساعت با دو ساعت هم‌پوشانی عوض می‌شوند.")}</p>
 <label class="row"><input id="trust" type="checkbox">${tr("I verified both fingerprints and authorize installation.", "هر دو اثر انگشت را تأیید کردم و اجازهٔ نصب می‌دهم.")}</label></section>
 <div class="foot"><button id="back">${tr("Edit servers", "ویرایش سرورها")}</button><button id="deploy" class="primary" disabled>${tr("Deploy tunnel", "نصب تونل")}${icon("arrow")}</button></div>`,
  );
  $("#trust").onchange = () => ($("#deploy").disabled = !$("#trust").checked);
  action($("#back"), async () => {
    await discard();
    setup();
  });
  action($("#deploy"), async () => {
    const j = await api("reviews/" + review + "/deploy", {});
    review = "";
    showJob(j.job_id);
  });
}
async function historyView() {
  await discard();
  const { jobs } = await api("jobs");
  render(
    banner(
      tr("Deployments", "سوابق نصب"),
      tr(
        "Check progress or retrieve a profile.",
        "وضعیت نصب را ببینید یا پروفایل خود را دریافت کنید.",
      ),
    ) +
      (jobs.length
        ? jobs
            .map(
              (j) =>
                `<button class="history card" data-id="${j.id}"><div><strong>${nameOf(j.method)}</strong><p dir="ltr">${esc(j.domains.iran)} → ${esc(j.domains.foreign)}</p><time class="date" datetime="${j.created_at}"></time></div>${badge(j.status)}${icon("arrow")}</button>`,
            )
            .join("")
        : `<section class="card empty">${icon("history")}<h2>${tr("No deployments yet", "هنوز تونلی نصب نکرده‌اید")}</h2><button class="primary" id="create">${tr("New tunnel", "تونل جدید")}</button></section>`),
    "history",
  );
  if ($("#create")) $("#create").onclick = setup;
  all(".history").forEach((b) => (b.onclick = () => showJob(b.dataset.id)));
}
function showJob(id) {
  render(
    banner(
      tr("Deployment activity", "روند نصب"),
      tr(
        "You can return to this page from Deployments.",
        "از بخش سوابق نصب می‌توانید به این صفحه برگردید.",
      ),
      3,
    ) +
      `<section class="card"><h2 id="status" aria-live="polite">${tr("Connecting…", "در حال اتصال…")}</h2><progress max="8"></progress><ul></ul><button id="cancel">${tr("Cancel deployment", "لغو نصب")}</button></section>`,
  );
  const was = epoch,
    url = "jobs/" + id;
  action($("#cancel"), async () => {
    await api(url + "/cancel", {});
    if (epoch === was) $("#cancel").hidden = true;
  });
  async function refresh() {
    try {
      const j = await api(url);
      if (epoch !== was) return;
      if (j.status === "complete") {
        access(j);
        return;
      }
      $("#status").innerHTML = nameOf(j.method) + " " + badge(j.status);
      $("progress").value = j.stage;
      $("ul").innerHTML = j.events
        .map(
          (e) =>
            `<li><time datetime="${e.at}"></time><div>${message(e.message, true)}</div></li>`,
        )
        .join("");
      localize();
      if (!["running", "queued"].includes(j.status)) {
        $("#cancel").hidden = true;
        error(Error(j.error || "Deployment ended."));
        return;
      }
      poll = setTimeout(refresh, 1700);
    } catch (e) {
      if (epoch === was) error(e);
    }
  }
  refresh();
}
function access(j) {
  const r = j.result,
    url = "/api/jobs/" + j.id,
    p = r.profile;
  render(
    banner(
      tr("Tunnel ready", "تونل آماده است"),
      tr(
        "Keep these access details private.",
        "اطلاعات دسترسی را محرمانه نگه دارید.",
      ),
      4,
    ) +
      (p
        ? `<section class="card"><h2 dir="ltr">${esc(p.filename)}</h2><p>${tr("Import the file and test your connection in", "فایل را وارد کنید و اتصال را در این برنامه آزمایش کنید")} <bdi>${j.method === "wireguard" ? "WireGuard" : "OpenVPN Connect"}</bdi></p></section>`
        : r.subscriptions
            .map(
              (b) =>
                `<section class="card bundle"><img src="${url}/qr/${b.name}" alt="${esc(b.label)} QR"><div><h2>${nameOf(b.name)} · ${tr("5 profiles", "۵ پروفایل")}</h2><p>${tr("Scan or import this URL in your VLESS client. Refresh hourly.", "کد را اسکن کنید یا لینک را در برنامهٔ VLESS وارد کنید. به‌روزرسانی را روی یک ساعت تنظیم کنید.")}</p><code>${esc(b.url)}</code><button data-copy>${icon("copy")}${tr("Copy subscription", "کپی لینک اشتراک")}</button></div></section>`,
            )
            .join("")) +
      `<div class="foot"><a class="primary" href="${url}/download" download>${icon("download")}${p ? tr("Download profile", "دانلود پروفایل") : tr("Download access details", "دانلود اطلاعات دسترسی")}</a><button id="another">${tr("Create another", "ساخت تونل دیگر")}</button></div>` +
      (r.panels?.length
        ? '<details class="card"><summary>' +
          tr("Panel credentials", "اطلاعات ورود به پنل") +
          "</summary>" +
          r.panels
            .map(
              (a) =>
                `<h3>${serverLabel(a.role)}</h3><a dir="ltr" href="${esc(a.url)}" target="_blank" rel="noreferrer">${esc(a.url)}</a><code>${esc(a.username)}<br>${esc(a.password)}</code>`,
            )
            .join("") +
          "</details>"
        : "") +
      (r.ports
        ? '<details class="card"><summary>' +
          tr("Reserved ports", "پورت‌های رزروشده") +
          "</summary>" +
          roles
            .map(
              (k) =>
                "<h3>" +
                serverLabel(k) +
                "</h3><code>" +
                esc(JSON.stringify(r.ports[k])) +
                "</code>",
            )
            .join("") +
          "</details>"
        : ""),
  );
  $("#another").onclick = setup;
  all("[data-copy]").forEach((b, i) =>
    action(b, async () => {
      await navigator.clipboard.writeText(r.subscriptions[i].url);
      b.innerHTML = icon("check") + tr("Copied", "کپی شد");
    }),
  );
}
localize();
api("session").then(session => {
  const query = new URLSearchParams(location.search);
  const chapter = new Map([["homebrew", 11], ["apt", 15], ["connect", 16]]).get(query.get("guide"));
  if (chapter && query.get("lang") === "fa" && !operatorPage) lang = "fa";
  enter(session);
  if (chapter && !operatorPage) openGuide(chapter);
}).catch(error);
