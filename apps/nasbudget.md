[Redline Records Studio](../README.md) / Cyber security and self-hosting

# NASbudget

**See what’s left after bills, loans and savings.**

Available now · Web, desktop and home NAS · Free · Open-source downloads (MIT)

[**Open NASbudget**](https://nasbudget.com/) · [Try the demo](https://nasbudget.com/demo) · [NAS download](https://github.com/dylankellner/RedlineRecords/releases/download/nasbudget-v1.2.0/nasbudget-1.2.0.zip) · [Release notes and checksum](https://github.com/dylankellner/RedlineRecords/releases/tag/nasbudget-v1.2.0) · [Desktop download](https://github.com/dylankellner/RedlineRecords/releases/tag/nasbudget-desktop-v1.2.0)

Bring pay, bills, savings, loans, credit cards, investments and super together in one household budget. See what’s left each week, fortnight, month or year. Choose [how to run it](https://nasbudget.com/#start) and move between versions with a backup file.

> Take-home pay is worked out with Australian tax rates. Elsewhere, enter take-home pay from your payslip and the rest works the same. It's a planning tool, not financial advice.

## New in 1.2

- **Check a bank statement** to see where the money went, what's gone up, and which bills your budget is missing. The file is read on your device, and its transactions are never saved or sent
- **Try a what-if:** a pay cut, a rate rise, a new cost or extra off the loan, without touching your real budget
- **Where it goes** pictures your pay flowing into each account
- **Worth knowing** points out things like an account that will run short

## Features

- **Home:** what's left over after spending, loans, cards, savings and investing, what changes next, and what you own and owe
- **Bank statement check:** opens CSV, OFX and QIF files. Shows spending by group, price rises, possible double charges, fees and subscriptions, and adds missing bills in one tap
- **What if:** sliders for pay, spending, interest rates and extra repayments
- **Pay:** take-home from salary or salary from take-home (Australian 2026–27 rates, Medicare levy, low income tax offset), voluntary super and future pay rises
- **Spending:** bills grouped by the account they come out of, with providers, and the Friday transfer each account needs
- **Savings:** short-term goals, long-term goals and a safety net, with projections
- **Loans:** home, personal, car or other. Payoff date, interest still to pay, an extra-repayments slider, one-off payments, and an offset for home loans
- **Credit cards:** when the balance will be gone and what the interest costs, paying in full, a set amount or the minimum. Intro rates, yearly fees and due dates too. No card numbers
- **Investments:** units and price, or a total value, with gains, the split by type and a projection. You enter the prices; nothing is looked up online
- **Super:** projected to retirement, with the before-tax contribution cap
- Week, fortnight, month and year views of every figure
- **Web** · Create an account at [nasbudget.com](https://nasbudget.com/) to keep a hosted budget in sync across your devices.
- **Offline desktop** · Keep your budget in a file on one Windows, Mac or Linux computer. The app keeps backups for the last 30 days of use and works without an account or internet access.
- **Home NAS** · Run NASbudget on ZimaOS or CasaOS (amd64 or arm64). Devices on your home network share the budget stored on your NAS.
- [Explore a sample household](https://nasbudget.com/demo) before entering your own figures.

## Install on a NAS

On a computer at home, open Terminal (Mac) or PowerShell (Windows), sign in to your NAS, and run:

```
ssh your-user@your-nas-address
curl -fLO https://github.com/dylankellner/RedlineRecords/releases/download/nasbudget-v1.2.0/nasbudget-1.2.0.zip
unzip nasbudget-1.2.0.zip
cd nasbudget-1.2.0
sudo bash install.sh
```

Open the address it prints, enter the setup code it shows, and choose a passcode for the household. Already have it? Run the same lines: your budget and passcode are kept. The zip includes a step-by-step **TUTORIAL.md**, the README (backups, updating, removing, using it away from home) and SECURITY.md.

## Screenshots

<p align="center"><a href="../screenshots/nasbudget/13-statement.jpg"><img src="../screenshots/nasbudget/13-statement.jpg" width="31%" alt="NASbudget: Bank statement check"></a> <a href="../screenshots/nasbudget/11-whatif.jpg"><img src="../screenshots/nasbudget/11-whatif.jpg" width="31%" alt="NASbudget: What if"></a> <a href="../screenshots/nasbudget/12-flow.jpg"><img src="../screenshots/nasbudget/12-flow.jpg" width="31%" alt="NASbudget: Where it goes"></a></p>

<p align="center"><a href="../screenshots/nasbudget/01-home.jpg"><img src="../screenshots/nasbudget/01-home.jpg" width="31%" alt="NASbudget: Home"></a> <a href="../screenshots/nasbudget/05-loan.jpg"><img src="../screenshots/nasbudget/05-loan.jpg" width="31%" alt="NASbudget: Loans"></a> <a href="../screenshots/nasbudget/09-cards.jpg"><img src="../screenshots/nasbudget/09-cards.jpg" width="31%" alt="NASbudget: Credit cards"></a></p>

<p align="center"><a href="../screenshots/nasbudget/10-invest.jpg"><img src="../screenshots/nasbudget/10-invest.jpg" width="31%" alt="NASbudget: Investments"></a> <a href="../screenshots/nasbudget/03-spending.jpg"><img src="../screenshots/nasbudget/03-spending.jpg" width="31%" alt="NASbudget: Spending"></a> <a href="../screenshots/nasbudget/04-savings.jpg"><img src="../screenshots/nasbudget/04-savings.jpg" width="31%" alt="NASbudget: Savings"></a></p>

<p align="center"><a href="../screenshots/nasbudget/02-pay.jpg"><img src="../screenshots/nasbudget/02-pay.jpg" width="31%" alt="NASbudget: Pay"></a> <a href="../screenshots/nasbudget/06-super.jpg"><img src="../screenshots/nasbudget/06-super.jpg" width="31%" alt="NASbudget: Super"></a> <a href="../screenshots/nasbudget/07-setup.jpg"><img src="../screenshots/nasbudget/07-setup.jpg" width="31%" alt="NASbudget: First run setup"></a></p>

<p align="center"><a href="../screenshots/nasbudget/08-desktop.jpg"><img src="../screenshots/nasbudget/08-desktop.jpg" width="100%" alt="NASbudget: on a computer"></a></p>

Screenshots use a made-up household.

<details>
<summary>Media kit and social copy</summary>

**Tagline:** See what’s left after bills, loans and savings.

**Short description:** NASbudget is a free household budget planner for pay, bills, savings, loans, credit cards, investments and super. Use it at [nasbudget.com](https://nasbudget.com/), offline on your computer or on your own NAS.

**Who it's for:** Individuals, couples and families who want to plan their household spending, especially Australians managing a home loan and super.

**Social posts:**

1. NASbudget is live at https://nasbudget.com/. Try the example household, then choose the web app, an offline download or your own NAS.
2. What would an extra $50 a fortnight do to your loan payoff date? Move the slider in the NASbudget demo to find out.
3. Loans, cards, shares and crypto next to the weekly bills, so you can see what you own and owe in one place.
4. Drop in a bank statement and it finds the subscriptions you forgot. The file never leaves your device.
5. It works out how much to move into each account every Friday so the bills are always covered.

**Hashtags:** #budget #personalfinance #selfhosted #homelab #zimaos #opensource

</details>

---

[All projects](../README.md) · Next project: [Thistlecrown](thistlecrown.md)
