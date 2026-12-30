# Raspberry Pi Setup Guide

Takes the digest from "works on my computer" to "prints by itself every morning". Follow the steps in order. Each one ends with a check, so you know it worked before moving on.

## What you need

- **Raspberry Pi 3, 4, 5 or Zero 2 W.** It must be a 64-bit model. The Zero 2 W also needs a micro-USB to USB-A adapter for the printer.
- **microSD card** (16 GB or more) and the right **power supply** for the Pi
- **Epson LX-350** with a USB A-to-B cable and 9.5" x 11" continuous paper
- **Wi-Fi or Ethernet** where the printer lives
- **Your computer**, with a working copy of this project on it

You also need these three private files. They are never committed, so a fresh clone doesn't have them:

| File | What it is | If you don't have it |
|------|------------|----------------------|
| `credentials.json` | Google app credentials | [Appendix A](#appendix-a-google-login) |
| `token.json` | Your Google login | [Appendix A](#appendix-a-google-login) |
| `config.local.yaml` | Anthropic API key and personal settings | [Appendix B](#appendix-b-configlocalyaml) |

The digest runs without them, but the calendar and tasks print an error and the news is plain headlines.

---

## 1. Flash the SD card

1. Install [Raspberry Pi Imager](https://www.raspberrypi.com/software/) on your computer. Use the latest version: older ones don't apply the settings below to current Raspberry Pi OS.
2. Choose your Pi model, then **Raspberry Pi OS Lite (64-bit)** (it may be under "Raspberry Pi OS (other)"), then the SD card.
3. When it offers customisation, set:
   - **Hostname:** `digest`
   - **Username:** `pi`, plus a password you'll remember. The service file expects the name `pi`.
   - **Wi-Fi:** your network name and password (skip for Ethernet)
   - **Localisation:** your timezone
   - **Remote access:** turn on SSH
4. Write the card, put it in the Pi and plug in the power.

**Check:** after a few minutes, this logs you in from your computer:

```bash
ssh pi@digest.local
```

If the name isn't found, look up the Pi's IP address in your router and use `ssh pi@<ip address>`.

---

## 2. Install the software

On the Pi:

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git python3-pip python3-venv
git clone https://github.com/gekctek/dot-matrix-digest.git ~/dot-matrix-digest
cd ~/dot-matrix-digest
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

The last command can take several minutes on a small Pi.

**Check:** this prints `OK`:

```bash
venv/bin/python -c "import main; print('OK')"
```

---

## 3. Copy your private files

On your **computer**, from its copy of the project:

```bash
cd ~/git/dot-matrix-digest
scp credentials.json token.json config.local.yaml pi@digest.local:~/dot-matrix-digest/
```

Then on the **Pi**, make them readable only by you:

```bash
cd ~/dot-matrix-digest
chmod 600 credentials.json token.json config.local.yaml
```

**Check:** `git status --short` on the Pi prints nothing. The files are there, but git ignores them.

---

## 4. Connect the printer

1. Plug the printer into the Pi and turn it on.
2. Load the paper so that a perforation is right at the print head. Page breaks are measured from wherever the paper starts, and every print ends at the top of the next sheet, so this only needs doing when you load paper or clear a jam.
3. Give the `pi` user access to the printer:

   ```bash
   sudo usermod -a -G lp pi
   exit
   ```

4. Log back in with `ssh pi@digest.local`. The new permission only applies after logging in again.

**Check:** `groups` includes `lp`, and this lists the printer:

```bash
ls -l /dev/usb/lp0
```

---

## 5. Check the settings

`config.yaml` holds the shared settings and is updated from GitHub. **Don't edit it on the Pi:** an edit there can block automatic updates. Put anything you want to change on the Pi in `config.local.yaml`, which goes on top of it:

```bash
nano ~/dot-matrix-digest/config.local.yaml
```

```yaml
ai:
  api_key: "your key"      # already here if you copied the file

schedule:
  morning_time: "06:30"    # only if you don't want 07:00
```

You only need the lines you're changing. Lists, such as `news.sources` or `markets.watchlist`, are replaced as a whole, so copy the full list if you change one.

**About breaking alerts:** they are off by default. To try them, add `alerts:` with `enabled: true` under it. They print a page, day or night, whenever a BBC headline or summary contains "breaking", "urgent" or "emergency". That is a crude match which also catches promos, and it can print several as soon as the service starts.

The settings you're most likely to change:

| Setting | Default | Notes |
|---------|---------|-------|
| `schedule.morning_time` | `07:00` | 24-hour clock |
| `schedule.timezone` | `America/Detroit` | [Timezone names](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) |
| `weather.location` | `Midland,Michigan` | City or `lat,lon`; blank guesses from your internet connection |
| `weather.provider` | `wttr.in` | `openweathermap` needs `weather.api_key` and has no rain/snow chance or pressure trend |
| `agenda.calendar.calendars` | `primary` + US holidays | Google calendar IDs to read |
| `agenda.calendar.upcoming_days` | `3` | How far ahead "Coming up" looks |
| `news.interests` | see file | What the AI editor picks, in plain English |
| `news.weights` | local/state 3, national/science 1, world 0 | Points added to a story's score by area |
| `news.sources` | see file | RSS feeds, or `type: ourmidland` for the Midland Daily News |
| `markets.watchlist` | see file | Yahoo Finance symbols |
| `sudoku.difficulty` | `medium` | `easy`, `medium` or `hard` |
| `printer.device` | `/dev/usb/lp0` | Change it if step 4 showed another name |

---

## 6. Test print

```bash
cd ~/dot-matrix-digest
venv/bin/python digest.py
```

With an API key, building the news page costs about 7 cents. Printing again within 3 hours reuses it for free.

**Check:** two sheets print, the news starts at the top of the second, and the paper stops at the top of a fresh sheet. Any problem shows up in the terminal and on an extra printed page.

---

## 7. Run it automatically

```bash
cd ~/dot-matrix-digest
sudo cp deploy/dot-matrix-digest.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now dot-matrix-digest
```

**Check:** the status says `active (running)`, and the log says `morning digest scheduled at 07:00`:

```bash
systemctl status dot-matrix-digest
journalctl -u dot-matrix-digest -n 20
```

Then make sure it survives a power cut. Run `sudo reboot`, wait a couple of minutes, log back in and check the status again.

---

## Everyday use

**Leave the printer on and loaded.** If it's off, out of paper or unplugged at print time, that morning's digest isn't retried. Fix the printer, then print one yourself.

**Print one now** from any phone or computer on your network, by opening or bookmarking:

```
http://digest.local:8080/print
```

There is no password, so anyone on your network can use it. Don't forward port 8080 on your router.

**After changing `config.local.yaml`:** changes to what's printed apply to the next digest. Changes to the print time, alerts or port need `sudo systemctl restart dot-matrix-digest`.

**Turning the Pi off:** run `sudo poweroff` and wait for its light to stop blinking before you unplug it. Pulling the power can damage the SD card.

## Updates

Before each digest, the Pi gets the latest version from GitHub, installs it, restarts itself and prints with the new code. If the new version won't install or load, it goes back to the previous one and prints an error page along with the digest. So pushing to GitHub from your computer is all it takes.

This updates the digest, not the Pi itself. Every month or two, run `sudo apt update && sudo apt full-upgrade -y`, then `sudo reboot`.

To update the digest by hand:

```bash
cd ~/dot-matrix-digest
git pull
venv/bin/pip install -r requirements.txt
sudo systemctl restart dot-matrix-digest
```

## Troubleshooting

Start with the log. It has the details for almost everything:

```bash
journalctl -u dot-matrix-digest -n 100    # the last 100 lines
journalctl -u dot-matrix-digest -f        # live; Ctrl+C to stop
```

| Problem | Fix |
|---------|-----|
| `ssh` can't find `digest.local` | Use the Pi's IP address from your router. If it isn't listed there, redo step 1 and check the Wi-Fi name and password |
| `/dev/usb/lp0` is missing | Check that the printer is on and the cable is in, then unplug it and plug it back in. `lsusb` should list "Seiko Epson"; if it does but the device is missing, run `sudo modprobe usblp` |
| `Permission denied` on the printer | Redo step 4, including logging out and in, then `sudo systemctl restart dot-matrix-digest` |
| Page breaks miss the perforation | Turn the printer off, line a perforation up with the print head, turn it on and print again |
| Paper jam, or a reprint starts mid-page | Clear the jam, turn the printer off for a few seconds to empty its memory, line up the paper and print again |
| Nothing printed this morning | Check that the printer was on, then the log. Open the print link above to print one now |
| Calendar and tasks show a login error | Google login expired. Redo steps 3 and 4 of [Appendix A](#appendix-a-google-login) and copy `token.json` to the Pi. If it happens weekly, see step 2 there |
| News is unfiltered headlines | The API key is missing, wrong or out of credit. Check `config.local.yaml`, the log and the [Anthropic Console](https://platform.claude.com) |
| Self-Update error page about local changes | `config.yaml` or another file was edited on the Pi. Run `git diff` to see what, move settings to `config.local.yaml`, then `git checkout config.yaml` to undo the edit |
| Wrong time on the page | Set `schedule.timezone`. The digest uses that, not the Pi's own timezone |
| The service won't start | Run `cd ~/dot-matrix-digest && venv/bin/python main.py` to see the error directly |

---

## Appendix A: Google login

Do this on your **computer**, because it needs a browser. Skip it if you already have `credentials.json` and `token.json`.

1. In the [Google Cloud Console](https://console.cloud.google.com), create a project and enable the **Google Calendar API** and **Google Tasks API**.
2. Set up the OAuth consent screen as **External**, then set its publishing status to **In production**. While it's in **Testing**, Google ends the login after 7 days. You don't need Google's verification for your own use, but you'll see an "unverified app" warning when you log in.
3. Under **Credentials**, create an **OAuth client ID** of type **Desktop app**. Download the JSON file and save it in the project folder as `credentials.json`. (Skip this if you're only renewing an expired login.)
4. Delete any old `token.json`, then log in:

   ```bash
   cd ~/git/dot-matrix-digest
   rm -f token.json
   venv/bin/python -m auth.google
   ```

   A browser opens. Choose your account and allow access, which is read-only. This creates `token.json`.

A login made while the app was in **Testing** still ends after 7 days, even if you publish the app later. After switching to **In production**, do step 4 again.

## Appendix B: config.local.yaml

Create an API key in the [Anthropic Console](https://platform.claude.com), which is billed separately from a Claude subscription. The digest costs about $2 a month at one a day. Then create `config.local.yaml` in the project folder:

```yaml
ai:
  api_key: "your key"
```

Never put the key in `config.yaml`, because that file is public.
