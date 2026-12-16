// Consulta SOMENTE DE LEITURA da Violência Doméstica para um relatório externo autorizado.
// Só aceita GET com a chave no cabeçalho x-chave; as cidades permitidas ficam no registro da chave (tabela leitura_tokens).
// Para cortar o acesso: update leitura_tokens set ativo = false where nome = '...';
// O campo ppvd_visitas.token NUNCA é devolvido: ele permite responder a visita, ou seja, gravar.
import { createClient } from 'npm:@supabase/supabase-js@2';

const db = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });

const norm = (s: unknown) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/\s*-\s*MG\s*$/i, '').trim().toUpperCase();
const resposta = (corpo: unknown, status = 200) =>
  new Response(JSON.stringify(corpo), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });

async function sha256(texto: string) {
  const b = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(texto));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, '0')).join('');
}

// o PostgREST devolve no máximo 1000 linhas por vez
async function tudo(consulta: () => any) {
  const linhas: any[] = [];
  for (let de = 0; ; de += 1000) {
    const { data, error } = await consulta().range(de, de + 999);
    if (error) throw error;
    linhas.push(...data);
    if (data.length < 1000) return linhas;
  }
}

Deno.serve(async (req) => {
  if (req.method !== 'GET') return resposta({ erro: 'Somente consulta (GET).' }, 405);
  const chave = req.headers.get('x-chave') ?? '';
  if (chave.length < 32) return resposta({ erro: 'Chave ausente ou inválida.' }, 401);
  try {
    const { data: acesso, error } = await db.from('leitura_tokens').select('id, municipios, ativo, expira_em').eq('token_hash', await sha256(chave)).maybeSingle();
    if (error) throw error;
    if (!acesso || !acesso.ativo || (acesso.expira_em && new Date(acesso.expira_em) < new Date())) return resposta({ erro: 'Chave ausente ou inválida.' }, 401);

    const cidades = new Set<string>(acesso.municipios.map(norm));
    const casos = (await tudo(() => db.from('ppvd_casos').select('*').eq('modalidade', 'violencia_domestica').order('id')))
      .filter((c) => cidades.has(norm(c.municipio)));

    const visitas: any[] = [];
    const ids = casos.map((c) => c.id);
    for (let i = 0; i < ids.length; i += 100) {
      const parte = await tudo(() => db.from('ppvd_visitas').select('*').in('caso_id', ids.slice(i, i + 100)).order('id'));
      visitas.push(...parte.map(({ token: _token, ...v }) => v));
    }

    const { data: base, error: e2 } = await db.from('dados_restritos').select('conteudo').eq('chave', 'violencia_domestica').maybeSingle();
    if (e2) throw e2;
    const ocorrencias = Object.fromEntries(Object.entries(base?.conteudo?.ocorrencias ?? {}).filter(([cidade]) => cidades.has(norm(cidade))));
    const nOcorrencias = Object.values(ocorrencias).reduce((a: number, l: any) => a + l.length, 0);

    // sem registro do acesso, não entrega os dados
    const { error: e3 } = await db.from('leitura_acessos').insert({ token_id: acesso.id, casos: casos.length, visitas: visitas.length, ocorrencias: nOcorrencias });
    if (e3) throw e3;

    return resposta({ gerado_em: new Date().toISOString(), municipios: [...cidades], casos, visitas, ocorrencias });
  } catch (e) {
    console.error('vd-leitura', e);
    return resposta({ erro: 'Falha ao consultar.' }, 500);
  }
});
