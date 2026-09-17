import { assertEquals } from 'https://deno.land/std@0.224.0/assert/mod.ts';
import { clientReportLogic } from './_logic.ts';
import { sha256Hex } from '../_shared/hash.ts';
import { testSupabase } from '../_shared/test-utils.ts';

const hash = await sha256Hex('device-abc');

Deno.test('fill inserts execution and marks copy_trade executed', async () => {
  const sb = testSupabase({
    tables: {
      mt5_accounts: [{ id: 'acct-1', status: 'verified', device_key_hash: hash }],
    },
  });
  const res = await clientReportLogic(sb, 'device-abc', {
    event: 'fill',
    copy_trade_id: 't1',
    ticket: '1001',
    entry_price: 2650.0,
    lots: 0.1,
  });
  assertEquals(res.ok, true);
  const exec = sb.rec.inserts[0] as any;
  assertEquals(exec.mt5_account_id, 'acct-1');
  assertEquals(exec.ticket, '1001');
  assertEquals(sb.rec.updates.some((u: any) => u.status === 'executed'), true);
});

Deno.test('exit updates the execution with pnl and outcome', async () => {
  const sb = testSupabase({
    tables: {
      mt5_accounts: [{ id: 'acct-1', status: 'verified', device_key_hash: hash }],
      executions: [{ id: 'e1', copy_trade_id: 't1', ticket: '1001', mt5_account_id: 'acct-1' }],
    },
  });
  const res = await clientReportLogic(sb, 'device-abc', {
    event: 'exit',
    copy_trade_id: 't1',
    ticket: '1001',
    exit_price: 2658.0,
    pnl: 8.0,
    outcome: 'tp',
  });
  assertEquals(res.ok, true);
  const patch = sb.rec.updates[0] as any;
  assertEquals(patch.outcome, 'tp');
  assertEquals(patch.pnl, 8.0);
});

Deno.test('snapshot updates balance, equity and heartbeat', async () => {
  const sb = testSupabase({
    tables: { mt5_accounts: [{ id: 'acct-1', status: 'verified', device_key_hash: hash }] },
  });
  const res = await clientReportLogic(sb, 'device-abc', { event: 'snapshot', balance: 1200, equity: 1210 });
  assertEquals(res.ok, true);
  const patch = sb.rec.updates[0] as any;
  assertEquals(patch.balance, 1200);
  assertEquals(patch.equity, 1210);
  assertEquals(typeof patch.last_seen_at, 'string');
});

Deno.test('rejects unknown event', async () => {
  const sb = testSupabase({ tables: {} });
  const res = await clientReportLogic(sb, 'missing', { event: 'teleport' as any });
  assertEquals(res.ok, false);
});

Deno.test('rejects fill without ticket', async () => {
  const sb = testSupabase({
    tables: { mt5_accounts: [{ id: 'acct-1', status: 'verified', device_key_hash: hash }] },
  });
  const res = await clientReportLogic(sb, 'device-abc', { event: 'fill', copy_trade_id: 't1' });
  assertEquals(res.ok, false);
});