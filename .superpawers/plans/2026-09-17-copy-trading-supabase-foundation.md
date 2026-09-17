# Copy-Trading Supabase Foundation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpawers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Supabase layer (schema + 4 Deno-tested edge functions) that makes the copy-trading vertical slice contract-ready on the TMT+Quan5 monorepo union.

**Architecture:** Extend the existing TMT Supabase project (`zwxplzdadgtiohnuotlu`) with four new tables (`mt5_accounts`, `copy_sessions`, `copy_trades`, `executions`) and four edge functions (`account-verify`, `master-push`, `client-fetch-pending`, `client-report`). Edge functions authenticate EA traffic by device key (SHA-256 hashed) and the master bot by a shared secret. All logic lives in `_logic.ts` modules injected with a Supabase client so Deno tests can run against fakes without a live DB.

**Tech Stack:** Supabase (PostgreSQL, RLS, Deno edge functions), Deno test runner, Git subtree for the union.

**Spec:** `.superpawers/specs/2026-09-17-copy-trading-slice-design.md` (section 4.2, 4.3).

---

## Review

- **Status:** PASS (6 FAIL findings fixed in-plan; see resolutions)
- **Reviewer:** superpawers-reviewer
- **Date:** 2026-09-17
- **Findings & resolutions (all fixed above):**
  - **Operator-gate wording:** rewritten — gates are now Tasks 7 (login/link/pull), 8 (push), 9 (deploy); Tasks 0–6 fully offline.
  - **`executions.closed_at`:** added to the Task 8 migration (after `exit_filled_at`) and set by the `client-report` exit update.
  - **Baseline capture:** new Task 7 commits remote schema (`db pull`) + orphan functions (`functions pull --include-secrets`), with `.env` gitignored.
  - **Spec deviations:** documented with rationale in "Rationalized spec deviations" (SHA-256, `auth.users` FK, `expired` status).
  - **Smoke tests:** switched to `curl.exe` (no throw on 4xx); account-verify negative expectation corrected to `{"error":"Sessão inválida."}` (anon-key gate), with validation path noted as covered by Deno tests.
  - **`db lint`:** replaced by static `Select-String` count check (no DB); SQL verified on `db push` in Task 8 Step 6.
- **Strengths (verified, unchanged):** The `test-utils.ts` fake covers every query shape the four `_logic.ts` modules use (awaited thenable `.select().eq().eq().maybeSingle()`; awaited `.order().limit()` chains; direct awaited `.select().eq()` for executions; `.gt('expires_at', now)`; `.not('id','in',(…))`; `.insert().select().maybeSingle()`; chained `.update(patch).eq().eq().eq()`; awaited insert without `.select()`). Migration column names (`device_key_hash`, `risk_multiplier`, `last_seen_at`, `master_trade_id`, `copy_trade_id`/`ticket`/`outcome`) match the SQL exactly. No TBD/TODO/placeholders; test counts match code blocks; task ordering (fakes-before-migrations, deploy-in-Task-9-after-Task-8) is correct.

---

## Environment facts (verified)

- `supabase` CLI 2.104.0 installed but **NOT authenticated** → `supabase login` is an operator gate (interactive).
- **No Docker** → cannot run `supabase start` locally; DB verification happens against the linked remote project or via `supabase db push`.
- **Deno NOT installed** → Task 1 installs it.
- Node v26.4.0, npm 11.17.0, git 2.54.0 working.
- TMT remote project ref: `zwxplzdadgtiohnuotlu`.
- Working directory: `C:\Users\Luar Studio Angola\Desktop\DEV\Quan5` (git branch `feature/copy-trading-slice`).

## Operator gates

Three steps need the repo owner (interactive): **Task 7** (baseline capture — `supabase login` + link + pull), **Task 8** (migrations push) and **Task 9** (deploy + secrets). Tasks 0–6 are fully automatable/offline-testable. If a gate cannot be completed during the run, complete Tasks 0–6 (fully testable offline, each with a commit) and stop Tasks 7–9 for the next session, committing working code as you go.

## Rationalized spec deviations

Approved in the design but implemented with small, deliberate deviations; rationale:

- **`device_key` hashing is SHA-256, not bcrypt/pgcrypto.** Device keys are 128-bit random (high entropy) secrets — SHA-256 hashing is sufficient to prevent disclosure at rest, is cheap to look up per poll, and matches the `whatsapp_otp` precedent in the repo. Constant-time comparison is used wherever a secret string is compared (`constantTimeEqual` for the master key). Bcrypt/pgcrypto stays reserved for low-entropy user passwords.
- **FKs reference `auth.users(id)`, not `user_profiles`.** `auth.users` is the canonical identity table (already referenced by TMT's `subscriptions`); `user_profiles` is display/role data. Keeps referential integrity on the real accounts table.
- **`copy_trades.status` uses `expired` (queue-lifetime state) instead of `failed`.** `expired` marks a copy trade that outlived its `expires_at` window and will be skipped by clients. `failed` is intentionally not used in v1 (no coordinator job exists yet); downstream consumers treat `expired` as a skip status. `master_trade_id` unique + `expires_at` give the queue its lifetime semantics.

---

### Task 0: União — integrate TMT repo as git subtree

Brings `Noturno22/TMT` (branch `feature/comunidade-slack`) into the monorepo at `TMT/`, preserving commit history. All later tasks edit files under `TMT/`.

**Files:**
- Create: `TMT/` (from remote subtree)

- [ ] **Step 1: Add the TMT remote as a temporary origin**

Run: `git remote add tmt-upstream https://github.com/Noturno22/TMT.git` (workdir: repo root)
Expected: no output (or "remote already exists" → continue).

- [ ] **Step 2: Subtree-add TMT**

Run: `git subtree add --prefix=TMT --squash tmt-upstream feature/comunidade-slack`
Expected: ends with "git-commit... Squashed 'TMT/' content from commit ..." then commit created.

- [ ] **Step 3: Verify union**

Run: `git log --oneline -5` and `Test-Path "TMT\supabase\functions\whatsapp-auth\index.ts"`
Expected: latest commit is the subtree import; path exists.

- [ ] **Step 4: Sanity in the TMT folder**

Run: `Test-Path "TMT\package.json"; Test-Path "TMT\node_modules"` (workdir: repo root)
Expected: `TMT\package.json` True; `TMT\node_modules` False. (Ensures node_modules was not imported.)

- [ ] **Step 5: Commit**

No extra files to stage (subtree committed). Confirm clean: `git status --short` → empty.

---

### Task 1: Install Deno (one-time machine prerequisite)

Deno runs the edge-function test suite (`deno test`) used in Tasks 2–6.

**Files:** none (toolchain)

- [ ] **Step 1: Install Deno via official script**

Run (PowerShell): `irm https://deno.land/install.ps1 | iex`
Expected: "Deno was installed successfully".

- [ ] **Step 2: Verify**

Run: `deno --version`
Expected output, first line matches `deno 2.` (or later). If the command is not found, open a **new terminal** (PATH refresh) and rerun.

---

### Task 2: Shared edge-function helpers (+ tests)

Creates the DRY layer all four edge functions import: HTTP/CORS helpers, hashing/random, device-key account lookup, and a fake Supabase client for tests.

**Files:**
- Create: `TMT/supabase/functions/_shared/http.ts`
- Create: `TMT/supabase/functions/_shared/hash.ts`
- Create: `TMT/supabase/functions/_shared/accounts.ts`
- Create: `TMT/supabase/functions/_shared/test-utils.ts`
- Test: `TMT/supabase/functions/_shared/hash_test.ts`
- Test: `TMT/supabase/functions/_shared/accounts_test.ts`

- [ ] **Step 1: Write the failing tests**

`TMT/supabase/functions/_shared/hash_test.ts`:
```ts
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
```

`TMT/supabase/functions/_shared/accounts_test.ts`:
```ts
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `deno test --allow-net supabase/functions/_shared/hash_test.ts supabase/functions/_shared/accounts_test.ts` (workdir: `TMT`)
Expected: FAIL — "Cannot find module .../hash.ts".

- [ ] **Step 3: Implement the helpers**

`TMT/supabase/functions/_shared/hash.ts`:
```ts
export async function sha256Hex(value: string): Promise<string> {
  const data = new TextEncoder().encode(value);
  const digest = await crypto.subtle.digest('SHA-256', data);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

export function randomHex(bytes = 32): string {
  const buf = new Uint8Array(bytes);
  crypto.getRandomValues(buf);
  return [...buf].map((b) => b.toString(16).padStart(2, '0')).join('');
}

export async function constantTimeEqual(a: string, b: string): Promise<boolean> {
  if (!a || !b) return false;
  const enc = new TextEncoder();
  const [ha, hb] = await Promise.all([
    crypto.subtle.digest('SHA-256', enc.encode(a)),
    crypto.subtle.digest('SHA-256', enc.encode(b)),
  ]);
  const ua = new Uint8Array(ha);
  const ub = new Uint8Array(hb);
  return ua.length === ub.length && ua.every((v, i) => v === ub[i]);
}
```

`TMT/supabase/functions/_shared/http.ts`:
```ts
export const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type, x-device-key, x-master-key',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
};

export function json(body: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...corsHeaders },
  });
}

export function errorJson(message: string, status = 400): Response {
  return json({ error: message }, status);
}

export async function readJsonBody(req: Request): Promise<Record<string, any>> {
  try {
    return await req.json();
  } catch {
    throw new Error('Corpo inválido.');
  }
}
```

`TMT/supabase/functions/_shared/accounts.ts`:
```ts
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
```

`TMT/supabase/functions/_shared/test-utils.ts`:
```ts
export type Row = Record<string, unknown>;

type Filters = { c: string; v: unknown; op?: string; notVal?: unknown }[];

function applyFilters(rows: Row[] | undefined, filters: Filters): Row[] {
  if (!rows) return [];
  return rows.filter((row) =>
    filters.every((f) => {
      if (f.op === 'gt') return (row[f.c] as number) > (f.v as number);
      if (f.op === 'not') {
        const list = String(f.notVal).replace(/[()]/g, '').split(',').map((s) => s.trim());
        return !list.includes(String(row[f.c]));
      }
      return row[f.c] === f.v;
    }),
  );
}

export function testSupabase(init: { tables?: Record<string, Row[]> } = {}) {
  const tables: Record<string, Row[]> = structuredClone(init.tables ?? {});
  const rec = { inserts: [] as Row[], updates: [] as Row[] };

  const mk = (table: string, filters: Filters) => {
    let self: any;
    const rows = () => applyFilters(tables[table], filters);
    self = {
      then(res: (v: unknown) => unknown) {
        return Promise.resolve({ data: rows(), error: null }).then(res);
      },
      select() {
        return self;
      },
      eq(c: string, v: unknown) {
        filters.push({ c, v });
        return self;
      },
      gt(c: string, v: unknown) {
        filters.push({ c, v, op: 'gt' });
        return self;
      },
      not(c: string, _op: string, v: unknown) {
        filters.push({ c, op: 'not', notVal: v });
        return self;
      },
      order() {
        return self;
      },
      limit() {
        return self;
      },
      maybeSingle: async () => ({ data: rows()[0] ?? null, error: null }),
    };
    return self;
  };

  return {
    rec,
    from(table: string) {
      return {
        insert(row: Row) {
          const full = { id: `uuid-${rec.inserts.length + 1}`, ...row };
          (tables[table] ??= []).push(full);
          rec.inserts.push(row);
          const inserted = full;
          return {
            select() {
              return { maybeSingle: async () => ({ data: inserted, error: null }) };
            },
            then(res: (v: unknown) => unknown) {
              return Promise.resolve({ data: null, error: null }).then(res);
            },
          };
        },
        update(patch: Row) {
          rec.updates.push(patch);
          const b = mk(table, []);
          const terminal = async () => ({ data: null, error: null });
          return Object.assign(b, { maybeSingle: terminal });
        },
        select() {
          return mk(table, []);
        },
      };
    },
  };
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `deno test --allow-net supabase/functions/_shared/hash_test.ts supabase/functions/_shared/accounts_test.ts` (workdir: `TMT`)
Expected: PASS — "8 passed | 0 failed" (4 hash + 4 accounts).

- [ ] **Step 5: Commit**

Run: `git add TMT/supabase/functions/_shared; git commit -m "feat(supabase): shared edge-function helpers (http, hash, accounts) + tests"`
Expected: commit created.

---

### Task 3: `account-verify` edge function

Issue step: mobile user connects an MT5 account; the function creates `mt5_accounts` + `copy_sessions` and returns a one-time `device_key` (SHA-256 stored).

**Files:**
- Create: `TMT/supabase/functions/account-verify/_logic.ts`
- Create: `TMT/supabase/functions/account-verify/index.ts`
- Test: `TMT/supabase/functions/account-verify/_logic_test.ts`

- [ ] **Step 1: Write the failing test**

`TMT/supabase/functions/account-verify/_logic_test.ts`:
```ts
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `deno test --allow-net supabase/functions/account-verify/_logic_test.ts` (workdir: `TMT`)
Expected: FAIL — "Cannot find module .../account-verify/_logic.ts".

- [ ] **Step 3: Implement logic module**

`TMT/supabase/functions/account-verify/_logic.ts`:
```ts
import { randomHex, sha256Hex } from '../_shared/hash.ts';

export type AccountVerifyInput = {
  broker?: string;
  mt5_login: string;
  server: string;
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
```

- [ ] **Step 4: Implement the HTTP handler**

`TMT/supabase/functions/account-verify/index.ts`:
```ts
import { createClient } from 'jsr:@supabase/supabase-js@2';
import { serve } from 'https://deno.land/std@0.224.0/http/server.ts';
import { corsHeaders, errorJson, json, readJsonBody } from '../_shared/http.ts';
import { accountVerifyLogic } from './_logic.ts';

serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: corsHeaders });
  if (req.method !== 'POST') return errorJson('Método não permitido.', 405);

  const supabase = createClient(
    Deno.env.get('SUPABASE_URL') ?? '',
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '',
    { auth: { autoRefreshToken: false, persistSession: false } },
  );

  const authHeader = req.headers.get('authorization') ?? '';
  const anon = createClient(
    Deno.env.get('SUPABASE_URL') ?? '',
    Deno.env.get('SUPABASE_ANON_KEY') ?? '',
    { auth: { autoRefreshToken: false, persistSession: false } },
  );
  const { data: user } = await anon.auth.getUser(authHeader.replace(/^Bearer\s+/i, ''));
  const userId = user?.user?.id ?? '';

  try {
    const body = await readJsonBody(req);
    const result = await accountVerifyLogic(supabase, userId, body);
    return result.ok ? json(result) : errorJson(String(result.error));
  } catch (err) {
    return errorJson(err instanceof Error ? err.message : 'Erro interno.', 500);
  }
});
```

- [ ] **Step 5: Run test to verify it passes**

Run: `deno test --allow-net supabase/functions/account-verify/_logic_test.ts` (workdir: `TMT`)
Expected: PASS — "4 passed | 0 failed".

- [ ] **Step 6: Commit**

Run: `git add TMT/supabase/functions/account-verify; git commit -m "feat(supabase): account-verify edge function (mt5 account + copy session + device key)"`
Expected: commit created.

---

### Task 4: `master-push` edge function

Master EA publishes a real trade to the copy queue. Authenticated by `x-master-key` header (constant-time compare against `MASTER_EA_KEY` secret). Dedupes by `master_trade_id`.

**Files:**
- Create: `TMT/supabase/functions/master-push/_logic.ts`
- Create: `TMT/supabase/functions/master-push/index.ts`
- Test: `TMT/supabase/functions/master-push/_logic_test.ts`

- [ ] **Step 1: Write the failing test**

`TMT/supabase/functions/master-push/_logic_test.ts`:
```ts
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `deno test --allow-net supabase/functions/master-push/_logic_test.ts` (workdir: `TMT`)
Expected: FAIL — "Cannot find module .../master-push/_logic.ts".

- [ ] **Step 3: Implement logic module**

`TMT/supabase/functions/master-push/_logic.ts`:
```ts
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
```

- [ ] **Step 4: Implement the HTTP handler**

`TMT/supabase/functions/master-push/index.ts`:
```ts
import { createClient } from 'jsr:@supabase/supabase-js@2';
import { serve } from 'https://deno.land/std@0.224.0/http/server.ts';
import { constantTimeEqual } from '../_shared/hash.ts';
import { corsHeaders, errorJson, json, readJsonBody } from '../_shared/http.ts';
import { masterPushLogic } from './_logic.ts';

serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: corsHeaders });
  if (req.method !== 'POST') return errorJson('Método não permitido.', 405);

  const secret = Deno.env.get('MASTER_EA_KEY') ?? '';
  const header = req.headers.get('x-master-key') ?? '';
  if (!(await constantTimeEqual(secret, header))) return errorJson('Não autorizado.', 401);

  const supabase = createClient(
    Deno.env.get('SUPABASE_URL') ?? '',
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '',
    { auth: { autoRefreshToken: false, persistSession: false } },
  );

  try {
    const body = await readJsonBody(req);
    const result = await masterPushLogic(supabase, body);
    return result.ok ? json(result) : errorJson(String(result.error));
  } catch (err) {
    return errorJson(err instanceof Error ? err.message : 'Erro interno.', 500);
  }
});
```

- [ ] **Step 5: Run test to verify it passes**

Run: `deno test --allow-net supabase/functions/master-push/_logic_test.ts` (workdir: `TMT`)
Expected: PASS — "4 passed | 0 failed".

- [ ] **Step 6: Commit**

Run: `git add TMT/supabase/functions/master-push; git commit -m "feat(supabase): master-push edge function (copy queue with dedupe)"`
Expected: commit created.

---

### Task 5: `client-fetch-pending` edge function

User's client EA polls for pending trades. Device-key auth; returns active session + pending (unexpired, not-yet-executed) trades, and heartbeats `last_seen_at`.

**Files:**
- Create: `TMT/supabase/functions/client-fetch-pending/_logic.ts`
- Create: `TMT/supabase/functions/client-fetch-pending/index.ts`
- Test: `TMT/supabase/functions/client-fetch-pending/_logic_test.ts`

- [ ] **Step 1: Write the failing test**

`TMT/supabase/functions/client-fetch-pending/_logic_test.ts`:
```ts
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `deno test --allow-net supabase/functions/client-fetch-pending/_logic_test.ts` (workdir: `TMT`)
Expected: FAIL — "Cannot find module .../client-fetch-pending/_logic.ts".

- [ ] **Step 3: Implement logic module**

`TMT/supabase/functions/client-fetch-pending/_logic.ts`:
```ts
import { accountByDeviceKey } from '../_shared/accounts.ts';

export async function fetchPendingLogic(supabase: any, deviceKey: string) {
  if (!deviceKey) return { ok: false, status: 401, error: 'device_key ausente.' };
  const account = await accountByDeviceKey(supabase, deviceKey);
  if (!account) return { ok: false, status: 401, error: 'Conta MT5 não encontrada ou revogada.' };

  const { data: session } = await supabase
    .from('copy_sessions')
    .select('id, status, risk_multiplier, max_lots, kill_switch')
    .eq('mt5_account_id', account.id)
    .eq('status', 'active')
    .order('updated_at', { ascending: false })
    .limit(1)
    .maybeSingle();

  let trades: any[] = [];
  const sessionOpen = !!session && !session.kill_switch;
  if (sessionOpen) {
    const { data: ex } = await supabase
      .from('executions')
      .select('copy_trade_id')
      .eq('mt5_account_id', account.id);
    const executedIds = [...new Set((ex ?? []).map((r: any) => r.copy_trade_id).filter(Boolean))];

    const now = new Date().toISOString();
    let query = supabase
      .from('copy_trades')
      .select('id, master_trade_id, symbol, direction, entry_price, stop_loss, take_profit, lots_master, expires_at, created_at')
      .eq('status', 'pending')
      .gt('expires_at', now)
      .order('created_at', { ascending: true })
      .limit(20);
    if (executedIds.length > 0) query = query.not('id', 'in', `(${executedIds.join(',')})`);
    const { data } = await query;
    trades = data ?? [];
  }

  await supabase.from('mt5_accounts').update({ last_seen_at: new Date().toISOString() }).eq('id', account.id);

  return {
    ok: true,
    account: {
      id: account.id,
      balance: account.balance ?? null,
      equity: account.equity ?? null,
      is_demo: account.is_demo ?? true,
    },
    session: sessionOpen
      ? {
          id: session.id,
          status: session.status,
          risk_multiplier: session.risk_multiplier,
          max_lots: session.max_lots,
          kill_switch: session.kill_switch,
        }
      : null,
    trades,
  };
}
```

- [ ] **Step 4: Implement the HTTP handler**

`TMT/supabase/functions/client-fetch-pending/index.ts`:
```ts
import { createClient } from 'jsr:@supabase/supabase-js@2';
import { serve } from 'https://deno.land/std@0.224.0/http/server.ts';
import { corsHeaders, errorJson, json } from '../_shared/http.ts';
import { fetchPendingLogic } from './_logic.ts';

serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: corsHeaders });
  if (req.method !== 'POST') return errorJson('Método não permitido.', 405);

  const deviceKey = req.headers.get('x-device-key') ?? '';

  const supabase = createClient(
    Deno.env.get('SUPABASE_URL') ?? '',
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '',
    { auth: { autoRefreshToken: false, persistSession: false } },
  );
  const result = await fetchPendingLogic(supabase, deviceKey);
  return result.ok ? json(result) : errorJson(String(result.error), (result as any).status ?? 400);
});
```

- [ ] **Step 5: Run test to verify it passes**

Run: `deno test --allow-net supabase/functions/client-fetch-pending/_logic_test.ts` (workdir: `TMT`)
Expected: PASS — "4 passed | 0 failed".

- [ ] **Step 6: Commit**

Run: `git add TMT/supabase/functions/client-fetch-pending; git commit -m "feat(supabase): client-fetch-pending edge function (poll + session gate)"`
Expected: commit created.

---

### Task 6: `client-report` edge function

Client EA reports executions back. Events: `fill` (insert execution + mark copy_trade executed), `exit` (update execution with P&L/outcome), `snapshot` (balance/equity heartbeat).

**Files:**
- Create: `TMT/supabase/functions/client-report/_logic.ts`
- Create: `TMT/supabase/functions/client-report/index.ts`
- Test: `TMT/supabase/functions/client-report/_logic_test.ts`

- [ ] **Step 1: Write the failing test**

`TMT/supabase/functions/client-report/_logic_test.ts`:
```ts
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `deno test --allow-net supabase/functions/client-report/_logic_test.ts` (workdir: `TMT`)
Expected: FAIL — "Cannot find module .../client-report/_logic.ts".

- [ ] **Step 3: Implement logic module**

`TMT/supabase/functions/client-report/_logic.ts`:
```ts
import { accountByDeviceKey } from '../_shared/accounts.ts';

export type ReportOutcome = 'tp' | 'sl' | 'manual';

export type ReportEvent =
  | { event: 'fill'; copy_trade_id: string; ticket: string; entry_price?: number; lots?: number }
  | { event: 'exit'; copy_trade_id: string; ticket: string; exit_price?: number; pnl?: number; outcome?: ReportOutcome }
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
```

- [ ] **Step 4: Implement the HTTP handler**

`TMT/supabase/functions/client-report/index.ts`:
```ts
import { createClient } from 'jsr:@supabase/supabase-js@2';
import { serve } from 'https://deno.land/std@0.224.0/http/server.ts';
import { corsHeaders, errorJson, json, readJsonBody } from '../_shared/http.ts';
import { clientReportLogic } from './_logic.ts';

serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: corsHeaders });
  if (req.method !== 'POST') return errorJson('Método não permitido.', 405);

  const deviceKey = req.headers.get('x-device-key') ?? '';
  const supabase = createClient(
    Deno.env.get('SUPABASE_URL') ?? '',
    Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '',
    { auth: { autoRefreshToken: false, persistSession: false } },
  );

  try {
    const body = await readJsonBody(req);
    const result = await clientReportLogic(supabase, deviceKey, body);
    return result.ok ? json(result) : errorJson(String(result.error), (result as any).status ?? 400);
  } catch (err) {
    return errorJson(err instanceof Error ? err.message : 'Erro interno.', 500);
  }
});
```

- [ ] **Step 5: Run test to verify it passes**

Run: `deno test --allow-net supabase/functions/client-report/_logic_test.ts` (workdir: `TMT`)
Expected: PASS — "5 passed | 0 failed".

- [ ] **Step 6: Commit**

Run: `git add TMT/supabase/functions/client-report; git commit -m "feat(supabase): client-report edge function (fill, exit, snapshot)"`
Expected: commit created.

---

### Task 7 (OPERATOR GATE): Capture TMT baseline (remote schema + orphan functions)

Spec §4.1 prerequisite: fetch the existing remote supabase state so the union repo has a complete, rebuildable snapshot before we add the copy-trading schema. Runs against the live project, so it needs the repo owner to authenticate (interactive).

**Files produced:**
- `TMT/supabase/migrations/<date>_remote_base.sql` (or similar, created by `db pull`)
- `TMT/supabase/functions/<admin-manage|close-signals|generate-signal|stripe-checkout|whatsapp-auth|ai-support>/…` (pulled orphan functions)
- `TMT/supabase/.env` (function secrets, **gitignored** — never committed)

- [ ] **Step 1 (OPERATOR GATE): Login (first time only)**

Run: `supabase login` (workdir: `TMT`)
Expected: browser token flow completes; CLI reports authenticated.

- [ ] **Step 2 (OPERATOR GATE): Link the TMT project**

Run: `supabase link --project-ref zwxplzdadgtiohnuotlu` (workdir: `TMT`)
Expected: "Finished supabase link."

- [ ] **Step 3 (OPERATOR GATE): Pull the remote base schema**

Run: `supabase db pull` (workdir: `TMT`)
Expected: creates a migration file under `supabase/migrations/` with a `create table`/`create schema` snapshot of every existing TMT table. Do not let the tool delete existing migration files (`--schema public` behavior is fine; keep the default).

- [ ] **Step 4 (OPERATOR GATE): Pull the orphan edge functions + secrets**

Run: `supabase functions pull --include-secrets` (workdir: `TMT`)
Expected: `supabase/functions/<name>/index.ts` for each deployed function; secrets written to `supabase/.env`. Add `.env` to `TMT/.gitignore` if the repo does not already ignore it — secrets must never be committed.

- [ ] **Step 5: Commit the baseline**

Run: `git add TMT/supabase/migrations TMT/supabase/functions; git commit -m "chore(supabase): capture remote baseline (schema + orphan functions)"` (workdir: repo root)
Expected: commit created; `.env` NOT staged (confirm with `git status --short` — only migration + function files).

- [ ] **Step 6: Sanity — existing TMT tables now present**

Run: `Select-String -Path "TMT\supabase\migrations\*.sql" -Pattern "profiles", "subscriptions" | Where-Object { $_.Line -match "create table" } | Select-Object -Unique` (workdir: repo root)
Expected: at least one match each for `profiles`/`subscriptions` (or the TMT tables actually present) — proves the base schema is committed before copy-trading migrations are written.

---

### Task 8: Database migrations (4 tables) + RLS

Creates the schema the edge functions write to. Applied to the remote project (operator gate) at the end of this task. The project is already linked (Task 7 Step 2).

**Files:**
- Create: `TMT/supabase/migrations/20260917000000_mt5_accounts.sql`
- Create: `TMT/supabase/migrations/20260917001000_copy_sessions.sql`
- Create: `TMT/supabase/migrations/20260917002000_copy_trades.sql`
- Create: `TMT/supabase/migrations/20260917003000_executions.sql`

- [ ] **Step 1: Write `mt5_accounts` migration**

`TMT/supabase/migrations/20260917000000_mt5_accounts.sql`:
```sql
create table if not exists public.mt5_accounts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  broker text not null default 'MT5',
  mt5_login text not null,
  account_name text,
  server text not null,
  is_demo boolean not null default true,
  status text not null default 'pending' check (status in ('pending', 'verified', 'revoked')),
  device_key_hash text unique,
  balance double precision,
  equity double precision,
  last_seen_at timestamptz,
  verified_at timestamptz,
  created_at timestamptz not null default now()
);

create index if not exists mt5_accounts_user_idx on public.mt5_accounts (user_id);
create index if not exists mt5_accounts_status_idx on public.mt5_accounts (status);

alter table public.mt5_accounts enable row level security;

create policy "users read own mt5_accounts"
  on public.mt5_accounts for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "users insert own mt5_accounts"
  on public.mt5_accounts for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy "users update own mt5_accounts"
  on public.mt5_accounts for update
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "service_role manage mt5_accounts"
  on public.mt5_accounts for all
  to service_role
  using (true)
  with check (true);
```

- [ ] **Step 2: Write `copy_sessions` migration**

`TMT/supabase/migrations/20260917001000_copy_sessions.sql`:
```sql
create table if not exists public.copy_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  mt5_account_id uuid not null references public.mt5_accounts(id) on delete cascade,
  plan_tier text not null default 'free',
  status text not null default 'active' check (status in ('active', 'paused', 'stopped')),
  risk_multiplier double precision not null default 1.0,
  max_lots double precision not null default 1.0,
  kill_switch boolean not null default false,
  started_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists copy_sessions_account_idx on public.copy_sessions (mt5_account_id);
create index if not exists copy_sessions_user_idx on public.copy_sessions (user_id);

alter table public.copy_sessions enable row level security;

create policy "users read own copy_sessions"
  on public.copy_sessions for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "users insert own copy_sessions"
  on public.copy_sessions for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy "users update own copy_sessions"
  on public.copy_sessions for update
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "service_role manage copy_sessions"
  on public.copy_sessions for all
  to service_role
  using (true)
  with check (true);
```

- [ ] **Step 3: Write `copy_trades` migration**

`TMT/supabase/migrations/20260917002000_copy_trades.sql`:
```sql
create table if not exists public.copy_trades (
  id uuid primary key default gen_random_uuid(),
  master_trade_id text unique,
  session_id uuid references public.copy_sessions(id) on delete cascade,
  symbol text not null,
  direction text not null check (direction in ('BUY', 'SELL')),
  entry_price double precision not null,
  stop_loss double precision,
  take_profit double precision,
  lots_master double precision,
  status text not null default 'pending' check (status in ('pending', 'executed', 'skipped', 'expired')),
  expires_at timestamptz,
  created_at timestamptz not null default now()
);

create index if not exists copy_trades_status_expiry_idx on public.copy_trades (status, expires_at);

alter table public.copy_trades enable row level security;

create policy "service_role manage copy_trades"
  on public.copy_trades for all
  to service_role
  using (true)
  with check (true);
```

- [ ] **Step 4: Write `executions` migration**

`TMT/supabase/migrations/20260917003000_executions.sql`:
```sql
create table if not exists public.executions (
  id uuid primary key default gen_random_uuid(),
  copy_trade_id uuid references public.copy_trades(id) on delete set null,
  mt5_account_id uuid not null references public.mt5_accounts(id) on delete cascade,
  ticket text not null,
  entry_price double precision,
  exit_price double precision,
  lots double precision,
  pnl double precision,
  outcome text check (outcome in ('tp', 'sl', 'manual')),
  entry_filled_at timestamptz,
  exit_filled_at timestamptz,
  closed_at timestamptz,
  created_at timestamptz not null default now()
);

create unique index executions_trade_ticket_idx on public.executions (copy_trade_id, ticket);
create index executions_account_idx on public.executions (mt5_account_id);

alter table public.executions enable row level security;

create policy "users read own executions"
  on public.executions for select
  to authenticated
  using (exists (
    select 1 from public.mt5_accounts a
    where a.id = executions.mt5_account_id
      and a.user_id = (select auth.uid())
  ));

create policy "service_role manage executions"
  on public.executions for all
  to service_role
  using (true)
  with check (true);
```

- [ ] **Step 5: Static check of the four migration files (no DB required)**

Run: `Select-String -Path "TMT\supabase\migrations\20260917*.sql" -Pattern "create table if not exists public.mt5_accounts", "create table if not exists public.copy_sessions", "create table if not exists public.copy_trades", "create table if not exists public.executions"` (workdir: repo root)
Expected: four lines, one per table — the copy-trading migrations exist. Full SQL verification happens on push (Step 6).

- [ ] **Step 6 (OPERATOR GATE): Push migrations**

Run: `supabase db push` (workdir: `TMT`)
Expected: applies pending migrations; output ends with "Applied N migrations" (N includes the baseline from Task 7 plus your 4 new files). No destructive prompt against the production database — confirm before accepting any "breaking changes" warning.

- [ ] **Step 7: Commit**

Run: `git add TMT/supabase/migrations/20260917*; git commit -m "feat(supabase): copy-trading schema (mt5_accounts, copy_sessions, copy_trades, executions) + RLS"`
Expected: commit created.

---

### Task 9 (OPERATOR GATE): Deploy edge functions + set secrets

Deploys the four functions to the linked project and sets the `MASTER_EA_KEY` secret the master EA will use.

**Files:** none (deployment)

- [ ] **Step 1: Deploy functions**

Run: `supabase functions deploy account-verify master-push client-fetch-pending client-report` (workdir: `TMT`)
Expected: four "Finished deploying" lines with public URLs (`.../functions/v1/<name>`).

- [ ] **Step 2: Set the master secret**

Run: `supabase secrets set MASTER_EA_KEY=<random-long-string>` (workdir: `TMT`)
Expected: "Secrets are updated."

- [ ] **Step 3: Smoke-test `master-push` auth rejection (negative)**

Run (PowerShell, using `curl.exe` — present on Windows; it prints the HTTP status without throwing on 4xx):
```powershell
curl.exe -s -o NUL -w "%{http_code}" -X POST https://zwxplzdadgtiohnuotlu.supabase.co/functions/v1/master-push -H "Content-Type: application/json" -d "{}"
```
Expected: `401`.

- [ ] **Step 4: Smoke-test `account-verify` auth rejection (negative)**

With an anon key as Bearer there is no user JWT, so the function short-circuits at the session gate (never reaching validation) — this proves the auth layer blocks anon traffic. Run:
```powershell
$env:TEST_ANON_KEY = "<anon key from TMT supabase config>"
curl.exe -s -w "`nHTTP:%{http_code}" -X POST https://zwxplzdadgtiohnuotlu.supabase.co/functions/v1/account-verify -H "Content-Type: application/json" -H "Authorization: Bearer $env:TEST_ANON_KEY" -d '{"mt5_login":"1","server":"x"}'
```
Expected: body `{"error":"Sessão inválida."}` and `HTTP:400`. (This is the gate; the "mt5_login e server são obrigatórios." validation path requires a real user JWT and is covered by the Deno tests in Task 3.)

- [ ] **Step 5: Commit**

No files changed (secrets are not committed). Confirm clean: `git status --short` → empty.

---

## Definition of Done (Plan 1)

- [ ] Union committed (Task 0)
- [ ] Deno installed (Task 1)
- [ ] Shared helpers + tests green (Task 2)
- [ ] `account-verify`, `master-push`, `client-fetch-pending`, `client-report` implemented and Deno-tested green (Tasks 3–6)
- [ ] Remote baseline captured and committed: `db pull` + orphan functions (Task 7)
- [ ] 4 migrations written and pushed to remote (Task 8)
- [ ] Functions deployed + `MASTER_EA_KEY` set + negative smoke tests pass (Task 9)

**Deferred to later plans (not in this plan):** MQL5 master/client EAs, TMT mobile screens, operator web dashboard, real metrics computation, E2E demo trade.