import { accountByDeviceKey } from '../_shared/accounts.ts';

export type ReportOutcome = 'tp' | 'sl' | 'manual';

export type ReportEvent =
  | { event: 'fill'; copy_trade_id: string; ticket?: string; entry_price?: number; lots?: number }
  | { event: 'exit'; copy_trade_id: string; ticket?: string; exit_price?: number; pnl?: number; outcome?: ReportOutcome }
  | { event: 'snapshot'; balance?: number; equity?: number };

export async function clientReportLogic(supabase: any, deviceKey: string, body: ReportEvent) {
  if (!deviceKey) return { ok: false, status: 401, error: 'device_key ausente.' };
  const account = await accountByDeviceKey(supabase, deviceKey);
  if (!account) return { ok: false, status: 401, error: 'Conta MT5 não encontrada ou revogada.' };
  if (!body || !body.event) return { ok: false, error: 'event é obrigatório.' };

  const now = new Date().toISOString();
  const heartbeat = () =>
    supabase.from('mt5_accounts').update({ last_seen_at: now }).eq('id', account.id);

  switch (body.event) {
    case 'fill': {
      if (!body.copy_trade_id || !body.ticket) {
        return { ok: false, error: 'copy_trade_id e ticket são obrigatórios.' };
      }
      const { error } = await supabase.from('executions').insert({
        copy_trade_id: body.copy_trade_id,
        mt5_account_id: account.id,
        ticket: body.ticket,
        entry_price: body.entry_price ?? null,
        lots: body.lots ?? null,
        entry_filled_at: now,
      });
      if (error) return { ok: false, error: error.message };
      await supabase.from('copy_trades').update({ status: 'executed' }).eq('id', body.copy_trade_id);
      await heartbeat();
      return { ok: true };
    }
    case 'exit': {
      if (!body.copy_trade_id || !body.ticket) {
        return { ok: false, error: 'copy_trade_id e ticket são obrigatórios.' };
      }
      const { error } = await supabase
        .from('executions')
        .update({
          exit_price: body.exit_price ?? null,
          pnl: body.pnl ?? null,
          outcome: body.outcome ?? null,
          exit_filled_at: now,
          closed_at: now,
        })
        .eq('copy_trade_id', body.copy_trade_id)
        .eq('ticket', body.ticket)
        .eq('mt5_account_id', account.id);
      if (error) return { ok: false, error: error.message };
      await heartbeat();
      return { ok: true };
    }
    case 'snapshot': {
      const patch: Record<string, unknown> = { last_seen_at: now };
      if (body.balance != null) patch.balance = body.balance;
      if (body.equity != null) patch.equity = body.equity;
      const { error } = await supabase.from('mt5_accounts').update(patch).eq('id', account.id);
      if (error) return { ok: false, error: error.message };
      return { ok: true };
    }
    default:
      return { ok: false, error: `event desconhecido: ${String((body as any).event)}` };
  }
}