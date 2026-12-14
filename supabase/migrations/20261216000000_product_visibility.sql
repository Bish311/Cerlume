-- Demo uploads are private to their owner; admin uploads and the ABO import stay public.
-- Existing demo rows are set private by a manual step after deploy, because the old demo user id is a local secret:
--   update products set visibility = 'private' where created_by = '<old demo user id>';
alter table products
  add column visibility text not null default 'public'
  check (visibility in ('public', 'private'));
create index products_visibility_created_at_idx on products (visibility, created_at desc);
