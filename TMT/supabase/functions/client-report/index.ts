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