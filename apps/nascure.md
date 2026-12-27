[Redline Records Studio](../README.md) / Cyber security and self-hosting

# NAScure

**Home network security that runs on your NAS or Windows PC.**

Available now · Home NAS running ZimaOS or CasaOS (amd64 and arm64), or Windows 10 and 11 · Free and open source (MIT)

[Download for Windows](https://github.com/dylankellner/RedlineRecords/releases/download/nascure-v1.1.0/NAScure-Windows-Setup.exe) · [Download for a NAS](https://github.com/dylankellner/RedlineRecords/releases/download/nascure-v1.1.0/nascure-1.1.0.zip) · [Release notes and checksums](https://github.com/dylankellner/RedlineRecords/releases/tag/nascure-v1.1.0)

NAScure keeps watch over your home network from your NAS, or from a Windows PC if you don't have one. It finds every device that joins, checks each one for weak spots, watches for leaked family passwords and for attacks on the companies you use, looks for signs of intrusion, and sends alerts to your phone. **Simple** mode says what to do next in plain words, for people without an IT background. **Expert** mode shows every port, software version and known flaw.

> NAScure only looks: scans are read-only, and it never tries passwords or attacks anything. No tool can prove a network is clean. Treat its intrusion estimate as a guide, not a measurement.

## New in 1.1

- **NAScure for Windows:** a normal Windows app, no NAS needed. It sits by the clock, shows Windows notifications and can start with Windows
- **This PC** checks the firewall, antivirus, updates, Windows version, Remote Desktop and permission prompts
- **Home only:** it looks around a network only after you've said it's home. Anywhere else, it waits

The Windows app is new: its tests pass on a Mac, but it hasn't been tried on a real Windows PC yet. Please [report any problems](https://github.com/dylankellner/RedlineRecords/issues).

## Features

- **Devices:** finds every device every few minutes, works out what it is, and flags newcomers
- **Risks:** checks each device's open services (Telnet, Android debugging, open cameras, unencrypted sign-in pages and more) and matches software against known flaws (NVD), flaws being exploited now (CISA KEV) and exploit likelihood (EPSS)
- **Family:** where each person's email addresses appear in data breaches, what leaked and what to do, plus a password checker that never sends the password anywhere
- **Threats:** watches the banks, telcos, energy companies and others you use for breaches, ransomware, scams using their name and outages
- **Intrusion watch:** decoy tripwire services, plus traffic insight from Pi-hole. Using AI apps like ChatGPT, Claude or Gemini is normal and never counts against you; AI agents probing your network do
- **Router:** reads TP-Link Deco and Archer, Netgear and Orbi, ASUS, UniFi, MikroTik, FRITZ!Box, Google/Nest Wifi and OpenWrt
- **Sign-ins (NAS version):** every SSH, admin and app sign-in to the NAS, and where it came from
- **One-tap fixes** for the NAS itself: update ZimaOS, lock SSH down to keys only, switch a risky service off. Each can be undone
- **Phone alerts** via ntfy, Discord, Slack, Telegram or any webhook, with quiet hours and a weekly check-up
- A score that explains itself, a printable report, exports, and searchable logs where anything can be dismissed with Undo
- No account, no cloud, no tracking. Passwords and the family list are encrypted on your NAS or PC

## Install on Windows

1. Download [NAScure-Windows-Setup.exe](https://github.com/dylankellner/RedlineRecords/releases/download/nascure-v1.1.0/NAScure-Windows-Setup.exe) (Windows 10 or 11, 64-bit) and open it. It installs for you only, without an administrator.
2. The app isn't signed with a paid certificate, so Windows may say it "protected your PC". Compare the file with its published SHA-256 first, then choose **More info › Run anyway**. Some antivirus apps are also wary of any program that looks around a network.
3. Say yes when NAScure asks if this is your home network.

It can only watch while the PC is on and awake. A NAS is on all the time, so it notices more.

## Install on a NAS

On a computer at home, open Terminal (Mac) or PowerShell (Windows), sign in to your NAS, and run:

```
ssh your-user@your-nas-address
curl -fLO https://github.com/dylankellner/RedlineRecords/releases/download/nascure-v1.1.0/nascure-1.1.0.zip
unzip nascure-1.1.0.zip
cd nascure-1.1.0
sudo bash install.sh
```

Open the address it prints, enter the setup code it shows, and choose a passcode. The zip includes a step-by-step **TUTORIAL.md**, the README (options, updating, removing, privacy) and SECURITY.md.

## Screenshots

<p align="center"><a href="../screenshots/nascure/12-windows-overview.jpg"><img src="../screenshots/nascure/12-windows-overview.jpg" width="48%" alt="NAScure: Overview on Windows"></a> <a href="../screenshots/nascure/13-windows-this-pc.jpg"><img src="../screenshots/nascure/13-windows-this-pc.jpg" width="48%" alt="NAScure: The This PC check on Windows"></a></p>

<p align="center"><a href="../screenshots/nascure/01-overview.jpg"><img src="../screenshots/nascure/01-overview.jpg" width="23%" alt="NAScure: Overview"></a> <a href="../screenshots/nascure/02-devices.jpg"><img src="../screenshots/nascure/02-devices.jpg" width="23%" alt="NAScure: Devices"></a> <a href="../screenshots/nascure/04-device.jpg"><img src="../screenshots/nascure/04-device.jpg" width="23%" alt="NAScure: A device and its risks"></a> <a href="../screenshots/nascure/05-family.jpg"><img src="../screenshots/nascure/05-family.jpg" width="23%" alt="NAScure: Family breaches"></a></p>

<p align="center"><a href="../screenshots/nascure/06-threats.jpg"><img src="../screenshots/nascure/06-threats.jpg" width="23%" alt="NAScure: Threats to companies you use"></a> <a href="../screenshots/nascure/07-network.jpg"><img src="../screenshots/nascure/07-network.jpg" width="23%" alt="NAScure: Intrusion watch"></a> <a href="../screenshots/nascure/08-logs.jpg"><img src="../screenshots/nascure/08-logs.jpg" width="23%" alt="NAScure: Logs"></a> <a href="../screenshots/nascure/09-score.jpg"><img src="../screenshots/nascure/09-score.jpg" width="23%" alt="NAScure: Why the score"></a></p>

<p align="center"><a href="../screenshots/nascure/10-setup.jpg"><img src="../screenshots/nascure/10-setup.jpg" width="31%" alt="NAScure: First run setup"></a></p>

<p align="center"><a href="../screenshots/nascure/11-desktop-expert.jpg"><img src="../screenshots/nascure/11-desktop-expert.jpg" width="100%" alt="NAScure: Expert mode on a computer"></a></p>

Screenshots use a made-up household and network.

<details>
<summary>Media kit and social copy</summary>

**Tagline:** Home network security that runs on your NAS or Windows PC.

**Short description:** A free, self-hosted security watch for your home network. Finds every device, checks them for weak spots, watches for leaked family passwords and attacks on the companies you use, and alerts your phone.

**Who it's for:** Households with a ZimaOS or CasaOS NAS, or a Windows PC, who worry about cyber security but aren't IT people, and the IT person in the family who wants the full detail.

**Social posts:**

1. My NAS now tells me when a new device joins the Wi-Fi, and whether the back door camera is streaming to anyone who asks. Free and self-hosted.
2. One screen: every device at home, what's risky on it, and exactly how to fix it. Read-only, no cloud, no account.
3. It flags AI agents probing your network, but never counts using ChatGPT or Claude against you.

**Hashtags:** #cybersecurity #homelab #selfhosted #zimaos #casaos #opensource

</details>

---

[All projects](../README.md) · Next project: [NASbudget](nasbudget.md)
