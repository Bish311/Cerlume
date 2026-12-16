-- Assistant tool searches are not shopper searches. The origin column lets analytics skip them.
-- guard_search_event_mutation compares whole rows, so this column is protected without a trigger edit.
alter table search_events
  add column origin text not null default 'shopper' check (origin in ('shopper', 'assistant'));
