"use strict";

// Each chapter stays open across language changes.
function openGuide() {
  const chapters = [
    [
      ["Start here", "از اینجا شروع کنید"],
      ["Already have a QR code, link or file? Skip to steps 7 or 8. You only need the server forms if you’re setting up the connection yourself.",
       "کد QR، لینک یا فایل دارید؟ مستقیم به بخش ۷ یا ۸ بروید. فقط کسی که تونل را می‌سازد باید فرم سرورها را پر کند."],
      ["For setup, use two servers you manage. Your device connects to the Iran server first. The foreign server connects to the internet for you. Each needs its own address, domain name and login.",
       "برای راه‌اندازی به دو سرور تحت مدیریت خودتان نیاز دارید. دستگاه شما ابتدا به سرور ایران وصل می‌شود و از طریق سرور خارج به اینترنت می‌رسد. برای هر سرور، آدرس، نام دامنه و اطلاعات ورود جداگانه لازم است."],
      ["On the hosted site, check HTTPS and choose Create account. Get a single-use invitation from the operator. Within 24 hours enter your code, username and a unique password of at least 16 characters. Save it in your password manager. There is no email reset.",
       "در سایت، HTTPS را بررسی و «ساخت حساب» را انتخاب کنید. از مدیر کد دعوت یک‌بارمصرف بگیرید. تا ۲۴ ساعت کد، نام کاربری و رمز اختصاصی حداقل ۱۶ نویسه‌ای را وارد کنید. رمز را در برنامهٔ مدیریت رمز ذخیره کنید. بازیابی با ایمیل وجود ندارد."],
      ["The operator signs in as operator and selects Invite, then Generate invitation. Share only the code privately. Local installations have independent accounts. On Mac use Show Web Password File for the local operator. On Linux read the file path shown at startup.",
       "مدیر با نام operator وارد می‌شود و «دعوت» و سپس «ساخت کد دعوت» را می‌زند. فقط کد را خصوصی بفرستید. حساب‌های محلی مستقل‌اند. در مک برای رمز مدیر محلی Show Web Password File را بزنید. در لینوکس فایل نشان‌داده‌شده در ابتدای اجرا را بخوانید."],
      ["Sign in and select New tunnel. Use Guide to reopen this guide without clearing the form. Your account shows only your deployments.",
       "روی «ورود» و سپس «تونل جدید» بزنید. با دکمهٔ «راهنما» می‌توانید بدون پاک شدن فرم به راهنما برگردید. فقط سوابق نصب حساب خود را می‌بینید."]
    ],
    [
      ["Collect the server details", "اطلاعات دو سرور را پیدا کنید"],
      ["In each hosting dashboard, open the VPS (a rented virtual server). Write down its public IPv4 address, SSH port and domain. SSH is the secure login the Hub uses to install software. Confirm that the administrator account named root can sign in.",
       "در پنل شرکت میزبان، صفحهٔ هر سرور مجازی یا VPS را باز کنید. آدرس عمومی IPv4، پورت SSH و دامنهٔ آن را یادداشت کنید. SSH راه امن ورود برای نصب برنامه است. مطمئن شوید حساب مدیر سرور با نام root اجازهٔ ورود دارد."],
      ["Use two different x86-64 Ubuntu or Debian machines with systemd, Python 3, at least 1 GiB of free disk space and working package downloads. Take a provider snapshot first so you have a recovery point.",
       "دو سرور متفاوت با اوبونتو یا دبیان ۶۴ بیتی از نوع x86-64، سیستم‌دی، پایتون ۳، حداقل یک گیگابایت فضای خالی و امکان دانلود بسته‌ها لازم است. پیش از شروع از هر دو سرور در پنل میزبان نسخهٔ پشتیبان یا Snapshot بگیرید."],
      ["Find the root password or the private SSH key you saved when creating each machine. If you have neither, use the provider’s recovery instructions before continuing.",
       "رمز root یا فایل کلید خصوصی SSH را که هنگام ساخت هر سرور ذخیره کرده‌اید پیدا کنید. اگر هیچ‌کدام را ندارید، ابتدا از راهنمای بازیابی شرکت میزبان کمک بگیرید."]
    ],
    [
      ["Connect the two domain names", "دو نام دامنه را به سرورها وصل کنید"],
      ["A domain is a name for an address. In the DNS settings of your own domain, choose Add record. For example, if you own example.com, select type A, name ir and the Iran server’s public IPv4 as the value. Save.",
       "دامنه نامی برای یک آدرس است. در تنظیمات DNS دامنهٔ خودتان «افزودن رکورد» را بزنید. برای نمونه اگر مالک example.com هستید، نوع A، نام ir و در قسمت مقدار، IPv4 عمومی سرور ایران را وارد و ذخیره کنید."],
      ["Add a second A record named exit with the foreign IPv4. In Cloudflare, choose DNS only (gray cloud) for both. Leave TTL on Auto. Use new names so you do not overwrite a website.",
       "یک رکورد A دیگر با نام exit و آدرس سرور خارج بسازید. در کلادفلر برای هر دو گزینهٔ DNS only یا ابر خاکستری را بزنید و TTL را روی Auto بگذارید. نام‌های تازه انتخاب کنید تا سایت قبلی تغییر نکند."],
      ["The example names become ir.example.com and exit.example.com. Replace example.com with your domain. Each name must point to just its own IPv4, with no extra A or AAAA records. Wait for DNS to update before review.",
       "در این نمونه نام‌ها ir.example.com و exit.example.com می‌شوند. به جای example.com دامنهٔ خودتان را بنویسید. هر نام باید فقط به همان IPv4 برسد و رکورد A اضافه یا AAAA نداشته باشد. صبر کنید تا تغییرات DNS اعمال شود."]
    ],
    [
      ["Pick a method for your app", "روش مناسب برنامه‌تان را انتخاب کنید"],
      ["Tap Tunnel method. For V2Box, start with Native reverse. It gives you one subscription with five profiles. BackPack is another route. Native + BackPack creates two subscriptions that share the same five device identities.",
       "روی «روش اتصال» بزنید. برای V2Box با «معکوس بومی» شروع کنید. یک اشتراک با پنج پروفایل می‌گیرید. «بک‌پک» مسیر دیگری است. «بومی و بک‌پک» دو اشتراک می‌سازد که شناسه‌های همان پنج دستگاه را دارند."],
      ["Rakhsh + Shabdiz and C-Tunnel need extra software on the Hub. C-Tunnel also needs TUN support. Music may still show ads. WARP exit requires a working WARP SOCKS proxy on the foreign server at 127.0.0.1 port 40000.",
       "«رخش و شبدیز» و «سی‌تانل» به نرم‌افزار اضافی روی هاب نیاز دارند. سی‌تانل به قابلیت TUN هم نیاز دارد. در روش موسیقی ممکن است تبلیغ ببینید. برای خروجی وارپ باید از قبل پروکسی WARP SOCKS روی سرور خارج در آدرس 127.0.0.1 و پورت ۴۰۰۰۰ فعال باشد."],
      ["For the WireGuard app choose WireGuard. For OpenVPN Connect choose OpenVPN UDP if your network supports it, or TCP if UDP is unavailable. These options give you one private file. Ask the host about WireGuard, TUN and network namespace support first.",
       "برای برنامهٔ وایرگارد روش «وایرگارد» را بزنید. برای OpenVPN Connect اگر شبکه اجازه می‌دهد UDP و در غیر این صورت TCP را انتخاب کنید. یک فایل خصوصی دریافت می‌کنید. ابتدا از میزبان دربارهٔ پشتیبانی از WireGuard، ‏TUN و فضای نام شبکه بپرسید."],
      ["VLESS methods need access to GitHub releases and a valid certificate on each server or free, publicly reachable TCP port 80 for issuance. If a site uses that port, leave it running and ask the administrator about the certificate.",
       "روش‌های VLESS به دسترسی به فایل‌های انتشار گیت‌هاب و روی هر سرور به گواهی معتبر یا پورت آزاد و عمومی ۸۰ از نوع TCP برای صدور گواهی نیاز دارند. اگر سایتی از این پورت استفاده می‌کند آن را متوقف نکنید و دربارهٔ گواهی از مدیر سرور بپرسید."]
    ],
    [
      ["Fill in both server cards", "هر دو بخش فرم را پر کنید"],
      ["Start with Iran (Entry). In Server address enter the public IPv4 or hostname. A single root@ prefix is optional. Leave SSH port at 22 unless your provider gave you a different number. Put the port only in its own box.",
       "از سرور ایران (ورودی) شروع کنید. در «آدرس سرور» آدرس عمومی IPv4 یا نام میزبان را بنویسید. می‌توانید یک بار ‎root@‎ را به ابتدای آن اضافه کنید. «پورت SSH» را روی ۲۲ بگذارید مگر میزبان عدد دیگری داده باشد. پورت را فقط در کادر خودش وارد کنید."],
      ["In Connected domain type your full Iran name, like ir.example.com. Omit https://, slashes, spaces and port numbers. For Password use this server’s root password. The Hub password will not work here.",
       "در «دامنهٔ متصل» نام کامل دامنهٔ ایران مانند ir.example.com را بدون ‎https://‎، خط مورب، فاصله یا شمارهٔ پورت بنویسید. اگر «رمز عبور» را انتخاب کردید، رمز root همین سرور را وارد کنید. رمز هاب اینجا کاربرد ندارد."],
      ["For SSH key choose the private file, such as id_rsa. The .pub file is the public half. To paste instead, include all lines from BEGIN through END. A file path alone will not work. Enter a passphrase only if the key has one.",
       "برای «کلید SSH» فایل خصوصی مانند id_rsa را انتخاب کنید. فایل با پسوند ‎.pub‎ عمومی است. برای جای‌گذاری متن، همهٔ خطوط از BEGIN تا END را وارد کنید. مسیر فایل به‌تنهایی کافی نیست. فقط اگر کلید رمز دارد عبارت عبور آن را بنویسید."],
      ["Repeat for Foreign (Exit) with the other server’s address, domain and login. Review servers sends these credentials to the Hub for temporary processing in memory. Only use a Hub you trust with root access.",
       "همین کار را در بخش سرور خارج (خروجی) با آدرس، دامنه و اطلاعات ورود سرور دوم انجام دهید. با زدن «بررسی سرورها»، اطلاعات ورود برای پردازش موقت در حافظه به هاب فرستاده می‌شود. فقط از هابی استفاده کنید که برای دسترسی کامل به سرورها به آن اعتماد دارید."]
    ],
    [
      ["Verify identity and install", "هویت سرورها را بررسی و نصب کنید"],
      ["Tap Review servers. A fingerprint is the server’s unique key identifier. In the provider console, find the SSH host key fingerprint for the algorithm displayed. If you cannot find it, ask provider support to confirm it through your account.",
       "«بررسی سرورها» را بزنید. اثر انگشت شناسهٔ کلید سرور است. در کنسول میزبان اثر انگشت کلید SSH سرور را برای الگوریتم نمایش‌داده‌شده پیدا کنید. اگر پیدا نشد، از طریق حساب خودتان از پشتیبانی میزبان تأیید بگیرید."],
      ["Compare every character after SHA256 for both machines. If either differs, stop and choose Edit servers. Never approve a mismatch. The review expires after 15 minutes. Start again if needed.",
       "همهٔ نویسه‌های بعد از SHA256 را برای هر دو سرور مقایسه کنید. اگر حتی یکی فرق داشت، توقف کنید و «ویرایش سرورها» را بزنید. اختلاف را تأیید نکنید. بررسی پس از ۱۵ دقیقه منقضی می‌شود و باید دوباره انجام شود."],
      ["When both match, tick the confirmation and press Deploy tunnel once. This authorizes root access, package installation, new services and firewall rules. The Hub chooses unused ports. Watch the activity until Tunnel ready appears.",
       "اگر هر دو برابر بودند، تیک تأیید را بزنید و فقط یک بار «نصب تونل» را انتخاب کنید. با این کار اجازهٔ دسترسی root، نصب بسته‌ها، ساخت سرویس و افزودن قوانین فایروال را می‌دهید. هاب پورت‌های آزاد را انتخاب می‌کند. صبر کنید تا «تونل آماده است» را ببینید."]
    ],
    [
      ["Use a subscription in V2Box", "اشتراک را به V2Box اضافه کنید"],
      ["On the same device, choose Copy subscription. In V2Box open the configuration list, tap + and choose the subscription option. Give it a name like Home, paste the complete HTTPS link in the URL field and save. Labels vary by version.",
       "روی همان دستگاه «کپی لینک اشتراک» را بزنید. در V2Box بخش تنظیمات اتصال یا Configs را باز کنید، روی + بزنید و گزینهٔ اشتراک یا Subscription را انتخاب کنید. نامی مثل «خانه» بدهید، لینک کامل HTTPS را در URL بچسبانید و ذخیره کنید. نام گزینه‌ها در نسخه‌های مختلف فرق دارد."],
      ["On a second screen, display the subscription QR. In the client choose Scan QR and point the camera at it. If the scanner only accepts individual profiles, use the subscription link instead. Never upload the QR to a decoding website.",
       "اگر صفحهٔ دوم دارید کد QR اشتراک را روی آن نشان دهید. در برنامه Scan QR را بزنید و دوربین را روبه‌روی کد بگیرید. اگر اسکنر فقط پروفایل تکی قبول می‌کند، با لینک اشتراک وارد کنید. عکس کد را در سایت‌های خواندن QR بارگذاری نکنید."],
      ["Refresh the subscription. Expect five entries per link. Choose one profile per device, tap Connect and approve the system VPN prompt for your trusted app. Repeat with the second link if you chose both routes.",
       "اشتراک را به‌روز کنید. برای هر لینک باید پنج مورد ببینید. برای هر دستگاه یک پروفایل انتخاب کنید، Connect را بزنید و درخواست VPN سیستم را برای برنامهٔ مورد اعتماد تأیید کنید. اگر دو مسیر ساخته‌اید، لینک دوم را هم اضافه کنید."],
      ["Set automatic subscription updates to every hour if available. IDs change every 72 hours and the previous ones work for two more hours. If the device was offline, refresh manually and select a current entry.",
       "اگر برنامه اجازه می‌دهد، به‌روزرسانی خودکار اشتراک را روی هر یک ساعت تنظیم کنید. شناسه‌ها هر ۷۲ ساعت عوض می‌شوند و قبلی‌ها دو ساعت دیگر کار می‌کنند. اگر دستگاه خاموش بوده، دستی به‌روز کنید و یک پروفایل تازه را انتخاب کنید."]
    ],
    [
      ["Import a WireGuard or OpenVPN file", "فایل وایرگارد یا OpenVPN را وارد کنید"],
      ["Choose Download profile and look in Downloads. Keep the file private. If you have a text file listing panel details, go back to Deployments and open the correct VPN installation.",
       "«دانلود پروفایل» را بزنید و پوشهٔ دانلودها را ببینید. فایل را محرمانه نگه دارید. اگر یک فایل متنی با اطلاعات پنل گرفته‌اید، به «سوابق نصب» برگردید و نصب مربوط به VPN را باز کنید."],
      ["For .conf open WireGuard, choose Add tunnel and import from a file. Select the downloaded file and activate it on one device. For .ovpn open OpenVPN Connect, choose Import Profile, select File, choose the download and connect.",
       "برای ‎.conf‎ برنامهٔ WireGuard را باز کنید، Add tunnel و ورود از فایل را بزنید. فایل را انتخاب و روی یک دستگاه فعال کنید. برای ‎.ovpn‎ در OpenVPN Connect گزینهٔ Import Profile و سپس File را بزنید، فایل را انتخاب کنید و وصل شوید."],
      ["Allow the system VPN prompt only for the app you just opened. If another VPN is active, disconnect it on this device before testing. Keep your old profile so you can switch back.",
       "فقط برای برنامه‌ای که همین حالا باز کردید اجازهٔ افزودن VPN بدهید. اگر VPN دیگری روی همین دستگاه فعال است پیش از آزمایش قطعش کنید. پروفایل قبلی را نگه دارید تا بتوانید برگردید."]
    ],
    [
      ["Test, save and sign out", "اتصال را امتحان کنید و خارج شوید"],
      ["Open a familiar website and play a short video. Test the apps you actually use. A connected icon alone cannot confirm working internet access. Disconnect and reconnect once to check the saved settings.",
       "یک سایت آشنا باز کنید و ویدیوی کوتاهی پخش کنید. برنامه‌های روزمره‌تان را هم امتحان کنید. علامت اتصال به‌تنهایی دسترسی اینترنت را ثابت نمی‌کند. یک بار قطع و وصل کنید تا مطمئن شوید تنظیمات ذخیره شده‌اند."],
      ["To return later, sign in to the same Hub, open Deployments and choose the matching domains and date. Download access details may include administrator passwords. Keep files, links and QR codes in private storage and sign out when done.",
       "برای دسترسی دوباره به همان هاب وارد شوید. در «سوابق نصب» دامنه‌ها و تاریخ درست را انتخاب کنید. «دانلود اطلاعات دسترسی» ممکن است شامل رمزهای مدیریت باشد. فایل‌ها، لینک‌ها و کدهای QR را در جای امن نگه دارید و در پایان خارج شوید."],
      ["Anyone with the subscription link can retrieve new profiles even after rotation. If shared accidentally, ask the administrator to revoke that access. Removing it from your device only removes your local copy.",
       "هر کسی که لینک اشتراک را دارد حتی پس از تعویض شناسه‌ها می‌تواند پروفایل تازه بگیرد. اگر لینک ناخواسته منتشر شد، از مدیر بخواهید دسترسی را لغو کند. پاک کردن از گوشی فقط نسخهٔ روی دستگاه را حذف می‌کند."]
    ],
    [
      ["When something goes wrong", "اگر مشکلی پیش آمد"],
      ["Sign-in failed? Check that you used your username and password for this Hub. After five failed attempts wait five minutes. DNS error? Check the two A records in step 3. If an old answer persists, wait for the DNS cache to update.",
       "ورود ناموفق بود؟ نام کاربری و رمز حساب همین هاب را بررسی کنید. پس از پنج تلاش ناموفق پنج دقیقه صبر کنید. خطای DNS دارید؟ دو رکورد A بخش ۳ را بررسی کنید. اگر هنوز آدرس قبلی دیده می‌شود صبر کنید تا حافظهٔ موقت DNS تازه شود."],
      ["SSH timed out? Check that both machines are running and their SSH ports allow this Hub. For an authentication error, confirm root access, the private key and its passphrase with the host. Do not send passwords in support tickets.",
       "مهلت SSH تمام شد؟ روشن بودن هر دو سرور و مجاز بودن اتصال هاب به پورت SSH را بررسی کنید. برای خطای ورود، امکان دسترسی root، کلید خصوصی و عبارت عبور را با میزبان بررسی کنید. در تیکت پشتیبانی رمز نفرستید."],
      ["Installation stopped? Open Deployments before retrying. Note the failed step, time and error without secrets. A failed install may leave packages or files behind. If the server is unreachable, use the hosting console and ask for help before starting again.",
       "نصب متوقف شد؟ پیش از تلاش مجدد «سوابق نصب» را باز کنید. مرحله، زمان و متن خطا را بدون اطلاعات محرمانه یادداشت کنید. ممکن است فایل‌ها یا بسته‌هایی باقی مانده باشند. اگر سرور در دسترس نیست از کنسول میزبان کمک بگیرید و نصب را تکرار نکنید."],
      ["No profiles or no traffic? Refresh the full subscription URL. Check Reserved ports with the provider’s firewall administrator. Allow only the required ports and protocols for each role. Never disable the firewall. Test on another connection and report which app and network failed.",
       "پروفایل یا اینترنت ندارید؟ لینک کامل اشتراک را به‌روز کنید. «پورت‌های رزروشده» را با مسئول فایروال میزبان بررسی کنید. فقط پورت‌ها و پروتکل‌های لازم برای هر نقش را مجاز کنید. فایروال را خاموش نکنید. روی شبکهٔ دیگری امتحان کنید و نام برنامه و شبکهٔ مشکل‌دار را گزارش دهید."]
    ]
  ];
  modal(tr("Setup guide", "راهنمای راه‌اندازی"),
    '<div class="manual">' +
    chapters.map(([title, ...steps], i) =>
      `<details ${i ? "" : "open"}><summary><b>${tr(String(i+1), (i+1).toLocaleString("fa-IR"))}</b>${tr(...title)}</summary><ol>${steps.map(step => "<li>" + tr(...step) + "</li>").join("")}</ol></details>`
    ).join("") + "</div>");
  const toggle = document.createElement("button");
  toggle.className = "guide-lang";
  toggle.textContent = t("فارسی", "English");
  toggle.onclick = () => {
    const current = [...all(".manual details")].find(d => d.getBoundingClientRect().bottom > toggle.getBoundingClientRect().bottom);
    lang = t("fa", "en");
    localStorage.setItem("relaydesk.language", lang);
    localize();
    toggle.textContent = t("فارسی", "English");
    current?.scrollIntoView({block: "start"});
  };
  $("#modal-title").after(toggle);
  $("#modal").scrollTop = 0;
}
