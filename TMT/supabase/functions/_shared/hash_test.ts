import { assertEquals, assertNotEquals } from 'https://deno.land/std@0.224.0/assert/mod.ts';
import { constantTimeEqual, randomHex, sha256Hex } from './hash.ts';

Deno.test('sha256Hex produces 64 lowercase hex chars', async () => {
  const h = await sha256Hex('device-key-1');
  assertEquals(/^[0-9a-f]{64}$/.test(h), true);
});

Deno.test('sha256Hex is deterministic', async () => {
  assertEquals(await sha256Hex('abc'), await sha256Hex('abc'));
});

Deno.test('randomHex returns 64 hex chars and varies', () => {
  const a = randomHex(32);
  const b = randomHex(32);
  assertEquals(/^[0-9a-f]{64}$/.test(a), true);
  assertNotEquals(a, b);
});

Deno.test('constantTimeEqual compares secrets', async () => {
  assertEquals(await constantTimeEqual('master-secret', 'master-secret'), true);
  assertEquals(await constantTimeEqual('master-secret', 'other'), false);
  assertEquals(await constantTimeEqual('', ''), false); // empty is never valid
});