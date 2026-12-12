-- Append-only logs are written in time order, so BRIN keeps the analytics window scan cheap
create index if not exists search_events_created_at_idx on search_events using brin (created_at);
create index if not exists llm_calls_created_at_idx on llm_calls using brin (created_at);
