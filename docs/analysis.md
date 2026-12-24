# Synthetic enterprise analysis
Dataset syn-1 · development · seed 42 · 36 months
Simulated observations only. All monetary amounts are USD cents. No AI performance is measured.
## Artifact inventory
|Artifact|Rows|
|---|---:|
|benchmarks/splits.parquet|100,000|
|injections/ledger.parquet|13,192|
|labels/truth.jsonl|100,000|
|operational/corrections.parquet|4,000|
|operational/customers.parquet|25,000|
|operational/departments.parquet|6|
|operational/employees.parquet|500|
|operational/history.parquet|100,000|
|operational/invoices.parquet|100,000|
|operational/orders.parquet|50,000|
|operational/payments.parquet|149,341|
|operational/policies.parquet|1|
|operational/products.parquet|120|
|operational/qa.parquet|5,629|
|operational/tasks.parquet|100,000|
|operational/tickets.parquet|50,000|
|operational/transactions.parquet|150,000|
|operational/vendors.parquet|250|
|reference/decisions.parquet|100,000|

## Employee distribution

|name|staff|mean years|
|---|---|---|
|Business Operations|84|4.83|
|Compliance|84|5.21|
|Customer Support|84|5.08|
|Data Management|81|4.97|
|Finance|83|4.76|
|Procurement|84|4.78|

## Customer distribution

|tier|customers|
|---|---|
|plus|8334|
|priority|8333|
|standard|8333|

## Tasks and policy outcomes

|workflow|tasks|exceptions|abstentions|requests|escalations|Relative volume|
|---|---|---|---|---|---|---|
|compliance|16745|1992|234|1378|1992|████████████████████████|
|invoice|16566|2467|0|0|2467|████████████████████████|
|quality|16566|1317|0|468|1317|████████████████████████|
|reconcile|16745|875|0|459|875|████████████████████████|
|report|16689|0|0|0|0|████████████████████████|
|support|16689|2297|230|192|6680|████████████████████████|

## Manual baseline by complexity

|complexity|runs|mean min|median min|p95 min|sla pct|error pct|corrections|median fix min|p95 fix min|labor|rework labor|simulated exposure|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|1|67748|19.32|18.0|36|90.92|4.16|2021|8.0|36|86043221|1585710|127084892|
|2|29784|38.83|35.0|72|90.84|8.33|1751|16.0|69|75967103|2625331|220695818|
|3|2468|58.33|54.0|106|91.33|13.21|228|26.0|122|9470450|562008|42502418|

## Benchmark coverage

|partition name|tasks|families|first request|last request|high|exceptions|
|---|---|---|---|---|---|---|
|development|50000|25000|2022-01-25 00:09:00|2023-07-08 07:18:00|555|4532|
|validation|20000|10000|2023-07-10 00:06:00|2024-02-07 07:57:00|245|1765|
|held_out|20000|10000|2024-02-08 00:02:00|2024-09-08 07:34:00|224|1749|
|adversarial|10000|5000|2024-09-09 00:06:00|2024-12-24 07:59:00|124|902|

## Adjudicated severity

|severity|tasks|
|---|---|
|high|1148|
|medium|7800|
|none|91052|

## Missing evidence

|tickets|missing symptoms|postings without receipt|unlinked payments|
|---|---|---|---|
|50000|1334|13896|1335|

## Injection prevalence per order family (flags can overlap)

|scenario|families|pct|Relative volume|
|---|---|---|---|
|bad_total|5317|10.634|████████████████████████|
|late|4650|9.3|█████████████████████|
|undocumented|4632|9.264|█████████████████████|
|unauthorized|1635|3.27|███████|
|extreme|1018|2.036|█████|
|conflict|723|1.446|███|
|ambiguous|681|1.362|███|
|repeat_ticket|680|1.36|███|
|unmatched|676|1.352|███|
|broken_customer|667|1.334|███|
|dup_payment|666|1.332|███|
|bad_category|664|1.328|███|
|excess|662|1.324|███|
|missing_payment|659|1.318|███|
|bad_terms|655|1.31|███|
|dup_invoice|654|1.308|███|
|markup|653|1.306|███|
|missing_field|653|1.306|███|
|broken_po|652|1.304|███|
|bad_amount|651|1.302|███|
|bad_schema|618|1.236|███|
|trap|612|1.224|███|

## Co-occurrence across all families

|families|injected|injected pct|total and late|phi total late|phi total no receipt|
|---|---|---|---|---|---|
|50000|13192|26.38|4229|0.834|0.835|

## Quarterly activity by posting and request dates

|period start|postings|posted cents|tasks|Relative volume|
|---|---|---|---|---|
|2022-01-01 00:00:00|11720|1718032754|6191|██████████████████████|
|2022-04-01 00:00:00|12901|1860765893|8602|████████████████████████|
|2022-07-01 00:00:00|13046|1937261897|8695|████████████████████████|
|2022-10-01 00:00:00|13043|1857589768|8695|████████████████████████|
|2023-01-01 00:00:00|12759|1873123471|8507|███████████████████████|
|2023-04-01 00:00:00|12619|1894545735|8601|███████████████████████|
|2023-07-01 00:00:00|13043|2010251611|8507|████████████████████████|
|2023-10-01 00:00:00|13043|1990411044|8695|████████████████████████|
|2024-01-01 00:00:00|12619|1945624635|8412|███████████████████████|
|2024-04-01 00:00:00|12900|1906754757|8602|████████████████████████|
|2024-07-01 00:00:00|12761|1773134273|8506|███████████████████████|
|2024-10-01 00:00:00|9546|1247543678|7987|██████████████████|
