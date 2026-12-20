create table if not exists public.trade_history (
    ticket bigint primary key,
    time bigint not null,
    symbol text not null,
    volume double precision not null,
    profit double precision not null,
    magic bigint not null,
    comment text not null default '',
    price double precision not null,
    synced_at timestamptz not null default now()
);

create index if not exists idx_trade_history_time
    on public.trade_history (time desc);

create index if not exists idx_trade_history_magic_time
    on public.trade_history (magic, time desc);

alter table public.trade_history enable row level security;

grant select, insert, update, delete on public.trade_history to service_role;
