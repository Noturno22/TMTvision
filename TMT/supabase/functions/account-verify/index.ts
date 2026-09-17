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