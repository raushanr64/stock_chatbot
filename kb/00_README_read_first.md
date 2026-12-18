# Stockology Knowledge Base (demo) - READ FIRST

Collected: 2026-12-18 from https://stockologysecurities.com/ (public pages only).
These are structured notes, not copies of the pages. Before the real launch, the company must verify every file.

## Contradictions / gaps found on the website (company must confirm)
1. SEBI registration number: INZ000326233 appears on most pages, but the grievance page header shows INZ000311237. Confirm the correct one.
2. Working hours differ by page:
   - Footer / most pages: Mon-Fri 8:30 am-7:00 pm, Sat 10:00 am-5:00 pm
   - Contact page (section): Mon-Sat 9:00 AM-6:00 PM
   - Grievance page: Mon-Fri 9-6, Sat 11-6 (web) or 10-5 (PDF)
   - Inactive account policy: Mon-Fri 10:00 AM-5:00 PM
   Decide ONE official set of hours for the bot.
3. Inactive account threshold: "24 consecutive months" vs "12 months or more" in the same policy; account closure page says "Dormant after 12 months".
4. Fund Transfer page: beneficiary name says "USCNB A/C" but IFSC is an HDFC code. Confirm bank details before the bot ever shares them.
5. The website metadata (og:url) points to stockology.in while the canonical is stockologysecurities.com.
6. Withdrawal process, withdrawal charges/timing, and transfer limits are NOT on the site (App page lists these as FAQ questions with no answers).
7. Brokerage rates: site says "zero brokerage" (stocks, MFs, IPOs) and "lowest brokerage" but gives no rate/flat fee. Need official charge sheet.
8. Documents needed to open an account are not listed on the site.
9. Partner (sub-broker) fees, deposit and revenue share percentages are not listed.
10. Mutual fund details are barely on the site (only metadata mentions).

## Decisions needed
- Should the bot show personal mobile numbers of officers (escalation matrix) or only the general helpline/emails? Default in this KB: both are listed in file 02, mark for company decision.
- IPO listings (file 04) change daily: do NOT index the IPO list into the permanent KB; fetch live or leave out.

## Files
01 company_about | 02 contact_escalation | 03 fund_transfer | 04 ipo | 05 app_and_account
06 account_closure_dormancy | 07 fraud_protection | 08 grievance_policy | 09 partner_program
10 downloads_policies | 11 calculator_charges | 12 support_faq_TEMPLATE (to be filled by support team)
