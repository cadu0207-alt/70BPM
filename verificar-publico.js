#!/usr/bin/env node
// Trava de segurança e qualidade: o data.json é PÚBLICO (repositório + GitHub Pages). Falha (exit 1) se ele
// contiver nº de REDS ou campos de endereço — esses dados ficam só no Supabase (tabela
// `dados_restritos`, leitura apenas por PPVD aprovado). Criado em 2026-10-09 depois de achar
// 873 ocorrências de violência doméstica com rua e número da casa no arquivo público.
//
// Uso:  node verificar-publico.js [caminho/do/data.json]
// Roda automaticamente no pre-commit local (ver pipeline/README.md).
const fs = require('fs');
const arquivo = process.argv.slice(2).find(a => !a.startsWith('--')) || 'data.json';
const texto = fs.readFileSync(arquivo, 'utf8');
const problemas = [];

const reds = new Set(texto.match(/20\d\d-\d{9}-\d{3}/g) || []);
if (reds.size) problemas.push(`${reds.size} nº(s) de REDS no arquivo (ex.: ${[...reds][0]})`);

const CAMPOS_ENDERECO = new Set(['l', 'nu', 'logradouro', 'numero', 'endereco', 'rua', 'latitude', 'longitude']);
const achados = new Set();
(function varrer(o, caminho) {
  if (Array.isArray(o)) { o.slice(0, 50).forEach(v => varrer(v, caminho + '[]')); }
  else if (o && typeof o === 'object') {
    for (const k of Object.keys(o)) {
      if (CAMPOS_ENDERECO.has(k.toLowerCase())) achados.add(caminho + '.' + k);
      varrer(o[k], caminho + '.' + k);
    }
  }
})(JSON.parse(texto), '');
if (achados.size) problemas.push(`campo(s) de endereço: ${[...achados].slice(0, 4).join(', ')}`);

// Acento quebrado (UTF-8 lido como latin-1: "INVÃ\u0081LIDO"). Pegou 643 textos em 2026-10-09.
const quebrados = new Set(texto.match(/[\u00c3\u00c2\u00e3\u00e2][\u0080-\u00bf]/g) || []);
if (quebrados.size) problemas.push(`texto com acento quebrado (${quebrados.size} padrão(ões), ex.: ${JSON.stringify([...quebrados][0])}) — leitura do CSV na codificação errada`);

if (problemas.length) {
  console.error('✖ BLOQUEADO — ' + arquivo + ' tem dado restrito num arquivo público:');
  problemas.forEach(p => console.error('   - ' + p));
  console.error('Rode a rotina pelo pipeline (publicar_restrito.py gera o data.json público sem esses blocos).');
  process.exit(1);
}
console.log('✔ ' + arquivo + ': sem REDS, sem campos de endereço e sem acento quebrado (seguro pra publicar).');

// Varredura do REPOSITÓRIO inteiro (arquivos versionados): o repositório é público, então nº de REDS
// real em comentário, teste ou documentação também vaza. Nº fictício de teste usa 000000 (ex.: 2026-000000123-001).
// Ativada com --repo (o npm test usa).
if (process.argv.includes('--repo')) {
  const { execSync } = require('child_process');
  const lista = execSync('git ls-files', { encoding: 'utf8' }).split('\n').filter(Boolean);
  const ext = /\.(js|mjs|ts|py|md|html|json|yml|yaml|txt|webmanifest)$/i;
  const vazou = [];
  for (const f of lista) {
    if (f === 'data.json' || !ext.test(f) || f === 'package-lock.json') continue;
    let t; try { t = fs.readFileSync(f, 'utf8'); } catch { continue; }
    const m = (t.match(/20\d\d-\d{9}-\d{3}/g) || []).filter(r => !/^20\d\d-0{6}\d{3}-/.test(r));
    if (m.length) vazou.push(f + ' (' + m.length + ')');
  }
  if (vazou.length) {
    console.error('✖ BLOQUEADO — nº de REDS real em arquivo do repositório público (use 2026-000000NNN-001 nos testes):');
    vazou.forEach(v => console.error('   - ' + v));
    process.exit(1);
  }
  console.log('✔ repositório: nenhum nº de REDS real nos arquivos versionados.');
}
