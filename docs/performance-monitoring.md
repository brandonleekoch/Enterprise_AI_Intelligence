# Monitoring and investigation

Use `--policy policy.json` with any command. Example weekly review configuration follows.

```json
{"version":"monitor-1","clock":"event","period":"week","minimum":12,"baseline":7,"window":2,"persistence":2,"cooldown":5,"confidence":0.95,"alpha":0.3,"sigma":3,"rate_change":0.05,"latency_change":50,"score_change":5,"mix_change":0.2,"mad":3.5,"iqr":1.5}
```

Default daily periods use actual execution start. Choose week or month for longer series. The processed clock tracks reviewer activity. Historical task creation dates never stand in for execution. Keep one observation per task per period. Missing periods interrupt rolling calculations. Review volumes, independent component counts and the share with complexity above one before interpreting movement. Repeated cases across periods and changing task mix limit inference. Stratify or repeat under matched conditions.

Review period means, rolling averages and error rates, rolling volatility and EWMA (30% current weight). The descriptive least-squares slope uses contiguous observations. A candidate split minimizes within-segment squared deviations with at least a baseline window per side and a large reduction in residual variation. This exploratory single shift screen can react to gradual drift or seasonality.

Freeze the initial seven supported periods. Compare equal-weight means of successive nonoverlapping two-period windows to the baseline mean and three population standard deviations. Require practical movement as well, including when baseline variance vanishes. Require two persistent windows and five periods of cooldown. Monitor falling accuracy, completion, compliance, grounding and score, rising failure, critical rate and latency, and shifts either way in abstention, escalation accuracy, complexity mix and score dispersion. Thresholds are illustrative. Confidence controls inference in comparisons. Serially dependent chart signals carry no independent p-value.

For isolated outliers require both absolute robust deviation (0.67449 times distance to median divided by MAD) above 3.5 and a breach of 1.5 IQR fences. Check contemporaneous peers when sufficiently populated. Skip unstable zero-scale baselines. Examine workload shifts and host contention before interpreting a latency spike. Sparse data can hide anomalies and repeated screens increase false alarms.

## Operational risk

Critical gates bypass sample, persistence and cooldown requirements. Inspect linked source IDs even when trends are unavailable. Rank affected role and complexity segments by (affected count + 3 × gated count + linked affected count) / exposed records. This heuristic emphasizes observed propagation to parent gates. It estimates no financial impact. Sparse rankings are unstable. Pareto shares use one primary category per affected record. Review recurring reasons, handoff failures, latency tails and synthetic manual corrections separately. Linked records identify investigation paths without proving causation or AI-induced rework. No signal modifies agent behavior.
