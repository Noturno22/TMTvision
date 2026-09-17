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