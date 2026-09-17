export type Row = Record<string, unknown>;

type Filters = { c: string; v?: unknown; op?: string; notVal?: unknown }[];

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