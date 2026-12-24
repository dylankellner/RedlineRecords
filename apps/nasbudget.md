[Redline Records Studio](../README.md) / Cyber security and self-hosting

# NASbudget

**Your household budget, on your own NAS or computer.**

Available now · Home NAS running ZimaOS or CasaOS (amd64 and arm64), or offline on Windows, Mac and Linux · Free and open source (MIT)

[Download nasbudget-1.2.0.zip](https://github.com/dylankellner/RedlineRecords/releases/download/nasbudget-v1.2.0/nasbudget-1.2.0.zip) · [Release notes and checksum](https://github.com/dylankellner/RedlineRecords/releases/tag/nasbudget-v1.2.0) · [Offline app for Windows, Mac and Linux](https://github.com/dylankellner/RedlineRecords/releases/tag/nasbudget-desktop-v1.2.0)

A household budget that lives on your NAS instead of someone else's cloud. Put in your pay, bills, savings goals, loans, credit cards, investments and super, and NASbudget shows what's left over each week, fortnight, month or year, and where you're heading. Everyone in the house opens the same budget on their phone, and a change on one phone appears on the others within seconds.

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
- Live sync between every phone and computer, and add-to-home-screen like an app
- Daily backups kept for 30 days, plus Download backup
- A made-up example household to try it with
- No account, no subscription, no cloud. Your figures never leave your NAS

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

**Tagline:** Your household budget, on your own NAS.

**Short description:** A free, self-hosted budget for couples and families. Pay, bills, savings, loans, credit cards, investments and super in one place, synced live between your phones, and stored only on your NAS.

**Who it's for:** Couples and families who want one shared budget without handing their finances to a cloud app, especially Australians with a home loan and super.

**Social posts:**

1. Our budget lives on our NAS now. Both phones, live sync, no subscription, no cloud.
2. Slide the extra-repayments bar and watch the loan payoff date move. Free and self-hosted.
3. Loans, cards, shares and crypto next to the weekly bills, so you can see what you own and owe in one place.
4. Drop in a bank statement and it finds the subscriptions you forgot. The file never leaves your device.
5. It works out how much to move into each account every Friday so the bills are always covered.

**Hashtags:** #budget #personalfinance #selfhosted #homelab #zimaos #opensource

</details>

---

[All projects](../README.md) · Next project: [Thistlecrown](thistlecrown.md)
