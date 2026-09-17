import { sha256Hex } from './hash.ts';

export type DeviceKeyAccount = {
  id: string;
  broker?: string;
  mt5_login?: string;
  server?: string;
  is_demo?: boolean;
  status?: string;
  balance?: number;
  equity?: number;
};

export async function accountByDeviceKey(
  supabase: any,
  deviceKey: string,
): Promise<DeviceKeyAccount | null> {
  const deviceKeyHash = await sha256Hex(deviceKey);
  const { data } = await supabase
    .from('mt5_accounts')
    .select('id, broker, mt5_login, server, is_demo, status, balance, equity')
    .eq('device_key_hash', deviceKeyHash)
    .maybeSingle();
  if (!data || data.status === 'revoked') return null;
  return data as DeviceKeyAccount;
}

export async function accountHeartbeat(supabase: any, accountId: string): Promise<void> {
  await supabase
    .from('mt5_accounts')
    .update({ last_seen_at: new Date().toISOString() })
    .eq('id', accountId);
}