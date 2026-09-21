-- WD-GANN governance schema (BOOM time-cycle technique).
-- Canonical source: William/boom-alinhamento-wdgann.md sections 3-5.
-- Apply when the main project connects Postgres; the scoreboard runs on
-- local CSV/JSONL until then (same numbers, same columns).

create table if not exists gann_verdicts (
    id          bigserial primary key,
    technique   text        not null,
    asset       text        not null,
    timeframe   text        not null,
    ts          timestamptz not null,               -- bar close time
    mark        int         not null check (mark between 0 and 1439),
    direction   text        not null check (direction in ('long', 'short', 'none')),
    signal      text        not null check (signal in ('bullish', 'bearish', 'neutral', 'no_signal')),
    confidence  double precision not null check (confidence between 0 and 1),
    preboom     boolean     not null default false,
    created_at  timestamptz not null default now(),
    unique (technique, asset, timeframe, ts, mark)
);

create index if not exists idx_gann_verdicts_group
    on gann_verdicts (technique, asset, timeframe, ts desc);

create table if not exists gann_outcomes (
    verdict_id  bigint primary key references gann_verdicts (id) on delete cascade,
    outcome     text not null check (outcome in ('hit', 'miss', 'na')),
    pnl_r       double precision,
    resolved_at timestamptz not null default now()
);

create table if not exists gann_technique_scores (
    technique     text not null,
    asset         text not null,
    timeframe     text not null,
    n             int  not null,
    n_total       int  not null,
    hits          int  not null,
    hit_rate      double precision not null,
    profit_factor double precision,                 -- null = undefined (no losses yet)
    sharpe        double precision not null,
    last_updated  timestamptz not null,
    primary key (technique, asset, timeframe)
);
