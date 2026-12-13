# Pip’s first delivery

A 60-second silent film for Relaydesk, in English and Persian. One little courier carries an envelope between two floating server islands. The letter can only get through after the viewer has helped Pip join the islands.

## Direction

Keep the Iran entry on the left and the foreign exit on the right, even when changing language. Mint traces the outbound Native path. Apricot follows BackPack home. Pip’s yellow helmet and red scarf stay visible against the violet sky. Leave room above the flight path for the captions. All change happens inside one landscape.

## Script and camera plan

| Time | Story and screen copy | Movement and transition |
| --- | --- | --- |
| 00–04 | **Meet Pip, your packet.** Two servers. No route yet. | A little courier floats between two broken lines with a sealed letter. Pip looks down. The dotted lines recede as the launch pad wakes. |
| 04–08 | **Start with Relaydesk.** On the web, Mac or Linux. | The camera moves toward the device as Web, Homebrew and APT appear in sequence. Pip draws back before taking off. |
| 08–13 | **Connect both domains.** Iran entry and foreign exit. | Follow Pip from the first radio mast to the second. Small sparks mark the two endpoints. |
| 13–17.7 | **Check both SSH keys.** Compare the fingerprints. | Push in on the exit antenna. Pan across the landscape with Pip. Each mast lights independently when the corresponding check lands. |
| 17.7–22.5 | **Build a Native route.** Relaydesk finds free ports. | Pull back to fit the full crossing. A mint cable grows behind Pip. Pulses begin to travel along it. |
| 22.5–27.8 | **Add BackPack.** Two routes, two subscriptions. | Pip banks and returns along the lower apricot arc, completing the pair. |
| 27.8–33 | **Pick a subscription.** Copy its link or scan its QR. | The launch pad becomes the receiving phone. The camera follows the envelope down to a symbolic scanner. |
| 33–39.5 | **Five VLESS profiles.** Refresh in V2Box to load all five. | Five numbered packets fly into the phone in staggered arcs. Each impact lights its own row. Hold on the count. |
| 39.5–44.5 | **Using WireGuard?** Import a .conf file instead. | Pip banks left. A folded file drops into the same phone and a check appears. |
| 44.5–49.5 | **Or OpenVPN?** Import .ovpn in OpenVPN Connect. | Mirror the delivery from the right to show the other file type. |
| 49.5–55 | **Try your connection.** Connect and open a favorite site. | The phone reveals a turning globe. A check lands and the camera pulls back to follow the return signal across both towers. |
| 55–60 | **Delivered!** Build yours with New tunnel. | Pip celebrates under a shower of stars. The camera settles on the original framing and the next letter arrives as the loop resets. |

## فارسی

پیپ نامه‌ای دارد، اما میان دو سرور هنوز راهی نیست. هاب را باز می‌کنیم، دامنه‌ها را وصل می‌کنیم و اثر انگشت هر دو سرور را با پنل میزبان می‌سنجیم. پیپ در رفت مسیر Native را می‌کشد و در برگشت BackPack را. برای هر مسیر یک لینک اشتراک داریم. با وارد کردن لینک یا اسکن کد و به‌روزرسانی اشتراک، پنج پروفایل در V2Box ظاهر می‌شود. برای وایرگارد یا اوپن‌وی‌پی‌ان می‌توانیم به‌جای اشتراک، فایل مخصوص همان برنامه را وارد کنیم. وقتی اتصال را امتحان می‌کنیم، نامه می‌رسد. حالا با «تونل جدید» مسیر خودتان را بسازید.

## Production

The diagrams explain the workflow. They contain no real hostnames, credentials or scannable access codes. The file imports illustrate separate choices. The English and Persian caption tracks are in [tour.py](tour.py).

Run the renderer from the project root on macOS with Python 3.12+, Pillow with RAQM and WebP support, PyTweening 1.2.0, and FFmpeg with libx264. It uses the system Avenir Next and Menlo fonts and the project's bundled Vazirmatn. Each run produces a muted MP4 for the homepage, an animated GIF for GitHub and a still WebP for reduced motion.

```sh
python3 design/tour.py
python3 design/tour.py --fa
```
