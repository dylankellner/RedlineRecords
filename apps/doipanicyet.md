[Redline Records Studio](../README.md) / Travel and outdoors

# Do I Panic Yet?

**A speedometer for the news. Is it time to panic yet?**

Available now · Web browser (phone and desktop) · Free

[Website](https://doipanicyet.com)

A one-page site with a needle that tells you, plainly, whether it's time to panic where you live. It reads the news and official alerts, scores what's going on, and gives a verdict on a six-step scale, from "All clear" through "Get prepared (buy some water)" and "Withdraw some cash" up to "Panic (sensibly)". Your location is picked up automatically, or you can choose another.

> Scores are automated and keyword-based, so they can be wrong or late. For anything urgent, follow your local emergency services and official warnings.

## Features

- Speedometer needle with six levels: All clear, Keep an eye out, Get prepared, Get ready, Stockpile, Panic
- Each place shows a verdict, a short "what's going on", the key signals with their sources, and a practical checklist
- Defaults to your location, or pick any supported place manually
- Refreshes every 30 minutes from more than 150 news and official feeds, including weather, earthquake, health, cyber and central bank sources
- "What's going on" quotes the newest relevant article and says how old it is
- A big call needs agreement: a high level needs several independent sources or an official one, so a single loud headline doesn't set off the alarm
- Rule-based scoring, no AI guesswork, and every signal links back to where it came from
- No account, no ads, no tracking
- A private admin page lets me override a verdict if something happens, and remove posts that aren't relevant

## How it works

1. **Collect.** Every 30 minutes a script reads more than 150 feeds: national news outlets, government and emergency agencies, weather and earthquake services, health bodies, central banks and cyber security sources.
2. **Understand.** Each headline is matched against a large keyword lexicon (cyber, conflict, economy, supply, health, weather and disasters, unrest, infrastructure), with words that raise or lower the seriousness, in several languages.
3. **Group.** Stories about the same event are clustered, and outlets owned by the same publisher count once, so ten copies of one wire story are not ten sources.
4. **Score.** The more independent sources agree, the higher the weight. Local stories count more than far-away ones, official alerts count more than commentary, and a story fades as it is resolved or gets old. The result is a score out of 100, split into six equal levels.
5. **Guardrails.** Nothing above level 4 without 3 or more independent sources or an official alert, and the level can only rise one step per run.
6. **Publish.** A static page reads the result and moves the needle.

### Places covered

Global, Australia, United States, United Kingdom, Canada, Germany, Japan and New Zealand.

### Built with

A static HTML, CSS and JavaScript page (no frameworks, no tracking) and a PHP script on ordinary cPanel hosting, run by a cron job. It uses no AI service and no API keys, so it costs nothing to run beyond hosting and the domain.

## Screenshots

<p align="center"><a href="../screenshots/doipanicyet/01-needle.jpg"><img src="../screenshots/doipanicyet/01-needle.jpg" width="31%" alt="Do I Panic Yet?: needle"></a> <a href="../screenshots/doipanicyet/02-signals.jpg"><img src="../screenshots/doipanicyet/02-signals.jpg" width="31%" alt="Do I Panic Yet?: signals"></a> <a href="../screenshots/doipanicyet/03-scale.jpg"><img src="../screenshots/doipanicyet/03-scale.jpg" width="31%" alt="Do I Panic Yet?: scale"></a></p>

<details>
<summary>Media kit and social copy</summary>

**Tagline:** A speedometer for the news. Is it time to panic yet?

**Short description:** A free one-page site that reads the news and official alerts and tells you, with a needle, whether it's time to buy some water or panic sensibly.

**Who it's for:** Anyone who's tired of doomscrolling and just wants a straight answer: is something actually going on near me, and do I need to do anything about it?

**Social posts:**

1. A speedometer for the news. It says whether it's time to panic yet, and what to buy if it is.
2. Level 3 means buy some water. Level 6 means panic, sensibly. Free, no sign-up.
3. It only raises the alarm when several independent sources agree, so one scary headline doesn't move the needle.

**Hashtags:** #news #preparedness #freeapps #webapp #buildinpublic

</details>

---

[All projects](../README.md) · Next project: [Floopler](floopler.md)
