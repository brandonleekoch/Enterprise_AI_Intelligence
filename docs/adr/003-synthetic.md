# 003 · Versioned offline enterprise data (accepted)

The scale target includes one million posting rows. Use DuckDB vectorized SQL and compressed Parquet with 32,768-row groups. A single thread and explicit sorting stabilize output. The engine memory setting is 1 GB, not a limit on process RSS. The generator materializes intermediate tables in a local connection and can spill to disk. Python streams label rows in batches of 2,048 to JSON Lines so nullable structured decisions remain directly inspectable. Zstandard Parquet preserves typed operational records and supports selective local queries.

Independent adjudication entails another pass over the data. The cost buys separation from mutation metadata and detection of disagreements in joins and policy logic. No persistent infrastructure or workflow agent is introduced. The production PostgreSQL and orchestration decisions remain deferred.

The syn-1 manifest versions the dataset separately. There is no migration of Milestone 1 wire contracts. A task UUID and workflow instruction can form a Task. A persisted artifact URI and SHA-256 can form Evidence. A reference decision is neither a model Execution nor an Evaluation score. Any future breaking dataset change requires a new version, replay fixtures and explicit reader compatibility tests.
