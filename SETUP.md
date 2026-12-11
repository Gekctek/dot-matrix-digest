# Raspberry Pi Setup Guide

## Prerequisites

- Raspberry Pi (any model with USB)
- Raspberry Pi OS Lite (64-bit recommended)
- Epson LX-350 connected via USB
- Google Cloud project with Calendar API + Tasks API enabled
- `credentials.json` downloaded from Google Cloud Console

---

## 1. Flash & First Boot

Use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) to flash Raspberry Pi OS Lite.

Before writing, click the gear icon and configure:
- Hostname: `digest`
- Enable SSH: yes
- Username: `pi`
- Set your password
- Configure WiFi (SSID + password)

Boot the Pi, wait ~60 seconds, then SSH in from your desktop:

```bash
ssh pi@digest.local
```

---

## 2. System Dependencies

```bash
sudo apt update && sudo apt install -y git python3-pip python3-venv
```

---

## 3. Clone & Install

```bash
git clone https://github.com/YOUR_USERNAME/dot-matrix-digest.git ~/dot-matrix-digest
cd ~/dot-matrix-digest
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

---

## 4. Printer Permissions

```bash
sudo usermod -a -G lp pi
```

Log out and back in for the group change to take effect:

```bash
exit
ssh pi@digest.local
```

Verify the printer is visible:

```bash
ls /dev/usb/lp0
```

> If it shows `/dev/lp0` instead (parallel), update `printer.device` in `config.yaml` accordingly.

---

## 5. Google OAuth Credentials

Do this on your **desktop**, not the Pi.

### 5a. Create credentials in Google Cloud Console

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project (or use existing)
3. Enable **Google Calendar API** and **Google Tasks API**
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client ID**
5. Application type: **Desktop app**
6. Download the JSON and save it as `credentials.json`

### 5b. Authorize on your desktop

```bash
# on your desktop — install the google libraries if needed:
pip install google-auth-oauthlib google-api-python-client

# run the auth flow (opens a browser):
cd ~/git/dot-matrix-digest
python -m auth.google   # run from the project folder
```

This saves `token.json` locally.

### 5c. Copy both files to the Pi

```bash
scp credentials.json token.json pi@digest.local:~/dot-matrix-digest/
```

---

## 6. Configure

```bash
nano ~/dot-matrix-digest/config.yaml
```

Minimum required settings to update:

| Key | Example | Notes |
|-----|---------|-------|
| `printer.device` | `/dev/usb/lp0` | Check step 4 |
| `weather.location` | `Buffalo, NY` | City name or lat,lon |
| `schedule.morning_time` | `07:00` | 24hr format |
| `schedule.timezone` | `America/New_York` | [TZ list](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones) |
| `weather.api_key` | `abc123` | Optional — leave blank to use wttr.in |
| `markets.watchlist` | see config | Add/remove tickers |
| `ai.api_key` | `sk-ant-...` | Optional — Anthropic key for AI features |

---

## 7. Test Print

```bash
cd ~/dot-matrix-digest && venv/bin/python digest.py
```

If there are errors they will print on the page. Check `journalctl` for details:

```bash
journalctl -u dot-matrix-digest -f
```

---

## 8. Install as a Service

```bash
sudo cp deploy/dot-matrix-digest.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now dot-matrix-digest
```

Check it is running:

```bash
sudo systemctl status dot-matrix-digest
```

View live logs:

```bash
journalctl -u dot-matrix-digest -f
```

---

## 9. Retrigger a Print

From any device on the same network, open a browser or run:

```bash
curl http://digest.local:8080/print
```

Or bookmark `http://digest.local:8080/print` on your phone.

If already printing it returns `429 — Already printing, please wait.`

---

## 10. Updating

Updates are pulled automatically every morning before the digest prints.

To force an immediate update manually:

```bash
cd ~/dot-matrix-digest
git pull
venv/bin/pip install -r requirements.txt
sudo systemctl restart dot-matrix-digest
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Permission denied` on printer | Re-run step 4, make sure you logged out and back in |
| Google token expired | Re-run `python -m auth.google` on desktop, re-scp `token.json` |
| Service not starting | `journalctl -u dot-matrix-digest -n 50` |
| Wrong time on print | Set `schedule.timezone` in `config.yaml` (the digest uses it, not the system clock's zone) |
| Pi can't find printer | Unplug/replug USB, run `dmesg | grep usb` to confirm it's detected |
