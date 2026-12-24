# Task-bound read tools · v1

The trusted host loads a sealed syn-1 development export into a private in-memory DuckDB connection and disables external access. The CLI selects tasks in UUID order. Host.bind requires exactly one task with the requested workflow and OPS-1 version and retains the family key privately. Agents receive a bundle of bounded results. No model chooses SQL, file paths, parameters or tools.

Each read receives a Query containing only task_id (UUID) and workflow (closed enumeration). Extra fields fail validation. The registry checks equality to its bound task, selects a fixed column projection and binds values through SQL parameters. Each response is Records with at most 32 Record items. Each item includes ref, fields and an Evidence digest of the projected fields. The column contracts in host.py enforce integer amounts and keys, timestamps, Boolean receipts and text values. Dirty quality fields are intentionally observable for diagnosis.

|Tool|Allowed workflows|Scope and projection|
|---|---|---|
|policies|All|OPS-1 thresholds and version|
|orders|invoice|Current order, supplier, quantity, price and terms|
|invoices|invoice, reconcile|Family bills, with only ID and total for settlement|
|payments|reconcile|Payment, invoice and bank references, paid and adjusted cents|
|transactions|reconcile, compliance|Journal amounts with link keys for reconciliation or signoff and receipt fields for compliance|
|tickets|support, quality|Intake category, symptom and recurrence references. Only support receives body and response times. Only quality receives customer ID.|
|customers|quality|Existence lookup on the current ticket's customer|
|history|report|Prior manual completion timestamps and handling minutes|
|qa|report|Reviewed history keys|
|corrections|report|History keys and correction minutes|

Unknown, disallowed or out-of-context calls record denied. Invalid tool response shapes record failed. Successful calls include empty results when evidence is absent. Raw parameters are replaced by a digest. The registry has no write methods. The trusted application owns its SQL connection. Python object visibility is not a security sandbox.
