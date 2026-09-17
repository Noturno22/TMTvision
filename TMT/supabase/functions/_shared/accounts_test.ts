import { assertEquals } from 'https://deno.land/std@0.224.0/assert/mod.ts';
import { accountByDeviceKey, accountHeartbeat } from './accounts.ts';
import { sha256Hex } from './hash.ts';
import { testSupabase } from './test-utils.ts';

Deno.test('accountByDeviceKey resolves a hashed key to an account', async () => {
  const hash = await sha256Hex('abc123');
  const sb = testSupabase({
    tables: {
      mt5_accounts: [{ id: 'acct-1', status: 'verified', device_key_hash: hash }],
    },
  });
  const account = await accountByDeviceKey(sb, 'abc123');
  assertEquals(account?.id, 'acct-1');
});

Deno.test('accountByDeviceKey returns null when status revoked', async () => {
  const hash = await sha256Hex('abc123');
  const sb = testSupabase({
    tables: { mt5_accounts: [{ id: 'acct-1', status: 'revoked', device_key_hash: hash }] },
  });
  assertEquals(await accountByDeviceKey(sb, 'abc123'), null);
});

Deno.test('accountByDeviceKey returns null on unknown key', async () => {
  const sb = testSupabase({ tables: { mt5_accounts: [] } });
  assertEquals(await accountByDeviceKey(sb, 'nope'), null);
});

Deno.test('accountHeartbeat updates last_seen_at', async () => {
  const sb = testSupabase({ tables: { mt5_accounts: [{ id: 'acct-1' }] } });
  await accountHeartbeat(sb, 'acct-1');
  assertEquals(sb.rec.updates.length, 1);
});