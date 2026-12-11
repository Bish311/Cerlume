-- Explicit names so the repository can tell which uniqueness rule a violation hit
alter table products rename constraint products_image_sha256_key to products_image_sha256_unique;
alter table products rename constraint products_source_source_id_key to products_source_source_id_unique;

create index products_created_by_idx on products (created_by);
