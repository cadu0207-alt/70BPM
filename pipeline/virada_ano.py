#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
virada_ano.py — encerra 2026 e inicia 2027 no painel do 70º BPM (plano da virada, 22/12/2026).

Decisões do Eduardo (22/12/2026): metas de 2027 = metas de 2026; o painel mostra 2026 FECHADO até o
primeiro export de 2027; casos de VD de 2026 ainda abertos (de agosto em diante) continuam na Auditoria.

O que faz:
  1. CONGELA 2026: copia data.json, data_completo.json e data_restrito.json para *_2026.json (nunca sobrescreve).
  2. CRIA 2027: parte do data_completo de 2026, MANTÉM metas (meta_*, total_meta_*), nomes, população, tiers e
     rótulos, e ZERA tudo que é realizado/contagem/lista. Grava "ano": 2027. A primeira rotina de 2027
     (aggregate.py + driver_grave.py) reconstrói os blocos a partir dos exports de 2027.
  3. ARRASTA a VD de 2026 de agosto a dezembro (ocorrências com y=2026) para a Auditoria de 2027.

Uso (na pasta BASE_DADOS_70BPM):
  py -3.14 virada_ano.py                  SIMULAÇÃO: não mexe em nada; grava a prévia em virada_simulacao/ e confere a estrutura
  py -3.14 virada_ano.py --executar       faz de verdade (congela 2026, grava os arquivos de 2027). NÃO envia nada ao Supabase.
  py -3.14 virada_ano.py --arquivar-supabase-2026   envia o restrito de 2026 ao Supabase sob chaves "<bloco>_2026" (precisa do token; só com ok do Eduardo)
"""
import copy, json, os, shutil, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
ANO_ANTIGO, ANO_NOVO = 2026, 2027
# chaves que nunca se zeram (metas e identificação)
MANTER = {'nome', 'pop', 'tier', 'meses', 'municipios_ordem', 'dias', 'faixas', 'rotulos', 'ano'}


def _numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def zerar(obj, chave=''):
    """Devolve cópia de `obj` com contagens zeradas e listas de ocorrências vazias, mantendo metas e identificação."""
    if chave in MANTER or chave.startswith('meta') or chave.startswith('total_meta'):
        return copy.deepcopy(obj)
    if isinstance(obj, dict):
        return {k: zerar(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        if obj and all(_numero(x) for x in obj):
            return [0] * len(obj)
        if obj and all(isinstance(x, dict) and 'nome' in x for x in obj):
            return [zerar(x) for x in obj]       # lista de municípios/linhas identificadas: mantém a estrutura
        return []                                  # ocorrências, semanas, [[bairro, n]], textos de detalhe...
    if _numero(obj):
        return 0
    return obj                                     # texto, booleano, None


def estrutura(obj, caminho=''):
    """Conjunto de caminhos de chaves de dicionário (para comparar a forma dos dois anos)."""
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            c = f'{caminho}.{k}'
            out.add(c)
            out |= estrutura(v, c)
    elif isinstance(obj, list):
        for x in obj:
            if isinstance(x, dict) and 'nome' in x:
                out |= estrutura(x, caminho + '[]')
                break
    return out


def arrastar_vd(ocorrencias_antigas, ano_antigo=ANO_ANTIGO):
    """VD de agosto a dezembro do ano antigo, com y=<ano antigo>, por município (para a Auditoria do ano novo)."""
    out = {}
    for cidade, lista in (ocorrencias_antigas or {}).items():
        manter = [dict(o, y=ano_antigo) for o in lista if o.get('m', 0) >= 8]
        if manter:
            out[cidade] = manter
    return out


def montar_novo(completo_antigo):
    novo = zerar(completo_antigo)
    novo['ano'] = ANO_NOVO
    vd_antiga = (completo_antigo.get('violencia_domestica') or {}).get('ocorrencias') or {}
    if 'violencia_domestica' in novo:
        novo['violencia_domestica']['ocorrencias'] = arrastar_vd(vd_antiga)
    return novo


def carregar_json(nome):
    return json.load(open(os.path.join(AQUI, nome), encoding='utf-8'))


def principal(argv):
    executar = '--executar' in argv
    import publicar_restrito as pr
    if '--arquivar-supabase-2026' in argv:
        token = pr._token()
        if not token:
            raise SystemExit('Sem token em ~/.70bpm/pipeline_token.txt.')
        antigo = carregar_json('data_completo_2026.json') if os.path.exists(os.path.join(AQUI, 'data_completo_2026.json')) else carregar_json('data_completo.json')
        _, restrito = pr.separar(antigo)
        for bloco, conteudo in restrito.items():
            tam = pr._enviar(bloco + '_2026', conteudo, token)
            print(f'  enviado {bloco}_2026 ({tam} bytes)')
        return 0
    antigo = carregar_json('data_completo.json')
    ano_atual = int(antigo.get('ano') or ANO_ANTIGO)
    if ano_atual != ANO_ANTIGO:
        raise SystemExit(f'data_completo.json já está em {ano_atual}; nada a fazer (a virada só vale de {ANO_ANTIGO} para {ANO_NOVO}).')
    for nome in ('data_2026.json', 'data_completo_2026.json', 'data_restrito_2026.json'):
        if executar and os.path.exists(os.path.join(AQUI, nome)):
            raise SystemExit(f'{nome} já existe: 2026 já foi congelado. Não vou sobrescrever.')
    novo = montar_novo(antigo)
    publico, restrito = pr.separar(novo)
    falta = sorted(estrutura(antigo) - estrutura(novo)); sobra = sorted(estrutura(novo) - estrutura(antigo) - {'.ano'})  # o campo ano é o único acréscimo esperado
    arrastadas = sum(len(v) for v in (novo.get('violencia_domestica') or {}).get('ocorrencias', {}).values())
    metas_iguais = all(json.dumps(antigo[b].get(k)) == json.dumps(novo[b].get(k)) for b in ('mv', 'armas', 'pog', 'cavaloaco', 'polcid') for k in ('total_meta_mes', 'total_meta_acum'))
    print(f'Antigo: {ANO_ANTIGO} · Novo: {ANO_NOVO}')
    print(f'Estrutura: {len(estrutura(antigo))} caminhos em 2026; faltando em 2027: {len(falta)}; a mais em 2027: {len(sobra)}')
    for c in (falta + sobra)[:15]:
        print('   ', c)
    print(f'Metas totais iguais nos blocos conferidos: {"SIM" if metas_iguais else "NÃO"}')
    print(f'VD arrastada de ago–dez/2026 para a Auditoria de 2027: {arrastadas} ocorrência(s)')
    if falta or sobra or not metas_iguais:
        raise SystemExit('A estrutura de 2027 não bate com a de 2026: parei antes de gravar.')
    if not executar:
        pasta = os.path.join(AQUI, 'virada_simulacao'); os.makedirs(pasta, exist_ok=True)
        for nome, d in (('data_completo_2027.json', novo), ('data_2027.json', publico), ('data_restrito_2027.json', restrito)):
            json.dump(d, open(os.path.join(pasta, nome), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        print('SIMULAÇÃO: nada foi alterado. Prévia em virada_simulacao/ (confira com validate-data.js e verificar-publico.js). Para valer: --executar')
        return 0
    # 1) congelar 2026 (com ano gravado dentro)
    for origem, destino in (('data.json', 'data_2026.json'), ('data_completo.json', 'data_completo_2026.json'), ('data_restrito.json', 'data_restrito_2026.json')):
        d = carregar_json(origem); d['ano'] = ANO_ANTIGO
        json.dump(d, open(os.path.join(AQUI, destino), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        print('congelado:', destino)
    # 2) gravar 2027 (data_completo, data.json público, data_restrito) — só local, sem Supabase
    pr.salvar(novo, enviar=False)
    print('2027 iniciado: data_completo.json, data.json e data_restrito.json gravados (local). Nada foi enviado ao Supabase.')
    return 0


if __name__ == '__main__':
    sys.exit(principal(sys.argv[1:]))
