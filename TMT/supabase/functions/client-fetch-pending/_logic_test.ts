import { assertEquals } from 'https://deno.land/std@0.224.0/assert/mod.ts';
import { fetchPendingLogic } from './_logic.ts';
import { sha256Hex } from '../_shared/hash.ts';
import { testSupabase } from '../_shared/test-utils.ts';

const hash = await sha256Hex('device-abc');

Deno.test('returns active session and pending trades for the account', async () => {
  const sb = testSupabase({
    tables: {
      mt5_accounts: [{ id: 'acct-1', status: 'verified', device_key_hash: hash, balance: 1000, equity: 1005, is_demo: true }],
      copy_sessions: [{ id: 's1', mt5_account_id: 'acct-1', status: 'active', kill_switch: false, risk_multiplier: 1, max_lots: 1 }],
      copy_trades: [{ id: 't1', status: 'pending', expires_at: new Date(Date.now() + 600_000).toISOString(), symbol: 'XAUUSD' }],
      executions: [],
    },
  });
  const res = await fetchPendingLogic(sb, 'device-abc');
  assertEquals(res.ok, true);
  assertEquals((res as any).session?.id, 's1');
  assertEquals((res as any).trades.length, 1);
  assertEquals((res as any).trades[0].symbol, 'XAUUSD');
});

Deno.test('filters out trades already executed by this account', async () => {
  const sb = testSupabase({
    tables: {
      mt5_accounts: [{ id: 'acct-1', status: 'verified', device_key_hash: hash }],
      copy_sessions: [{ id: 's1', mt5_account_id: 'acct-1', status: 'active', kill_switch: false, risk_multiplier: 1, max_lots: 1 }],
      copy_trades: [
        { id: 't1', status: 'pending', expires_at: new Date(Date.now() + 600_000).toISOString() },
        { id: 't2', status: 'pending', expires_at: new Date(Date.now() + 600_000).toISOString() },
      ],
      executions: [{ copy_trade_id: 't1', mt5_account_id: 'acct-1' }],
    },
  });
  const res = await fetchPendingLogic(sb, 'device-abc');
  assertEquals((res as any).trades.length, 1);
  assertEquals((res as any).trades[0].id, 't2');
});

Deno.test('returns empty when session is paused or kill switch on', async () => {
  const sb = testSupabase({
    tables: {
      mt5_accounts: [{ id: 'acct-1', status: 'verified', device_key_hash: hash }],
      copy_sessions: [{ id: 's1', mt5_account_id: 'acct-1', status: 'paused', kill_switch: false, risk_multiplier: 1, max_lots: 1 }],
      copy_trades: [{ id: 't1', status: 'pending', expires_at: new Date(Date.now() + 600_000).toISOString() }],
      executions: [],
    },
  });
  const res = await fetchPendingLogic(sb, 'device-abc');
  assertEquals((res as any).session, null);
  assertEquals((res as any).trades.length, 0);
});

Deno.test('returns 401-ish result for unknown device key', async () => {
  const sb = testSupabase({ tables: { mt5_accounts: [] } });
  const res = await fetchPendingLogic(sb, 'bad-key');
  assertEquals(res.ok, false);
  assertEquals((res as any).status, 401);
});