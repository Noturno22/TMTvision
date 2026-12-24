-- C3: decision capture fields (PythonAI, idempotent/auditable). No MQL5 fields faked.

alter table if exists ai_decisions add column if not exists decision_id text not null default '';
alter table if exists ai_decisions add column if not exists run_id text not null default '';
alter table if exists ai_decisions add column if not exists bar_time_m5 text;
alter table if exists ai_decisions add column if not exists bar_time_m15 text;
alter table if exists ai_decisions add column if not exists bar_time_h1 text;
alter table if exists ai_decisions add column if not exists features_hash text;
alter table if exists ai_decisions add column if not exists gates_json text;
alter table if exists ai_decisions add column if not exists context_json text;
alter table if exists ai_decisions add column if not exists context_complete boolean not null default false;
alter table if exists ai_decisions add column if not exists missing_fields_json text;
alter table if exists ai_decisions add column if not exists provenance text not null default 'captured';
alter table if exists ai_decisions add column if not exists signal_id text;
alter table if exists ai_decisions add column if not exists execution_id text;

create unique index if not exists uq_ai_decisions_idempotency_key
    on ai_decisions (idempotency_key);
create index if not exists idx_ai_decisions_run_id on ai_decisions (run_id);
create index if not exists idx_ai_decisions_decision_id on ai_decisions (decision_id);

alter table if exists trade_records add column if not exists run_id text not null default '';
alter table if exists trade_records add column if not exists position_id text not null default '';
alter table if exists trade_records add column if not exists decision_key text;
alter table if exists trade_records add column if not exists signal_id text;
alter table if exists trade_records add column if not exists execution_id text;
alter table if exists trade_records add column if not exists spread_points double precision;
alter table if exists trade_records add column if not exists slippage_entry_points double precision;
alter table if exists trade_records add column if not exists slippage_exit_points double precision;
alter table if exists trade_records add column if not exists mae_price double precision;
alter table if exists trade_records add column if not exists mfe_price double precision;
alter table if exists trade_records add column if not exists mae_r double precision;
alter table if exists trade_records add column if not exists mfe_r double precision;
alter table if exists trade_records add column if not exists exit_reason text;
alter table if exists trade_records add column if not exists provenance text not null default 'unknown';
alter table if exists trade_records add column if not exists missing_fields_json text;
create index if not exists idx_trade_records_run_id on trade_records (run_id);
create index if not exists idx_trade_records_decision_key on trade_records (decision_key);
