#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ano_ref.py — trava de coerência de ANO da rotina (virada 2026 -> 2027, plano de 22/12/2026).

O painel guarda UM ano por vez (campo `ano` do data_completo.json/data.json; sem o campo = 2026).
Nenhum agregador filtra o ano do fato: se um export trouxer fatos de outro ano, os meses se misturam
ou o ano inteiro é sobrescrito. Esta trava confere o ano de TODOS os exports usados ANTES de a rotina
mexer em qualquer número e PARA se algum não for do ano esperado.

Uso nos scripts:  ano_ref.exigir(data, BASE_ENTRADA)   (no começo do main; grava data['ano'])
Fechar 2026 depois de o relógio virar:  python aggregate.py --ano 2026   (e igual no driver_grave.py)
Passar por cima (só com motivo, escrevendo no CONTEXTO):  --ignorar-ano
"""
import csv, glob, io, os, re, sys, collections

ANO_PADRAO = 2026
# pasta de entrada -> (descrição). Só confere as que existirem e tiverem CSV.
PASTAS = ['MV', 'CVPE', 'CVPA', 'FURTO RURAL', 'ARMAS DE FOGO', 'Cavalo de aço', 'Rolezinho', 'Padrinhos da Escola',
          'SAQUE SEGURO', 'POG E PPAG', 'Polícia, Cidadão e Empresa', 'IDOB', 'TODOS OS B.O', 'TODOS OS B.O.S', 'TODOS OS RAT']
_RE_ANO = re.compile(r'(?<!\d)(20\d\d)(?!\d)')


def _arg(nome):
    return nome in sys.argv


def _valor_arg(nome):
    if nome in sys.argv:
        i = sys.argv.index(nome)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return None


def ano_esperado(data):
    """Ano pedido por --ano, senão data['ano'], senão 2026."""
    pedido = _valor_arg('--ano')
    if pedido:
        return int(pedido)
    try:
        return int(data.get('ano') or ANO_PADRAO)
    except (TypeError, ValueError):
        return ANO_PADRAO


def anos_do_arquivo(caminho):
    """Conta os anos dos FATOS do export. Devolve Counter (vazio se não achar coluna de data)."""
    raw = open(caminho, 'rb').read()
    for enc in ('utf-8-sig', 'cp1252'):
        try:
            texto = raw.decode(enc)
            break
        except UnicodeDecodeError:
            texto = None
    if texto is None:
        return collections.Counter()
    primeira = texto[:3000]
    sep = ';' if primeira.count(';') >= primeira.count(',') else ','
    leitor = csv.reader(io.StringIO(texto, newline=''), delimiter=sep)
    try:
        cab = next(leitor)
    except StopIteration:
        return collections.Counter()
    nomes = [c.strip().lstrip('\ufeff') for c in cab]
    col = next((i for i, c in enumerate(nomes) if c.upper() == 'ANO_FATO'), None)
    if col is None:
        col = next((i for i, c in enumerate(nomes) if 'DATA' in c.upper() and 'FATO' in c.upper()), None)
    if col is None:
        return collections.Counter()
    cont = collections.Counter()
    for linha in leitor:
        if col < len(linha):
            m = _RE_ANO.search(linha[col])
            if m:
                cont[int(m.group(1))] += 1
    return cont


def problemas(ano, base_entrada):
    """Lista de textos: um por export mais novo de cada pasta que NÃO seja inteiro do ano esperado."""
    out = []
    for pasta in PASTAS:
        arquivos = glob.glob(os.path.join(base_entrada, pasta, '*.csv'))
        if not arquivos:
            continue
        mais_novo = max(arquivos, key=os.path.getmtime)
        cont = anos_do_arquivo(mais_novo)
        total = sum(cont.values())
        if not total:
            continue  # sem linhas ou sem coluna de data: não dá para julgar
        fora = {a: n for a, n in cont.items() if a != ano}
        if fora:
            resumo = ', '.join(f'{a}: {n}' for a, n in sorted(cont.items()))
            out.append(f'{pasta}/{os.path.basename(mais_novo)} tem fatos de outro ano ({resumo}); o painel está em {ano}')
    return out


def exigir(data, base_entrada):
    """Confere o ano de todos os exports e grava data['ano']. Para a rotina (SystemExit) se algum export for de outro ano."""
    ano = ano_esperado(data)
    if _arg('--ignorar-ano'):
        print(f'ATENÇÃO: --ignorar-ano; trava de ano desligada (ano do painel: {ano})')
    else:
        achados = problemas(ano, base_entrada)
        if achados:
            msg = [f'ROTINA PARADA PELA TRAVA DE ANO (painel em {ano}). Nada foi alterado.'] + ['  - ' + a for a in achados]
            msg.append('Suba os exports do ano certo (ou, no fechamento do ano antigo, rode com --ano <ano>). Só use --ignorar-ano com motivo registrado.')
            raise SystemExit('\n'.join(msg))
    data['ano'] = ano
    return ano
