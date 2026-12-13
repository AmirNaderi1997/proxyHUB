"use strict";

// Each chapter stays open across language changes.
function openGuide(chapter = 1) {
  const chapters = [
    [
      ["Start here", "از اینجا شروع کنید"],
      ["For Mac with Homebrew open section 11. For APT on an Iran or foreign VPS open section 15. For the full path from servers to a working client, open section 16.",
       "برای نصب روی مک با Homebrew بخش ۱۱، برای نصب با APT روی سرور ایران یا خارج بخش ۱۵ و برای مسیر کامل ساخت تونل تا اتصال بخش ۱۶ را باز کنید."],
      ["Already have a QR code, link or file? Skip to steps 7 or 8. You only need the server forms if you’re setting up the connection yourself.",
       "کد QR، لینک یا فایل دارید؟ مستقیم به بخش ۷ یا ۸ بروید. فقط کسی که تونل را می‌سازد باید فرم سرورها را پر کند."],
      ["For setup, use two servers you manage. Your device connects to the Iran server first. The foreign server connects to the internet for you. Each needs its own address, domain name and login.",
       "برای راه‌اندازی به دو سرور تحت مدیریت خودتان نیاز دارید. دستگاه شما ابتدا به سرور ایران وصل می‌شود و از طریق سرور خارج به اینترنت می‌رسد. برای هر سرور، آدرس، نام دامنه و اطلاعات ورود جداگانه لازم است."],
      ["On the website, choose Create account. Pick a username and a unique password of at least 16 characters. Save them in your password manager. There is no email reset.",
       "در سایت «ساخت حساب» را بزنید. یک نام کاربری و رمز اختصاصی حداقل ۱۶ نویسه‌ای انتخاب کنید. آن‌ها را در برنامهٔ مدیریت رمز ذخیره کنید. بازیابی با ایمیل وجود ندارد."],
      ["The site administrator uses Operator sign-in. For the separate desktop apps, see section 11 for Mac or section 12 for Debian and Ubuntu.",
       "مدیر سایت از «ورود مدیر» وارد می‌شود. برای برنامهٔ مستقل مک بخش ۱۱ و برای دبیان و اوبونتو بخش ۱۲ را ببینید."],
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
    ],
    [
      ["Mac · Homebrew or ZIP","مک · نصب با Homebrew یا ZIP"],
      ["Want to use the website? Close this guide and choose Create account. The download is optional. The Mac app keeps its own accounts and installation history on this Mac.",
       "فقط می‌خواهید از سایت استفاده کنید؟ راهنما را ببندید و «ساخت حساب» را بزنید. دانلود لازم نیست. حساب‌ها و سوابق نسخهٔ مک جدا از سایت و روی همین دستگاه هستند."],
      ["Click the Apple logo at the top left, then About This Mac. Look for an Apple M-series chip and macOS 14 or newer. If you see Intel or an older version, use the website.",
       "بالا سمت چپ روی نشان سیب و سپس About This Mac بزنید. روبه‌روی Chip باید نامی مانند Apple M1 یا M2 و برای macOS نسخهٔ ۱۴ یا جدیدتر ببینید. اگر Intel یا نسخهٔ قدیمی‌تر دارید، از سایت استفاده کنید."],
      ["Already use Homebrew? Quit any earlier Relaydesk app. Open Terminal and run this command to install from the public Relaydesk tap. No GitHub login is needed. Open Relaydesk Hub in Applications and skip the ZIP instructions. Otherwise, follow the next step.",
       "اگر از Homebrew استفاده می‌کنید، نسخهٔ قبلی رله‌دسک را ببندید. در Terminal دستور زیر را برای نصب از مخزن عمومی پروژه اجرا کنید. نیازی به ورود به گیت‌هاب نیست. برنامه را از Applications باز کنید و مراحل فایل ZIP را رد کنید. اگر Homebrew ندارید، مرحلهٔ بعد را دنبال کنید.",
       "brew install --cask AmirNaderi1997/relaydesk/relaydesk-hub"],
      ["On the sign-in page under Download the app, click macOS once. Open Finder (the smiling face), choose Downloads and double-click the Relaydesk ZIP. If the app is already there, Safari has unpacked it for you.",
       "در صفحهٔ ورود، زیر «دانلود اپ» یک بار روی macOS بزنید. Finder را با نشان صورت خندان باز کنید، Downloads را انتخاب کنید و روی فایل ZIP رله‌دسک دو بار بزنید. اگر خود برنامه را می‌بینید، سافاری فایل را برایتان باز کرده است."],
      ["If a previous copy is open, wait for any installation to finish and quit it with Command + Q. Drag Relaydesk Hub into Applications. Open Applications and double-click Relaydesk Hub.",
       "اگر نسخهٔ قبلی باز است، تا پایان نصب‌های در حال اجرا صبر کنید و با Command + Q از برنامه خارج شوید. Relaydesk Hub را با ماوس به پوشهٔ Applications بکشید. آن پوشه را باز کنید و روی برنامه دو بار بزنید."],
      ["This build has no Apple notarization. If macOS blocks it, leave your security settings in place and use the website. If the app says port 8787 is busy, close the other local Relaydesk window and quit its app before retrying.",
       "این نسخه تأیید رسمی اپل ندارد. اگر مک جلوی اجرا را گرفت، تنظیمات امنیتی را تغییر ندهید و از سایت استفاده کنید. اگر پورت ۸۷۸۷ اشغال است، نسخهٔ محلی دیگر رله‌دسک را کامل ببندید و دوباره امتحان کنید."],
      ["The app signs you in automatically. Choose New tunnel and follow section 16 of this web guide. To use your browser instead, open the Relaydesk Hub menu and select Open in Browser. Choose Show Web Password File, open operator-access.txt and copy the password privately. Sign in as operator on the local page. Keep the app open during installation.",
       "برنامه خودش وارد حساب محلی می‌شود. «تونل جدید» را بزنید و از بخش ۱۶ راهنمای سایت ادامه دهید. برای کار در مرورگر، در منوی Relaydesk Hub گزینهٔ «باز کردن در مرورگر» و سپس «نمایش فایل رمز وب» را بزنید. فایل operator-access.txt را باز و رمز را خصوصی کپی کنید. در صفحهٔ محلی با نام operator وارد شوید. تا پایان نصب، برنامه را باز نگه دارید."]
    ],
    [
      ["Install on Debian or Ubuntu","نصب روی دبیان یا اوبونتو"],
      ["You need a desktop computer with Debian 12 or later or Ubuntu 24.04 or later. These steps install the Hub on your computer. Leave your two rented servers alone for now.",
       "یک رایانهٔ دسکتاپ یا لپ‌تاپ با دبیان ۱۲ یا جدیدتر یا اوبونتوی ۲۴٫۰۴ یا جدیدتر لازم دارید. این مراحل هاب را روی رایانهٔ خودتان نصب می‌کند. فعلاً روی سرورها کاری انجام ندهید."],
      ["Open Terminal from the applications menu. Paste the following line and press Enter. Continue if you see amd64. For arm64 or any other result, use the website.",
       "از فهرست برنامه‌ها Terminal را باز کنید. خط زیر را کپی کنید، در ترمینال با کلیک راست و Paste بچسبانید و Enter بزنید. اگر amd64 دیدید ادامه دهید. برای arm64 یا هر نتیجهٔ دیگر از سایت استفاده کنید.",
       "dpkg --print-architecture"],
      ["Under Download the app, click Debian / Ubuntu. Open Files and choose Downloads. Find the file ending in .deb. Double-click it and choose Install. If asked, enter your computer’s administrator password. If this works, skip the next step.",
       "زیر «دانلود اپ» روی Debian / Ubuntu بزنید. در برنامهٔ Files پوشهٔ Downloads را باز کنید. روی فایلی که به ‎.deb‎ ختم می‌شود دو بار بزنید و Install را انتخاب کنید. اگر رمز خواست، رمز مدیر همین رایانه را وارد کنید. اگر نصب شد، مرحلهٔ بعد را رد کنید."],
      ["If Install is missing, right-click an empty spot in the folder containing the file and choose Open in Terminal. Run this line. If your file name differs, use its exact name after ./. When you type the computer password, no characters appear. Press Enter.",
       "اگر Install نبود، در فضای خالی پوشه‌ای که فایل داخل آن است کلیک راست کنید و Open in Terminal را بزنید. دستور زیر را اجرا کنید. اگر نام فایل فرق دارد، نام دقیق آن را پس از ‎./‎ بگذارید. هنگام تایپ رمز رایانه چیزی دیده نمی‌شود. در پایان Enter بزنید.",
       "sudo apt install ./relaydesk_2.0_amd64.deb"],
      ["Open Relaydesk Hub from Applications, or type relaydesk in Terminal and press Enter. Leave this window open. If the browser does not open, type this address in your browser on the same computer.",
       "از فهرست برنامه‌ها Relaydesk Hub را باز کنید یا در ترمینال relaydesk بنویسید و Enter بزنید. پنجره را باز بگذارید. اگر مرورگر خودکار باز نشد، این آدرس را در مرورگر همین رایانه وارد کنید.",
       "http://127.0.0.1:8787"],
      ["In Files press Ctrl + L. Paste this path, press Enter and open the text file. Copy the password privately. Sign in on the local page as operator. Your website password is separate.",
       "در Files کلیدهای Ctrl + L را بزنید، مسیر زیر را بچسبانید و Enter بزنید. فایل متنی را باز و رمز را خصوصی کپی کنید. در صفحهٔ محلی با نام operator و همین رمز وارد شوید. رمز سایت جداست.",
       "~/.local/share/relaydesk/operator-access.txt"],
      ["Select New tunnel and follow section 16 of this web guide. After installation finishes, press Ctrl + C in the Relaydesk terminal to stop the local Hub. Next time, open the installed app again. You do not need to reinstall.",
       "«تونل جدید» را بزنید و از بخش ۱۶ راهنمای سایت ادامه دهید. پس از پایان نصب، در ترمینال رله‌دسک Ctrl + C را بزنید تا هاب محلی بسته شود. دفعهٔ بعد فقط برنامه را باز کنید. نصب دوباره لازم نیست."]
    ],
    [
      ["Prepare a Debian or Ubuntu VPS","آماده‌سازی سرور دبیان یا اوبونتو"],
      ["Prepare both servers here. Install the Hub only once, on your computer or on one VPS (section 15). Skip Hub installation if you use the hosted site.",
       "هر دو سرور را با این مراحل آماده کنید. هاب را فقط یک بار روی رایانه یا روی یکی از سرورها نصب کنید (بخش ۱۵). اگر از سایت استفاده می‌کنید، نصب هاب لازم نیست."],
      ["Take a snapshot in the hosting dashboard. Open the first server’s console as root. Run the following checks. Look for Debian or Ubuntu, amd64, systemd and at least 1 GiB available in the Avail column. If a check fails, ask your host before continuing.",
       "در پنل میزبان از سرور نسخهٔ پشتیبان یا Snapshot بگیرید. کنسول سرور اول را با حساب root باز کنید. دستورهای زیر را اجرا کنید. باید نام Debian یا Ubuntu، معماری amd64، عبارت systemd و در ستون Avail حداقل ۱ گیگابایت فضای خالی ببینید. اگر شرایط درست نیست، از میزبان کمک بگیرید.",
       "cat /etc/os-release\ndpkg --print-architecture\nps -p 1 -o comm=\ndf -h /"],
      ["Install the basic tools as root. Review the proposed packages. If apt lists removals or reports an error, stop. The options below avoid upgrading installed packages or removing existing ones.",
       "ابزارهای پایه را با حساب root نصب کنید. فهرست بسته‌های پیشنهادی را بخوانید. اگر خطا یا پیشنهاد حذف بسته دیدید، ادامه ندهید. گزینه‌های زیر برای جلوگیری از ارتقا یا حذف بسته‌های نصب‌شده هستند.",
       "apt-get update && apt-get install --no-upgrade --no-remove --no-install-recommends python3 ca-certificates curl openssl tar iproute2 iptables util-linux passwd openssh-server"],
      ["Verify that SSH is active and the tools are available. Keep your console open. Do not change SSH or firewall settings on a working machine. Repeat these steps on the second server.",
       "بررسی کنید SSH فعال باشد و مسیر ابزارها نمایش داده شود. کنسول را باز نگه دارید. تنظیمات SSH یا فایروال سروری را که در حال کار است تغییر ندهید. مراحل را روی سرور دوم هم تکرار کنید.",
       "systemctl is-active ssh\npython3 --version\ncommand -v systemctl useradd runuser apt-get openssl ip iptables"],
      ["For WireGuard or OpenVPN, check TUN on the foreign VPS. If you see TUN unavailable, ask the provider to enable it. Skip this check for Native reverse.",
       "برای وایرگارد یا OpenVPN روی سرور خارج وضعیت TUN را بررسی کنید. اگر TUN unavailable دیدید از میزبان بخواهید آن را فعال کند. برای روش معکوس بومی نیازی به این بررسی نیست.",
       "test -c /dev/net/tun && echo 'TUN available' || echo 'TUN unavailable'"],
      ["Return to section 3 for DNS. After you confirm installation, Relaydesk adds missing method-specific tools such as Certbot, WireGuard tools or OpenVPN. If a package is unavailable, check your provider’s package repositories.",
       "برای تنظیم دامنه به بخش ۳ برگردید. پس از تأیید نصب، هاب بسته‌های لازم برای روش انتخابی مانند Certbot، ابزارهای وایرگارد یا OpenVPN را در صورت نیاز نصب می‌کند. اگر بسته پیدا نشد، مخازن نرم‌افزاری را با میزبان بررسی کنید."]
    ],
    [
      ["Manual .deb download on a VPS","دانلود دستی فایل deb روی سرور"],
      ["Skip this if you use the website. These steps run the Linux app on one Debian 12+ or Ubuntu 24.04+ amd64 server without a desktop. Use an ordinary SSH account with sudo. Do not start the app as root.",
       "اگر از سایت استفاده می‌کنید، این بخش را رد کنید. برای اجرای برنامه بدون محیط گرافیکی روی یک سرور با دبیان ۱۲ یا اوبونتو ۲۴٫۰۴ به بالا و معماری amd64، با حساب معمولی دارای دسترسی sudo وارد شوید. خود برنامه را با root اجرا نکنید."],
      ["On the Hub VPS, check for amd64 and a username other than root. If you only have root, ask the host to set up a regular account with SSH and sudo first.",
       "روی سرور هاب باید amd64 و نامی غیر از root ببینید. اگر فقط root دارید ابتدا از میزبان یک حساب عادی با SSH و sudo بخواهید.",
       "dpkg --print-architecture\nwhoami"],
      ["On the Hub VPS, install the download tools. Enter your Linux password if asked. Then choose one of the next two download methods.",
       "روی سرور هاب ابزارهای دانلود را نصب کنید. اگر رمز خواست، رمز حساب لینوکس را بزنید. سپس فقط یکی از دو روش بعدی را برای دانلود انتخاب کنید.",
       "sudo apt-get update && sudo apt-get install --no-remove ca-certificates wget curl coreutils"],
      ["Download with wget. Copy the whole line into the VPS terminal and press Enter. Wait for 100%, then skip the curl step and verify the file.",
       "دانلود با wget. کل خط زیر را در ترمینال سرور بچسبانید و Enter بزنید. صبر کنید تا دانلود به ۱۰۰٪ برسد. سپس مرحلهٔ curl را رد کنید و فایل را بررسی کنید.",
       "cd ~ && wget -O relaydesk_2.0_amd64.deb https://github.com/AmirNaderi1997/proxyHUB/releases/download/v2.0.0/relaydesk_2.0_amd64.deb"],
      ["Alternative download with curl. Use this only if you skipped wget or it failed.",
       "روش جایگزین با curl. فقط اگر از wget استفاده نکردید یا دانلود ناموفق بود، این خط را اجرا کنید.",
       "cd ~ && curl -fL https://github.com/AmirNaderi1997/proxyHUB/releases/download/v2.0.0/relaydesk_2.0_amd64.deb -o relaydesk_2.0_amd64.deb"],
      ["Verify the file. Continue only if the result ends in OK. If the download or verification fails, stop and download a fresh copy from the release page.",
       "فایل را بررسی کنید. فقط اگر نتیجه به OK ختم شد ادامه دهید. اگر دانلود یا بررسی ناموفق بود، متوقف شوید و از صفحهٔ انتشار فایل تازه بگیرید.",
       "echo 'b62b0e90fc88625cdef6fbab59d84ada40c6ee60a0a75255e7f5826e4b4708ae  relaydesk_2.0_amd64.deb' | sha256sum -c -"],
      ["Install and launch the app. Keep this terminal open. Wait until it displays the local address. If port 8787 is already in use, do not stop another service. Use the hosted website instead.",
       "برنامه را نصب و اجرا کنید. این پنجره را باز نگه دارید و صبر کنید تا آدرس محلی نمایش داده شود. اگر پورت ۸۷۸۷ اشغال است، سرویس دیگری را متوقف نکنید و از سایت استفاده کنید.",
       "sudo apt-get install --no-remove ./relaydesk_2.0_amd64.deb && relaydesk"],
      ["On your own computer, open a second Terminal window. Replace USER and HOST with your regular account name and the Hub server address. This opens a private path to the app. Keep it open. Do not expose port 8787 to the internet.",
       "روی رایانهٔ خودتان پنجرهٔ دوم Terminal را باز کنید. به‌جای USER نام کاربر عادی و به‌جای HOST آدرس سرور هاب را بگذارید. این پنجره مسیر خصوصی ورود به برنامه را برقرار می‌کند. آن را باز بگذارید. پورت ۸۷۸۷ را روی اینترنت باز نکنید.",
       "ssh -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 USER@HOST"],
      ["Open this exact address in the browser on your computer. If your desktop already runs Relaydesk, quit that copy before starting the SSH connection.",
       "آدرس زیر را در مرورگر رایانهٔ خودتان باز کنید. اگر رله‌دسک روی رایانه باز است پیش از اتصال SSH از نسخهٔ محلی خارج شوید.",
       "http://127.0.0.1:8787"],
      ["In the second SSH window, read the password privately. On the local page sign in as operator. Keep both windows open until deployment finishes. To stop the Hub, press Ctrl + C in the first window and type exit in the second.",
       "در پنجرهٔ دوم SSH رمز را در محیط خصوصی بخوانید. در صفحهٔ محلی با نام operator وارد شوید. تا پایان نصب هر دو پنجره را باز بگذارید. برای توقف هاب در پنجرهٔ اول Ctrl + C و در پنجرهٔ دوم exit را بزنید.",
       "cat ~/.local/share/relaydesk/operator-access.txt"]
    ],
    [
      ["APT · Install on an Iran or foreign VPS", "نصب با APT روی سرور ایران یا خارج"],
      ["Choose ONE computer to run Relaydesk. It controls both servers over SSH. You can use the Iran VPS or the foreign VPS if it can download from GitHub Pages and reach both public SSH addresses, including its own. Otherwise use a separate trusted computer. Prepare both tunnel servers in section 13.",
       "هاب را فقط روی یک دستگاه نصب کنید. هاب با SSH هر دو سرور را مدیریت می‌کند. سرور ایران یا خارج را انتخاب کنید، به شرطی که به GitHub Pages و آدرس عمومی SSH هر دو سرور، حتی خودش، دسترسی داشته باشد. در غیر این صورت از رایانه‌ای مطمئن استفاده کنید. هر دو سرور را طبق بخش ۱۳ آماده کنید."],
      ["On your computer open Terminal. Replace USER with a regular Linux account that can use sudo and HOST with the chosen VPS address. For example, use mina@exit.example.com with your own details. Check the SSH fingerprint in your provider console before accepting. If you have only root, ask for a regular account first. On a Linux desktop, skip this SSH command.",
       "روی رایانهٔ خودتان Terminal را باز کنید. به‌جای USER نام کاربر عادی لینوکس با دسترسی sudo و به‌جای HOST آدرس سرور منتخب را بنویسید. مثلاً در mina@exit.example.com نام و آدرس خودتان را جایگزین کنید. پیش از پذیرش، اثر انگشت SSH را با پنل میزبان بسنجید. اگر فقط root دارید، ابتدا از میزبان حساب عادی بخواهید. روی دسکتاپ لینوکس این دستور را رد کنید.",
       "ssh USER@HOST"],
      ["Run the next steps in that window. Check for Debian 12+ or Ubuntu 24.04+, amd64 and a username other than root. If any value differs, use the website. APT installs the Hub from the project’s public repository. Skip the manual download in section 14.",
       "مراحل بعد را در همان پنجره اجرا کنید. باید دبیان ۱۲ یا اوبونتو ۲۴٫۰۴ به بالا، معماری amd64 و نام کاربری غیر از root ببینید. در غیر این صورت از سایت استفاده کنید. APT هاب را از مخزن عمومی پروژه نصب می‌کند و نیازی به دانلود دستی بخش ۱۴ ندارید.",
       "cat /etc/os-release\ndpkg --print-architecture\nwhoami"],
      ["Install the download tools. Enter the Linux account password if asked. If you see an error, stop here.", "ابزارهای دانلود را نصب کنید. اگر رمز خواست، رمز حساب لینوکس را وارد کنید. اگر خطا دیدید، ادامه ندهید.", "sudo apt-get update && sudo apt-get install -y ca-certificates wget"],
      ["Copy this entire block, including both parentheses. Paste it into Terminal and press Enter. It verifies the public key, adds the repository and asks APT to install Relaydesk. If prompted, review the package name and press Y. Never ignore a signature or checksum error.", "تمام کادر زیر را همراه با دو پرانتز کپی کنید، در ترمینال بچسبانید و Enter بزنید. دستورها کلید عمومی را بررسی می‌کنند، مخزن را اضافه و برنامه را نصب می‌کنند. اگر تأیید خواست، نام بسته را بررسی کنید و Y بزنید. اگر بررسی کلید یا امضا خطا داد، ادامه ندهید.", "(\n  set -e\n  work=$(mktemp -d)\n  trap 'rm -rf \"$work\"' EXIT\n  wget -O \"$work/relaydesk.gpg\" https://amirnaderi1997.github.io/relaydesk-apt/relaydesk.gpg\n  echo \"5811a640bbd36803bb3c93c2bca7771d4a3ccdda662cf5a85f2addcac283ffaa  $work/relaydesk.gpg\" | sha256sum -c -\n  sudo install -d -m 0755 /etc/apt/keyrings\n  sudo install -m 0644 \"$work/relaydesk.gpg\" /etc/apt/keyrings/relaydesk.gpg\n  echo 'deb [arch=amd64 signed-by=/etc/apt/keyrings/relaydesk.gpg] https://amirnaderi1997.github.io/relaydesk-apt/ stable main' | sudo tee /etc/apt/sources.list.d/relaydesk.list\n  sudo apt-get update\n  sudo apt-get install relaydesk\n)"],
      ["After installation, run this without sudo. Wait for 127.0.0.1:8787 and leave this window open. On Linux desktop, sign in as in section 12 and skip to section 16.",
       "بعد از نصب، این دستور را بدون sudo اجرا کنید. صبر کنید تا 127.0.0.1:8787 ظاهر شود و پنجره را باز بگذارید. روی دسکتاپ لینوکس طبق بخش ۱۲ وارد شوید و به بخش ۱۶ بروید.", "relaydesk"],
      ["On your own computer, open a SECOND terminal window. Use the same USER and HOST as before. This lets your browser reach the Hub privately. Keep both windows open. Never open port 8787 in the firewall. If your SSH port differs from 22, add -p followed by your SSH port immediately after ssh in both commands.",
       "روی رایانهٔ خودتان پنجرهٔ دوم ترمینال را باز کنید. همان USER و HOST قبلی را بگذارید. با این کار مرورگر شما خصوصی به هاب وصل می‌شود. هر دو پنجره را باز نگه دارید. پورت ۸۷۸۷ را در فایروال باز نکنید. اگر پورت SSH شما ۲۲ نیست، در هر دو دستور بلافاصله بعد از ssh گزینهٔ ‎-p‎ و شمارهٔ پورت را اضافه کنید.",
       "ssh -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 USER@HOST"],
      ["In the second window, after SSH connects, run this command privately. Save the generated password in a password manager. Never send anyone the file or a screenshot.",
       "در پنجرهٔ دوم پس از اتصال SSH، این دستور را دور از چشم دیگران اجرا کنید. رمز ساخته‌شده را در برنامهٔ مدیریت رمز ذخیره کنید. فایل یا عکس آن را برای کسی نفرستید.",
       "cat ~/.local/share/relaydesk/operator-access.txt"],
      ["Paste this address in your computer’s browser. For version 2.0 sign in as operator with the password you just read. Your website account is separate. Follow section 16 below to build a tunnel. If the page will not open, check both windows for errors and check that another Hub is not already using port 8787.",
       "این نشانی را در مرورگر رایانهٔ خودتان باز کنید. در نسخهٔ ۲٫۰ با نام operator و رمزی که خواندید وارد شوید. حساب سایت جداست. برای ساخت تونل بخش ۱۶ را دنبال کنید. اگر صفحه باز نشد، خطاهای هر دو پنجره را بخوانید و بررسی کنید که هاب دیگری پورت ۸۷۸۷ را اشغال نکرده باشد.",
       "http://127.0.0.1:8787"],
      ["After deployment finishes, save your results and sign out. To close the Hub press Ctrl+C in the first window and type exit in both SSH windows. To return, reconnect, run relaydesk and repeat the private browser connection. No reinstall is needed.",
       "بعد از پایان نصب تونل، نتیجه را ذخیره و از حساب خارج شوید. برای بستن هاب در پنجرهٔ اول Ctrl+C بزنید و در هر دو پنجرهٔ SSH دستور exit را اجرا کنید. دفعهٔ بعد دوباره وصل شوید، relaydesk را اجرا کنید و اتصال خصوصی مرورگر را بسازید. نصب دوباره لازم نیست."],
      ["Later, use this command to install available updates. Wait for any running deployment to finish before restarting the app.", "بعداً برای دریافت نسخه‌های جدید، دستور زیر را اجرا کنید. پیش از باز کردن دوبارهٔ برنامه صبر کنید تا نصب‌های در حال اجرا تمام شوند.", "sudo apt update && sudo apt install --only-upgrade relaydesk"]
    ],
    [
      ["Your first tunnel · From setup to import", "اولین تونل · از راه‌اندازی تا اتصال"],
      ["Use the website, Mac app (11) or APT installation (15). Stay in the same Hub throughout. Take snapshots of both servers. In your DNS panel point ir.example.com to Iran and exit.example.com to the foreign VPS using your own domain. Choose DNS only. See sections 2, 3 and 13 for checks.",
       "از سایت، برنامهٔ مک (۱۱) یا نسخهٔ APT (۱۵) استفاده کنید. تا پایان در همان هاب بمانید. از هر دو سرور نسخهٔ پشتیبان بگیرید. در پنل DNS با دامنهٔ خودتان نامی مثل ir.example.com را به ایران و exit.example.com را به خارج متصل کنید. حالت DNS only را بزنید. بررسی‌ها در بخش‌های ۲، ۳ و ۱۳ آمده است."],
      ["Choose New tunnel → Tunnel method. For V2Box select Native reverse or BackPack for one subscription, or Native + BackPack for two. Each link has its own QR and five VLESS profiles using your domain. The two routes share five device identities. See section 4 for certificates, Music and WARP. The packages omit the extra Rakhsh and C-Tunnel binaries.",
       "«تونل جدید» و سپس «روش اتصال» را بزنید. برای V2Box، روش Native reverse یا BackPack یک اشتراک می‌دهد و Native + BackPack دو اشتراک. هر لینک یک کد QR و پنج پروفایل VLESS با نام دامنهٔ شما دارد. شناسه‌های پنج دستگاه بین دو مسیر مشترک‌اند. برای گواهی، Music و WARP بخش ۴ را بخوانید. فایل‌های اجرایی اضافی Rakhsh و C-Tunnel در بسته‌ها نیستند."],
      ["Want a file instead? Pick WireGuard for the WireGuard app, or OpenVPN UDP or TCP for OpenVPN Connect. Check the server requirements in sections 4 and 13 first. Each deployment produces one private profile.",
       "فایل می‌خواهید؟ برای برنامهٔ WireGuard روش WireGuard و برای OpenVPN Connect روش OpenVPN UDP یا TCP را انتخاب کنید. ابتدا پیش‌نیازهای بخش‌های ۴ و ۱۳ را بررسی کنید. هر بار یک پروفایل خصوصی دریافت می‌کنید."],
      ["Fill in Iran (Entry) and Foreign (Exit), even when running the Hub on one of them. Use each server’s public IPv4, SSH port, connected domain and root password or private SSH key. Never enter 127.0.0.1 or your Hub password here. See section 5.",
       "حتی اگر هاب روی یکی از همین دو سرور است، هر دو فرم ایران (ورودی) و خارج (خروجی) را پر کنید. برای هر سرور IPv4 عمومی، پورت SSH، دامنهٔ متصل و رمز root یا کلید خصوصی SSH خودش را بدهید. اینجا 127.0.0.1 یا رمز هاب را وارد نکنید. بخش ۵ را ببینید."],
      ["Click Review servers. Match both SSH fingerprints against your provider consoles. Only if both match, tick the box and click Deploy tunnel once. The Hub selects available ports and installs services. Wait for Tunnel ready. If it stops, check section 10 before retrying.",
       "«بررسی سرورها» را بزنید. هر دو اثر انگشت SSH را با کنسول میزبان‌ها مقایسه کنید. فقط اگر هر دو یکی بودند، تیک تأیید را بزنید و یک بار «نصب تونل» را انتخاب کنید. هاب پورت‌های آزاد را انتخاب و سرویس‌ها را نصب می‌کند. تا دیدن «تونل آماده است» صبر کنید. اگر نصب متوقف شد ابتدا بخش ۱۰ را بخوانید."],
      ["For VLESS, click Copy subscription. In V2Box select + and Subscription, paste the complete HTTPS link, save and refresh. Or scan the QR from another screen. Check for five profiles per link and refresh hourly. Choose one and connect. See section 7.",
       "برای VLESS، «کپی لینک اشتراک» را بزنید. در V2Box از + گزینهٔ Subscription را انتخاب کنید، لینک کامل HTTPS را بچسبانید، ذخیره و به‌روز کنید. یا از روی نمایشگر دیگری QR را اسکن کنید. برای هر لینک باید پنج پروفایل ببینید. به‌روزرسانی را روی یک ساعت بگذارید. یکی را انتخاب کنید و وصل شوید. بخش ۷ را ببینید."],
      ["For a VPN file, select Download profile. Import .conf in WireGuard using Add tunnel, or .ovpn in OpenVPN Connect using Import Profile → File. Connect and load a familiar site. Keep your file, links and QR private. Find them again in Deployments on this Hub. See sections 8 and 9.",
       "برای فایل VPN، «دانلود پروفایل» را بزنید. فایل ‎.conf‎ را با Add tunnel در WireGuard یا ‎.ovpn‎ را با Import Profile و سپس File در OpenVPN Connect وارد کنید. وصل شوید و سایتی آشنا را باز کنید. فایل، لینک‌ها و QR را خصوصی نگه دارید. برای دسترسی دوباره به «سوابق نصب» در همین هاب بروید. بخش‌های ۸ و ۹ را ببینید."]
    ]
  ];
  modal(tr("Setup guide", "راهنمای راه‌اندازی"),
    '<div class="manual">' +
    chapters.map(([title, ...steps], i) =>
      `<details ${i+1 === chapter ? "open" : ""}><summary><b>${tr(String(i+1), (i+1).toLocaleString("fa-IR"))}</b>${tr(...title)}</summary><ol>${steps.map(([en, fa, command]) => `<li>${tr(en, fa)}${command ? `<code class="command" dir="ltr">${esc(command)}</code>` : ""}</li>`).join("")}</ol></details>`
    ).join("") + "</div>");
  all(".manual .command").forEach(code => {
    const copy = document.createElement("button");
    copy.className = "copy-command";
    copy.innerHTML = icon("copy") + tr("Copy", "کپی");
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(code.textContent);
        copy.innerHTML = icon("check") + tr("Copied", "کپی شد");
      } catch {
        const selection = window.getSelection();
        selection.selectAllChildren(code);
        copy.innerHTML = tr("Use your device’s Copy command", "گزینهٔ کپی دستگاه را بزنید");
      }
    };
    code.after(copy);
  });
  const toggle = document.createElement("button");
  toggle.className = "guide-lang";
  toggle.textContent = t("فارسی", "English");
  toggle.onclick = () => {
    const current = [...all(".manual details")].find(d => d.getBoundingClientRect().bottom > toggle.getBoundingClientRect().bottom);
    lang = t("fa", "en");
    localStorage.setItem("relaydesk.language", lang);
    localize();
    localizeTour();
    toggle.textContent = t("فارسی", "English");
    current?.scrollIntoView({block: "start"});
  };
  $("#modal-title").after(toggle);
  $("#modal").scrollTop = 0;
  if (chapter > 1) $(".manual details[open]").scrollIntoView({block:"start"});
}
