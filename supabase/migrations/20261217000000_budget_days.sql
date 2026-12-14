create table if not exists budget_days (
  day date primary key,
  spent_microusd bigint not null default 0,
  reserved_microusd bigint not null default 0
);

insert into budget_days (day, spent_microusd)
select (now() at time zone 'utc')::date, coalesce(sum(cost_microusd), 0)
from llm_calls
where (created_at at time zone 'utc')::date = (now() at time zone 'utc')::date
on conflict (day) do nothing;

alter table budget_days enable row level security;
