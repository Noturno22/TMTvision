import { randomHex, sha256Hex } from '../_shared/hash.ts';

export type AccountVerifyInput = {
  broker?: string;
  mt5_login?: string;
  server?: string;
  account_name?: string;
  is_demo?: boolean;
};

export async function accountVerifyLogic(
  supabase: any,
  userId: string,
  input: AccountVerifyInput,
) {
  if (!userId) return { ok: false, error: 'Sessão inválida.' };
  if (!input || !input.mt5_login || !input.server) {
    return { ok: false, error: 'mt5_login e server são obrigatórios.' };
  }

  const deviceKey = randomHex(32);
  const deviceKeyHash = await sha256Hex(deviceKey);
  const { data: account, error: acctErr } = await supabase
    .from('mt5_accounts')
    .insert({
      user_id: userId,
      broker: input.broker ?? 'MT5',
      mt5_login: input.mt5_login,
      account_name: input.account_name ?? null,
      server: input.server,
      is_demo: input.is_demo ?? true,
      status: 'verified',
      device_key_hash: deviceKeyHash,
      verified_at: new Date().toISOString(),
    })
    .select('id')
    .maybeSingle();
  if (acctErr || !account) {
    return { ok: false, error: acctErr?.message ?? 'Falha ao criar conta.' };
  }

  let planTier = 'free';
  const { data: sub } = await supabase
    .from('subscriptions')
    .select('plan')
    .eq('user_id', userId)
    .eq('status', 'active')
    .order('updated_at', { ascending: false })
    .limit(1)
    .maybeSingle();
  if (sub?.plan) planTier = sub.plan;

  const { data: session, error: sessErr } = await supabase
    .from('copy_sessions')
    .insert({
      user_id: userId,
      mt5_account_id: account.id,
      plan_tier: planTier,
      status: 'active',
      risk_multiplier: 1.0,
      max_lots: 1.0,
      kill_switch: false,
    })
    .select('id')
    .maybeSingle();
  if (sessErr || !session) {
    return { ok: false, error: sessErr?.message ?? 'Falha ao criar sessão.' };
  }

  return {
    ok: true,
    device_key: deviceKey,
    account_id: account.id,
    session_id: session.id,
  };
}