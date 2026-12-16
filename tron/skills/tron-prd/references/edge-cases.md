# Unhappy paths to walk through
Pick what applies. For each: what happens, what the person sees, who finds out, how it is undone.

**Values:** zero, empty, missing config, the maximum, one above it, negative, rounding (which way, who keeps the difference), mixed currencies or units, non-Latin digits, very long text.
**Time:** starts in the past, ends before it starts, overlaps another, changes mid-campaign, the cached or stale value, daily jobs that have not run, time zones, month ends, other calendars, holidays.
**Order life cycle:** price changes between cart and payment, partial cancel, return after settlement, refund in another payment method, split shipment, an order placed under the old rule and settled under the new one.
**Money:** who pays, who is paid and when, fee base, tax and invoice, voucher and promotion stacking, negative margin, a balance below zero, reports that must add up to the ledger.
**Payment methods:** cash, each credit product, wallet, mixed payment, a provider that is down or changes its fee.
**People:** new user, suspended user, each user type, several users on one account, roles with partial access, API and Excel users who never see the screen, the support agent who must explain it.
**Catalogue:** one supplier, many suppliers on one product, an item with no brand or category, a category moved to another parent, items priced by a formula.
**Promotions and ranking:** already in a promotion, locked price, the winner changes, list price equal to selling price.
**Volume and concurrency:** bulk edit of thousands, two edits at once, a job that fails half way, retry that applies twice, rate limits.
**Change itself:** existing data under the new rule, half rolled out, one group in the experiment and the other not but competing in the same list, rollback after people relied on it.
**Abuse:** raising the price first, splitting accounts, cycling on and off, fake orders, an employee granting favours.
**Understanding:** what the user thinks happened, which number they will compare it with, the ticket they will open.
**Absence:** what we will not notice. Name the metric or alert that would show it.
