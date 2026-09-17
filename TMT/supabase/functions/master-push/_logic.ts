export type MasterPushInput = {
  master_trade_id: string;
  symbol: string;
  direction: 'BUY' | 'SELL';
  entry_price: number;
  stop_loss?: number;
  take_profit?: number;
  lots_master?: number;
};

export const defaultTtlMinutes = 30;

export async function masterPushLogic(supabase: any, input: MasterPushInput) {
  if (!input || !input.master_trade_id || !input.symbol || !input.direction || !input.entry_price) {
    return { ok: false, error: 'Campos obrigatórios ausentes (master_trade_id, symbol, direction, entry_price).' };
  }
  if (input.direction !== 'BUY' && input.direction !== 'SELL') {
    return { ok: false, error: 'direction deve ser BUY ou SELL.' };
  }

  const { data: existing } = await supabase
    .from('copy_trades')
    .select('id')
    .eq('master_trade_id', input.master_trade_id)
    .maybeSingle();
  if (existing) return { ok: true, copy_trade_id: existing.id, duplicate: true };

  const { data, error } = await supabase
    .from('copy_trades')
    .insert({
      master_trade_id: input.master_trade_id,
      symbol: input.symbol,
      direction: input.direction,
      entry_price: input.entry_price,
      stop_loss: input.stop_loss ?? null,
      take_profit: input.take_profit ?? null,
      lots_master: input.lots_master ?? null,
      status: 'pending',
      expires_at: new Date(Date.now() + defaultTtlMinutes * 60_000).toISOString(),
    })
    .select('id')
    .maybeSingle();
  if (error || !data) return { ok: false, error: error?.message ?? 'Falha ao publicar trade.' };
  return { ok: true, copy_trade_id: data.id, duplicate: false };
}