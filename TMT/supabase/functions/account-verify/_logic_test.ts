import { assertEquals } from 'https://deno.land/std@0.224.0/assert/mod.ts';
import { accountVerifyLogic } from './_logic.ts';
import { testSupabase } from '../_shared/test-utils.ts';

Deno.test('creates account + active session and returns device_key', async () => {
  const sb = testSupabase({
    tables: { subscriptions: [{ user_id: 'u1', plan: 'pro', status: 'active' }] },
  });
  const res = await accountVerifyLogic(sb, 'u1', {
    mt5_login: '12345',
    server: 'ICMarkets-Demo',
    is_demo: true,
  });
  assertEquals(res.ok, true);
  assertEquals((res as any).device_key.length, 64);
  assertEquals(sb.rec.inserts.length, 2);
  const account = sb.rec.inserts[0] as any;
  assertEquals(account.user_id, 'u1');
  assertEquals(account.status, 'verified');
  assertEquals(/^[0-9a-f]{64}$/.test(account.device_key_hash), true);
  const session = sb.rec.inserts[1] as any;
  assertEquals(session.plan_tier, 'pro');
  assertEquals(session.status, 'active');
});

Deno.test('rejects when mt5_login is missing', async () => {
  const sb = testSupabase({ tables: {} });
  const res = await accountVerifyLogic(sb, 'u1', { server: 'ICMarkets-Demo' });
  assertEquals(res.ok, false);
});

Deno.test('rejects when server is missing', async () => {
  const sb = testSupabase({ tables: {} });
  const res = await accountVerifyLogic(sb, 'u1', { mt5_login: '12345' });
  assertEquals(res.ok, false);
});

Deno.test('defaults plan to free without active subscription', async () => {
  const sb = testSupabase({ tables: { subscriptions: [{ user_id: 'u1', plan: 'pro', status: 'inactive' }] } });
  const res = await accountVerifyLogic(sb, 'u1', { mt5_login: '1', server: 's', is_demo: true });
  assertEquals(res.ok, true);
  assertEquals((sb.rec.inserts[1] as any).plan_tier, 'free');
});