"""Copia os scripts do pipeline da pasta do Drive para esta pasta (espelho versionado).

Uso (na raiz do repositório):  python pipeline/sincronizar_do_drive.py
A versão que roda de verdade é a do Drive; este espelho só existe pra ter histórico no git.
"""
import filecmp, os, shutil, sys

DRIVE = os.environ.get('BASE_DADOS_70BPM', '')  # defina a variável de ambiente BASE_DADOS_70BPM com a pasta do Drive
AQUI = os.path.dirname(os.path.abspath(__file__))
ARQUIVOS = ['ano_ref.py', 'virada_ano.py', 'gera_idob.py', 'aggregate.py', 'aggregate_grave.py', 'driver_grave.py', 'publicar_restrito.py', 'ajustes_manuais.py', 'leitura_csv.py']

if not os.path.isdir(DRIVE):
    sys.exit('Defina a variável de ambiente BASE_DADOS_70BPM com a pasta do Drive (achada: ' + repr(DRIVE) + ')')

for nome in ARQUIVOS:
    origem, destino = os.path.join(DRIVE, nome), os.path.join(AQUI, nome)
    if not os.path.exists(origem):
        print('FALTA no Drive:', nome); continue
    if os.path.exists(destino) and filecmp.cmp(origem, destino, shallow=False):
        print('igual     :', nome)
    else:
        shutil.copyfile(origem, destino)
        print('atualizado:', nome)
