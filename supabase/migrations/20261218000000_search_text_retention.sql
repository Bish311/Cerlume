-- Query text is personal data. After 30 days the nightly reset may null query_text and session_id.
-- Any other change, and every delete, stays blocked. The whole-row comparison also protects
-- columns added later without another trigger edit. llm_calls keeps reject_log_mutation.
create function guard_search_event_mutation() returns trigger language plpgsql as $$
begin
  if tg_op = 'UPDATE'
     and old.created_at < now() - interval '30 days'
     and to_jsonb(new) = to_jsonb(old) || '{"query_text": null, "session_id": null}'::jsonb then
    return new;
  end if;
  raise exception '% rows are append-only', tg_table_name using errcode = 'raise_exception';
end;
$$;

drop trigger search_events_append_only on search_events;
create trigger search_events_append_only before update or delete on search_events
  for each row execute function guard_search_event_mutation();
