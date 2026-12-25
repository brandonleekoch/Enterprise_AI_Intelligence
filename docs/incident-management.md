# Incident management and operational controls

The register starts with eleven hypothetical risks and suggested mitigations. Each risk key identifies its supporting record. Observed alerts and explicit incidents are separate entries. High-risk departments are selected by the policy high list. Compliance, leakage and unauthorized access incidents are always critical. Other incident severities depend on the affected role. Likelihood basis records hypothetical versus observed evidence only. There are no calibrated probabilities.

Use the gov shell helper in [the walkthrough](governance.md). Set EVIDENCE to a synthetic evaluation or event UUID after inspecting it. The incident interface records the administrator's attribution. It does not independently prove the reported cause.

```bash
gov incident --actor steward --agent compliance --stage compliance --id "$EVIDENCE"
gov lifecycle --actor root --agent compliance --stage suspended
```

Set INCIDENT to the returned incident UUID. The default assignee is steward. The trusted Python advance method can assign another known actor. Assignment does not change permissions.

```bash
for stage in assigned investigating escalated mitigated resolve; do
  gov advance --actor steward --id "$INCIDENT" --stage "$stage"
done
```

Investigate affected records, policy versions, handoffs, review bindings and tool outcomes. Escalation is optional between investigating and mitigated. The final resolve command returns a request UUID. After an independent mitigation check set KEY to that UUID.

```bash
gov review --actor checker --id "$KEY" --choice approve --reason mitigation_verified
gov advance --actor steward --id "$INCIDENT" --stage post_review
gov lifecycle --actor steward --agent compliance --stage reactivate
```

Reactivation issues another request. An independent approval returns the role to testing. Rejection leaves the restriction in place. Resolving an incident does not clear a critical evaluation, authorize financial transactions or change any model.

## Revocation and recovery

Suspension and policy changes invalidate pending work installation-wide. They stop new admissions and block the next governed operation of an in-flight task. A call already authorized may finish. The service preserves completed effects. A revoked tool boundary records a denial and a non-retryable authorization failure when the runtime has started. A stopped graph may have an uncertain journal entry. Preserve the journal, grants and trace IDs, verify the last confirmed effect and initiate a fresh scoped request only after reconciliation. There is no automatic replay of consumed grants.

Use a new policy version with workflows false for a graph freeze. Use enabled, blocked_tools, index_allowlist, requests, retries and high to narrow capabilities or require extra oversight. Human review cannot expand hard limits. Administrative actions are always explicit.
