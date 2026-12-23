#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gera_idob.py — monta o arquivo da Boemia/IDOB que o driver_grave lê (regra corrigida em 18/12/2026).

O export da pasta IDOB vem sempre ESTREITO (só Y15030/Y15099). A Boemia completa sai do TODOS OS RAT:
linhas com NOME_OPERACAO (já com .strip()) em ('OPERACAO BOEMIA', 'BOEMIA') e ANO_FATO == ano do painel,
mais as linhas do export cru da pasta IDOB (mesmo filtro) cujo NUMERO_RAT ainda não está no RAT geral.
Grava entrada/IDOB/IDOB_filtrado_do_RAT_geral_AAAAMMDD.csv (tem de ser o MAIS NOVO da pasta).

Uso (na pasta BASE_DADOS_70BPM):
  py -3.14 gera_idob.py                gera para o ano do painel (data_completo.json['ano'], padrão 2026)
  py -3.14 gera_idob.py --ano 2026     fecha um ano específico
  py -3.14 gera_idob.py --seco         só conta e compara; não grava
"""
import csv, datetime, glob, io, json, os, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
ENTRADA = os.path.join(AQUI, 'entrada')
OPERACOES = ('OPERACAO BOEMIA', 'BOEMIA')


def _ler(caminho):
    raw = open(caminho, 'rb').read()
    try:
        texto = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        texto = raw.decode('cp1252')
    leitor = csv.DictReader(io.StringIO(texto, newline=''), delimiter=';')
    return leitor.fieldnames, list(leitor)


def _mais_novo(pasta, excluir_prefixo=None):
    arqs = [f for f in glob.glob(os.path.join(ENTRADA, pasta, '*.csv'))
            if not (excluir_prefixo and os.path.basename(f).startswith(excluir_prefixo))]
    return max(arqs, key=os.path.getmtime) if arqs else None


def _boemia(linhas, ano):
    return [r for r in linhas if (r.get('NOME_OPERACAO') or '').strip() in OPERACOES and (r.get('ANO_FATO') or '').strip() == str(ano)]


def principal(argv):
    ano = None
    if '--ano' in argv:
        ano = int(argv[argv.index('--ano') + 1])
    if ano is None:
        try:
            ano = int(json.load(open(os.path.join(AQUI, 'data_completo.json'), encoding='utf-8')).get('ano') or 2026)
        except FileNotFoundError:
            ano = 2026
    rat = _mais_novo('TODOS OS RAT')
    cru = _mais_novo('IDOB', excluir_prefixo='IDOB_filtrado')
    if not rat:
        raise SystemExit('Sem export em entrada/TODOS OS RAT.')
    cab, linhas_rat = _ler(rat)
    base = _boemia(linhas_rat, ano)
    tem = {r.get('NUMERO_RAT') for r in base}
    extra = []
    if cru:
        _, linhas_cru = _ler(cru)
        extra = [r for r in _boemia(linhas_cru, ano) if r.get('NUMERO_RAT') not in tem]
    todas = base + extra
    print(f'ano {ano}: RAT geral {os.path.basename(rat)} -> {len(base)} linhas Boemia; export IDOB cru {os.path.basename(cru) if cru else "-"} acrescenta {len(extra)}; total {len(todas)}')
    if not todas:
        raise SystemExit('Nenhuma linha de Boemia para esse ano: não gravei nada.')
    if '--seco' in argv:
        return 0
    saida = os.path.join(ENTRADA, 'IDOB', f'IDOB_filtrado_do_RAT_geral_{datetime.date.today():%Y%m%d}.csv')
    with open(saida, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cab, delimiter=';', lineterminator='\n')
        w.writeheader()
        w.writerows(todas)
    print('gravado:', saida)
    return 0


if __name__ == '__main__':
    sys.exit(principal(sys.argv[1:]))
