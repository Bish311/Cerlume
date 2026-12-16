-- A global unique image hash let a 409 reveal that another user had privately uploaded the same photo.
-- The hash is now unique per owner. Ownerless rows (the ABO import) still dedupe among themselves.
-- Rows without a hash are left out so they never collide with each other.
alter table products drop constraint products_image_sha256_unique;
create unique index products_owner_image_sha256_unique
  on products (created_by, image_sha256) nulls not distinct
  where image_sha256 is not null;
