import { accountByDeviceKey } from '../_shared/accounts.ts';

export async function fetchPendingLogic(supabase: any, deviceKey: string) {
  if (!deviceKey) return { ok: false, status: 401, error: 'device_key ausente.' };
  const account = await accountByDeviceKey(supabase, deviceKey);
  if (!account) return { ok: false, status: 401, error: 'Conta MT5 não encontrada ou revogada.' };

  const { data: session } = await supabase
    .from('copy_sessions')
    .select('id, status, risk_multiplier, max_lots, kill_switch')
    .eq('mt5_account_id', account.id)
    .eq('status', 'active')
    .order('updated_at', { ascending: false })
    .limit(1)
    .maybeSingle();

  let trades: any[] = [];
  const sessionOpen = !!session && !session.kill_switch;
  if (sessionOpen) {
    const { data: ex } = await supabase
      .from('executions')
      .select('copy_trade_id')
      .eq('mt5_account_id', account.id);
    const executedIds = [...new Set((ex ?? []).map((r: any) => r.copy_trade_id).filter(Boolean))];

    const now = new Date().toISOString();
    let query = supabase
      .from('copy_trades')
      .select('id, master_trade_id, symbol, direction, entry_price, stop_loss, take_profit, lots_master, expires_at, created_at')
      .eq('status', 'pending')
      .gt('expires_at', now)
      .order('created_at', { ascending: true })
      .limit(20);
    if (executedIds.length > 0) query = query.not('id', 'in', `(${executedIds.join(',')})`);
    const { data } = await query;
    trades = data ?? [];
  }

  await supabase.from('mt5_accounts').update({ last_seen_at: new Date().toISOString() }).eq('id', account.id);

  return {
    ok: true,
    account: {
      id: account.id,
      balance: account.balance ?? null,
      equity: account.equity ?? null,
      is_demo: account.is_demo ?? true,
    },
    session: sessionOpen
      ? {
          id: session.id,
          status: session.status,
          risk_multiplier: session.risk_multiplier,
          max_lots: session.max_lots,
          kill_switch: session.kill_switch,
        }
      : null,
    trades,
  };
}