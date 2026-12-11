create extension if not exists vector;

create table products (
  id uuid primary key default gen_random_uuid(),
  source text check (source in ('abo', 'upload')),
  source_id text,
  title text not null,
  brand text,
  price_cents int not null check (price_cents >= 0),
  inventory_count int not null default 0 check (inventory_count >= 0),
  image_key text not null,
  image_url text not null,
  image_sha256 text unique,
  category text,
  colour text,
  material text,
  style text,
  shape text,
  details text,
  description text,
  -- `||` not concat_ws: generated columns need immutable expressions
  search_tsv tsvector generated always as (
    setweight(to_tsvector('english', coalesce(title, '') || ' ' || coalesce(brand, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(category, '') || ' ' || coalesce(colour, '') || ' ' ||
              coalesce(material, '') || ' ' || coalesce(style, '') || ' ' || coalesce(shape, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(details, '') || ' ' || coalesce(description, '')), 'C')
  ) stored,
  embedding vector(1024),
  created_by uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  -- Postgres treats nulls as distinct, so uploads (null source_id) never collide
  unique (source, source_id)
);

create index products_search_tsv_idx on products using gin (search_tsv);
create index products_category_idx on products (category);
create index products_colour_idx on products (colour);
create index products_material_idx on products (material);
create index products_style_idx on products (style);
create index products_shape_idx on products (shape);
create index products_price_cents_idx on products (price_cents);

create table search_events (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  trace_id text not null,
  session_id text,
  query_text text,
  has_image boolean not null default false,
  parsed_filters jsonb,
  config text,
  result_ids uuid[] not null default '{}',
  latency_ms int,
  result_count int
);

create table llm_calls (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  trace_id text not null,
  task text not null,
  model text not null,
  provider text,
  prompt_version text,
  tokens_in int,
  tokens_out int,
  cost_microusd bigint,
  latency_ms int,
  ok boolean not null,
  error text
);

-- Append-only logs: TRUNCATE is not row-level, so owners can still reset them in tests
create function reject_log_mutation() returns trigger language plpgsql as $$
begin
  raise exception '% rows are append-only', tg_table_name using errcode = 'raise_exception';
end;
$$;

create trigger search_events_append_only before update or delete on search_events
  for each row execute function reject_log_mutation();
create trigger llm_calls_append_only before update or delete on llm_calls
  for each row execute function reject_log_mutation();

-- No policies: the Supabase Data API sees nothing, the backend's direct connection is unaffected
alter table products enable row level security;
alter table search_events enable row level security;
alter table llm_calls enable row level security;
