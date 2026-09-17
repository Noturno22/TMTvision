import { assertEquals } from 'https://deno.land/std@0.224.0/assert/mod.ts';
import { masterPushLogic, defaultTtlMinutes } from './_logic.ts';
import { testSupabase } from '../_shared/test-utils.ts';

const validPush = {
  master_trade_id: 'm-100',
  symbol: 'XAUUSD',
  direction: 'BUY' as const,
  entry_price: 2650.5,
  stop_loss: 2640.0,
  take_profit: 2675.0,
  lots_master: 0.5,
};

Deno.test('publishes a pending copy_trade with 30min expiry', async () => {
  const sb = testSupabase({ tables: {} });
  const res = await masterPushLogic(sb, validPush);
  assertEquals(res.ok, true);
  assertEquals(sb.rec.inserts.length, 1);
  const row = sb.rec.inserts[0] as any;
  assertEquals(row.status, 'pending');
  assertEquals(row.master_trade_id, 'm-100');
  const expiresAt = new Date(row.expires_at).getTime();
  const expected = Date.now() + defaultTtlMinutes * 60_000;
  assertEquals(expiresAt > expected - 5000 && expiresAt <= expected + 5000, true);
});

Deno.test('dedupes on existing master_trade_id', async () => {
  const sb = testSupabase({
    tables: { copy_trades: [{ id: 'existing-1', master_trade_id: 'm-100' }] },
  });
  const res = await masterPushLogic(sb, validPush);
  assertEquals(res.ok, true);
  assertEquals((res as any).duplicate, true);
  assertEquals((res as any).copy_trade_id, 'existing-1');
  assertEquals(sb.rec.inserts.length, 0);
});

Deno.test('rejects invalid direction', async () => {
  const sb = testSupabase({ tables: {} });
  const res = await masterPushLogic(sb, { ...validPush, direction: 'HOLD' as any });
  assertEquals(res.ok, false);
});

Deno.test('rejects missing required fields', async () => {
  const sb = testSupabase({ tables: {} });
  const res = await masterPushLogic(sb, { symbol: 'XAUUSD' } as any);
  assertEquals(res.ok, false);
});