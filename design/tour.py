"""Render the 60 s Relaydesk tour on macOS with Pillow and ffmpeg.
Run python3 design/tour.py from the project root, then repeat with --fa.
"""
import math
import random
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path
import sys
from PIL import Image, ImageColor, ImageDraw, ImageFont

out = Path("tunnel_app/static")
W, H, S = 600, 744, 2
white, mint, peach, lilac, navy = "#fffafa", "#82f6ec", "#ffc699", "#c5b8ff", "#171336"
sin, cos, pi = math.sin, math.cos, math.pi
scenes = [
    ("Two servers.", "One private route.", "IRAN", "FOREIGN"),
    ("Choose where", "to run the Hub.", "APT", "HOMEBREW"),
    ("Connect your", "two domains.", "ENTRY", "EXIT"),
    ("Pick your route.", "Or build both.", "NATIVE", "BACKPACK"),
    ("Check both", "SSH fingerprints.", "REVIEW", "DEPLOY"),
    ("One subscription.", "Five profiles.", "VLESS", "QR + LINK"),
    ("Prefer a file?", "Import a profile.", "WIREGUARD", "OPENVPN"),
    ("Your connection,", "ready to test.", "SIGN IN", "NEW TUNNEL"),
]


persian = "--fa" in sys.argv
stem = "tour-fa" if persian else "tour"
if persian:
    scenes = [
        ("دو سرور،", "یک مسیر خصوصی", "ایران", "خارج"),
        ("هاب را کجا", "اجرا می‌کنید؟", "APT", "HOMEBREW"),
        ("دو دامنه را به", "سرورها وصل کنید", "ورودی", "خروجی"),
        ("یک مسیر بسازید", "یا هر دو را", "NATIVE", "BACKPACK"),
        ("اثر انگشت هر دو", "سرور را بررسی کنید", "بررسی", "نصب"),
        ("یک اشتراک،", "پنج پروفایل", "VLESS", "لینک و کد QR"),
        ("فایل می‌خواهید؟", "پروفایل را وارد کنید", "WIREGUARD", "OPENVPN"),
        ("اتصال را", "امتحان کنید", "ورود", "تونل جدید"),
    ]


def blend(a, b, t):
    return tuple(round(i + (j-i)*t) for i, j in zip(ImageColor.getrgb(a), ImageColor.getrgb(b)))


def ease(t):
    t = max(0, min(1, t))
    return t*t*(3-2*t)


def pt(x, y):
    return round(x*S), round(y*S)


def line(points, color, w=1):
    d.line([pt(x, y) for x, y in points], color, round(w*S), joint="curve")


def oval(x, y, a, b, color, w=0):
    box = [pt(x-a, y-b), pt(x+a, y+b)]
    d.ellipse(box, fill=None if w else color, outline=color, width=round(w*S))


def rect(x, y, w, h, r, color, edge=None, stroke=2):
    d.rounded_rectangle([pt(x, y), pt(x+w, y+h)], radius=r*S,
                        fill=color, outline=edge, width=round(stroke*S))


@lru_cache(None)
def font(size, style):
    if style == -2:
        f = ImageFont.truetype(out/"vazirmatn.woff2", size*S)
        f.set_variation_by_axes([760])
        return f
    file = "Menlo" if style == -1 else "Avenir Next"
    return ImageFont.truetype(f"/System/Library/Fonts/{file}.ttc", size*S, index=max(style, 0))


def text(x, y, msg, size, color=white, style=0, anchor="mm"):
    if persian and any("\u0600" <= ch <= "\u06ff" for ch in msg):
        style = -2
        if anchor == "lm":
            x, anchor = W-x, "rm"
    d.text(pt(x, y), msg, color, font(size, style), anchor=anchor)


def sky():
    rnd = random.Random(37)
    stops = [(0,"#151338"),(217,"#332572"),(411,"#9765ce"),(536,"#ff9b96"),
             (567,"#ffce99"),(570,"#8865ae"),(710,"#21194c"),(744,navy)]
    for (a, c), (b, e) in zip(stops, stops[1:]):
        for j in range(a, b):
            line([(0,j),(W,j)], blend(c,e,(j-a)/(b-a)), 1.5)
    for _ in range(260):
        x, y = rnd.randrange(W), rnd.randrange(480)
        r = rnd.choice([.5,.7,1])
        oval(x,y,r,r,rnd.choice(["#a6a8f4",white,"#8176c2"]))
    for x,y,r in [(488,117,6),(555,271,8),(50,300,4),(382,242,5),(100,413,6),(253,47,3)]:
        d.polygon([pt(x+cos(i*pi/4)*s, y+sin(i*pi/4)*s*1.35)
                   for i,s in enumerate([r,r*.25]*4)], white)
    oval(344,505,49,49,"#ffebc5")
    for j,c in enumerate(["#ac6fb4","#794f9c","#543d86","#32265e"]):
        ridge = []
        for x in range(-2,605,3):
            y = 520+j*16-(abs(x-300)/300)**1.43*(140-17*j)
            y += sin(x/36+j*7)*17 + cos(x/12+j)*5 + rnd.uniform(-4,4)
            ridge.append(pt(x,min(568,y)))
        d.polygon([pt(0,570),*ridge,pt(W,570)],c)
    line([(0,570),(600,570)],"#ffbaab",2)
    for _ in range(520):
        x,y = rnd.randrange(600),rnd.randrange(573,681)
        color = rnd.choice(["#c587b7","#9574be","#6a58af"]) if y < 626 else "#554593"
        if abs(x-344) < rnd.randrange(5,55):
            color = "#ffb395" if y < 619 else "#be81ae"
        line([(x,y),(x+rnd.randrange(2,32),y)],color)
    for flip in [False, True]:
        d.polygon([pt(600-x if flip else x,y) for x,y in
                   [(0,603),(70,615),(95,637),(170,647),(139,656),(230,680),(268,744),(0,744)]],navy)
    rect(0,690,600,54,0,navy)
    text(47,54,"Relaydesk",27,white,0,"lm")
    return im.copy()


def portal(x, y, col, side, t):
    # A stack of tilted elliptical ribs with an orbiting satellite.
    for j in range(11):
        u = x + (10-j)*side*2.7
        oval(u,y,56,126,navy)
        oval(u,y,56,126,blend("#443169",col,j/10),2 if j < 10 else 5)
    for j in range(1,8):
        oval(x,y,56-6*j,126-14*j,blend(col,navy,j/8),1.5)
    oval(x,y,60,134,white,1)
    a = side*t*1.7
    oval(x+60*cos(a),y+134*sin(a),5,5,white)


def ribbon(x1,x2,y,t,height=45,threads=13):
    for j in range(threads):
        pts = []
        for k in range(91):
            f = k/90
            z = sin(pi*f)*(height*sin(2*pi*f+t*1.3+.14*j)+(j-threads/2)*2.8)
            pts.append((x1+f*(x2-x1), y+z))
        line(pts,blend(mint,peach,j/max(threads-1,1)),2)
        if j%4 == 0:
            x,b = pts[int((t*.48+j*.21)%1*90)]
            oval(x,b,4,4,white)


def servers(t):
    for i,(x,col,name) in enumerate([(145,mint,"ir.example.com"),(455,peach,"exit.example.com")]):
        for j in range(3):
            y = 424-j*52 - (1-ease((t-i*.6-j*.18)*1.6))*53
            rect(x-87,y,174,47,11,navy,col)
            oval(x-61,y+23,6,6,col if t>i*.6+j*.18 else lilac)
            for k in range(6):
                line([(x+20+k*9,y+16),(x+20+k*9,y+30)],col,3)
        rect(x-117,493,234,50,25,navy)
        text(x,517,name,22,col,-1)
    if t>1.8:
        ribbon(232,368,395,t,15,6)


def check(x,y,t,col):
    oval(x,y,22,22,col)
    p = ease(t*3)
    line([(x-11,y),(x-11+8*p,y+8*p),(x-3+p*15,y+8-p*17)],navy,4)


def scene(i,t):
    # A comet crosses the sky while each scene holds.
    x = int(640 - t*102)
    for k in range(10):
        u = x+k*6
        line([(u,105-u/8),(u+6,105-(u+6)/8)],blend(white,"#211951",k/10),1.5)
    oval(x,105-x/8,2,2,white)
    a,b,left,right = scenes[i]
    offset = round(26*(1-ease(t*2))) if i else 0
    text(44+offset,139,a,55,white,0,"lm")
    text(44+offset,202,b,55,white,0,"lm")
    if i in (0,7):
        phase = t if not i else t-7.5
        portal(124,414,mint,-1,phase)
        portal(476,414,peach,1,phase)
        ribbon(124,476,414,phase)
    elif i == 1:
        rect(55,285,490,241,24,navy,lilac)
        for k,c in enumerate([peach,lilac,mint]):
            oval(90+k*23,315,6,6,c)
        line([(56,343),(544,343)],"#534983",2)
        for j,(os,cmd,c) in enumerate([("Debian / Ubuntu   ·   APT","relaydesk",mint),
                                       ("macOS   ·   Homebrew","relaydesk-hub",peach)]):
            y = 372+j*79
            text(89,y,os,21,c,2,"lm")
            elapsed = t-j*2.6
            text(89,y+34,cmd[:max(0,int(elapsed*9))],27,white,-1,"lm")
            rect(335,y+31,130,6,3,"#514779")
            rect(335,y+31,round(130*ease((elapsed-1)/1.4)),6,3,c)
            if elapsed>2.4:
                check(502,y+20,elapsed-2.4,c)
    elif i == 2:
        servers(t)
    elif i == 3:
        for j,(name,c) in enumerate([("Native reverse",mint),("BackPack",peach)]):
            y = 345+j*143
            rect(58,y-57,484,114,42,navy,c)
            text(90,y-20,name,26,c,0,"lm")
            ribbon(93,506,y+22,t+j*2,9,5)
            if t>.7+j*2:
                check(490,y-20,t-.7-j*2,c)
    elif i == 4:
        for j,(name,c) in enumerate([("Iran",mint),("Foreign",peach)]):
            x = 172+j*256
            oval(x,409,116,132,navy)
            for k in range(9):
                r = 85-k*9
                arc = min(320,max(0,int((t-j*2-.08*k)*215)))
                if arc:
                    d.arc([pt(x-r,398-r),pt(x+r,398+r)],-90,-90+arc,c,4*S)
            text(x,506,["ایران","خارج"][j] if persian else name,26,c)
            if t>2.25+j*2:
                check(x,398,t-2.25-j*2,c)
    elif i == 5:
        rect(55,365,170,86,42,navy,mint)
        text(140,407,"VLESS",30,mint)
        for j in range(5):
            p = ease((t-.62*j)*1.35)
            y = 282+63*j
            line([(225,408),(269,408),(326,y),(358,y)],navy,6)
            if p:
                line([(225,408),(269,408),(269+57*p,408+(y-408)*p),(269+89*p,408+(y-408)*p)],mint,3)
            rect(353,y-26,193,52,15,navy,mint if p==1 else lilac)
            if persian:
                text(428,y,"دستگاه "+"۱۲۳۴۵"[j],24,white)
            else:
                text(373,y,"Device "+str(j+1),23,white,2,"lm")
            if p==1:
                oval(518,y,7,7,mint)
    else:
        for j,(ext,c) in enumerate([(".conf",mint),(".ovpn",peach)]):
            x = 175+250*j
            y = 302+(1-ease((t-j)*1.2))*50
            d.polygon([pt(x+u,y+v) for u,v in [(-91,0),(41,0),(91,50),(91,221),(-91,221)]],navy)
            d.polygon([pt(x+u,y+v) for u,v in [(41,0),(41,50),(91,50)]],c)
            text(x,y+98,ext,38,c,-1)
            h = 156+9*sin(t*3+j)
            line([(x,y+h-23),(x,y+h+16)],white,5)
            line([(x-16,y+h),(x,y+h+16),(x+16,y+h)],white,5)
            line([(x-29,y+192),(x+29,y+192)],c,4)
    for x,msg,c in [(160,left,mint),(440,right,peach)]:
        rect(x-120,598,240,54,27,navy)
        text(x,624,msg,23,c,-1)
    text(551,54,f"0{i+1} / 08",20,lilac,-1,"rm")
    for k in range(8):
        x = 46+64*k
        rect(x,707,57,5,2,"#49416f")
        if k<=i:
            rect(x,707,round(57*(1 if k<i else t/7.5)),5,2,mint)


if __name__ == "__main__":
    im = Image.new("RGB",(W*S,H*S))
    d = ImageDraw.Draw(im)
    background = sky()
    with tempfile.TemporaryDirectory() as tmp:
        movie = tmp+"/tour.mkv"
        def ff(*args, **kw):
            return subprocess.Popen(["ffmpeg","-v","error","-y",*args],**kw)
        proc = ff("-f","rawvideo","-s",f"{W}x{H}","-pix_fmt","rgb24","-r","10",
                  "-i","-","-c:v","ffv1",movie,stdin=subprocess.PIPE)
        for frame in range(600):
            im = background.copy()
            d = ImageDraw.Draw(im)
            scene(frame//75,frame%75/10)
            small = im.resize((W,H),Image.Resampling.LANCZOS)
            if frame%75 in range(4) and frame >= 75:
                # Sweep a narrow slanted seam between neighboring scenes.
                x = int(800*ease((frame%75+1)/5))-110
                mask = Image.new("1",small.size)
                ImageDraw.Draw(mask).polygon([(0,0),(x+50,0),(x-50,H),(0,H)],1)
                small = Image.composite(small,previous,mask)
            if frame%75==74:
                previous = small
            if not frame:
                small.save(out/f"{stem}.webp", quality=94)
            proc.stdin.write(small.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise SystemExit(1)
        if ff("-i",movie,"-vf","palettegen",tmp+"/colors.png").wait():
            raise SystemExit(1)
        if ff("-i",movie,"-i",tmp+"/colors.png","-lavfi","paletteuse=dither=none:diff_mode=rectangle",
              "-loop","0",str(out/f"{stem}.gif")).wait():
            raise SystemExit(1)
