# Illustrative scenario analysis

The default projection is a synthetic economic model with no cash savings assertion. It does not extrapolate the observed 30-task benchmark. Save a JSON file with overrides and run `python -m intelligence.finance scenarios --scenario assumptions.json`. Unspecified top-level fields retain defaults. Replace a nested fixed or investment object in full. For a complete editable template extract `.result.assumptions` from a forecast.

```json
{"version":"downside-1","start":"2027-01-01","months":36,"volume":"1200","adoption":"0.4","hourly":"32","success":"0.8","realization":"0.5","discount":"0.10"}
```

## Base assumptions

Starting January 2027, 2,000 monthly tasks, 80% eligible, ramp linearly to 70% adoption over six months. Annual growth 4%. Verified success assumption 95%. Labor at $36/hour grows 3% annually. Manual handling takes 18 minutes, oversight one minute, review five minutes on 20% of attempts. Every unsuccessful attempt requires an additional manual pass plus eight correction minutes. Realize 75% of the manual reference value before deducting all human expenses. This conservative convention discounts benefits while charging full fallback effort.

Marginal inference starts at $0.12 per attempt and falls 5% annually. Infrastructure starts at $0.08 per attempt plus $500 monthly, both increasing 2% annually. Other monthly costs remain flat at $100 database/storage, $100 licenses, $700 maintenance, $100 monitoring, $300 security/governance and $200 support. Time-zero costs comprise development $30,000, integration $12,000 and training $3,000.

## Discounting

Volumes are expected counts and may be fractional. Changes compound from the first month using annual factors to the power of elapsed months divided by 12. Use consistently nominal assumptions by default, or specify real rates and real price changes with basis real. The engine does no inflation conversion. Annual reports group successive 12-month blocks, retaining the final partial year.

Economic flows begin with negative investment. End-of-month flows equal realized fractions of reference value less operating expense. Monthly discount = (1 + annual discount)^(1/12) − 1, with 10% annual default. NPV sums discounted flows including time zero. A bounded bisection solves monthly IRR for a single sign change and annualizes by compounding. Multiple changes return multiple_possible. No sign changes yield undefined. Roots beyond search limits are flagged.

Payback is the first month with positive cumulative gross benefits and nonnegative cumulative balance. Discounted payback uses discounted balances. No crossing within the horizon returns null. Later reversals remain visible. The break-even month label identifies the period, with recovery at period end. Operating break-even attempts = fixed monthly expense / positive unit contribution. Round up for whole tasks. Capital recovery is assessed separately by payback.

## Sensitivities

Conservative adoption divides base adoption by three, scales success by 0.8 and halves realization. Aggressive adoption multiplies adoption by 1.4 and adds three percentage points to success and fifteen to realization, capped at one. One-at-a-time trials vary each listed input by ±20% with bounded probabilities. Fixed and initial bundles vary as groups. Rank by absolute NPV, ROI and payback changes, keeping no-payback cases separate. These ranges illustrate assumption sensitivity. They are neither confidence intervals nor predictions of enterprise cash flow.
