import os
import json
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect,
    url_for, jsonify, send_file, flash
)
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
UPLOAD_DIR = os.path.join(DATA_DIR, 'uploads')
OUTPUT_DIR = os.path.join(DATA_DIR, 'outputs')
ESTADO_PATH = os.path.join(DATA_DIR, 'estado.json')

for d in (DATA_DIR, UPLOAD_DIR, OUTPUT_DIR):
    os.makedirs(d, exist_ok=True)

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-only-change-me')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB


# ---------------------------------------------------------------------------
# Estado da contagem (persistência simples em JSON, sem banco de dados)
# ---------------------------------------------------------------------------

def estado_existe():
    return os.path.exists(ESTADO_PATH)


def carregar_estado():
    if not estado_existe():
        return None
    with open(ESTADO_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)


def salvar_estado(estado):
    with open(ESTADO_PATH, 'w', encoding='utf-8') as f:
        json.dump(estado, f, ensure_ascii=False, indent=2)


def importar_planilha(caminho_arquivo):
    """Lê a planilha de estoque existente e cria o estado inicial da contagem."""
    wb = load_workbook(caminho_arquivo, data_only=True)
    ws = wb.active

    # Descobre em quais colunas estão os campos, pelo cabeçalho (linha 1)
    cabecalhos = {}
    for cell in ws[1]:
        if cell.value is None:
            continue
        nome = str(cell.value).strip().lower()
        cabecalhos[nome] = cell.column

    def coluna(*nomes_possiveis):
        for nome in nomes_possiveis:
            if nome in cabecalhos:
                return cabecalhos[nome]
        return None

    col_codigo = coluna('código', 'codigo', 'cod', 'sku')
    col_produto = coluna('produto', 'descrição', 'descricao', 'nome', 'item')
    col_categoria = coluna('categoria', 'setor', 'categoria/setor')
    col_quantidade = coluna('quantidade', 'qtd', 'qtde', 'estoque')

    if col_produto is None:
        raise ValueError(
            'Não encontrei a coluna "Produto" na planilha. '
            'Confira se a primeira linha tem os cabeçalhos (ex: Código, Produto, Categoria, Quantidade).'
        )

    produtos = []
    for row_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        def valor(col):
            if col is None:
                return None
            return row[col - 1].value

        nome_produto = valor(col_produto)
        if nome_produto is None or str(nome_produto).strip() == '':
            continue

        codigo = valor(col_codigo)
        categoria = valor(col_categoria) or 'Sem categoria'
        qtd_anterior = valor(col_quantidade)
        try:
            qtd_anterior = float(qtd_anterior) if qtd_anterior is not None else 0
            if qtd_anterior == int(qtd_anterior):
                qtd_anterior = int(qtd_anterior)
        except (ValueError, TypeError):
            qtd_anterior = 0

        produtos.append({
            'id': row_idx,
            'codigo': str(codigo).strip() if codigo is not None else str(row_idx),
            'produto': str(nome_produto).strip(),
            'categoria': str(categoria).strip(),
            'quantidade_anterior': qtd_anterior,
            'quantidade_nova': None,
            'conferido': False,
        })

    if not produtos:
        raise ValueError('Nenhum produto encontrado na planilha.')

    estado = {
        'arquivo_origem': os.path.basename(caminho_arquivo),
        'importado_em': datetime.now().isoformat(timespec='seconds'),
        'produtos': produtos,
    }
    salvar_estado(estado)
    return estado


def resumo_geral(estado):
    produtos = estado['produtos']
    total = len(produtos)
    conferidos = [p for p in produtos if p['conferido']]
    nao_conferidos = [p for p in produtos if not p['conferido']]
    zerados = [p for p in produtos if p['conferido'] and (p['quantidade_nova'] or 0) == 0]
    return {
        'total': total,
        'conferidos': len(conferidos),
        'nao_conferidos': len(nao_conferidos),
        'zerados': len(zerados),
    }


def resumo_por_setor(estado):
    setores = {}
    for p in estado['produtos']:
        s = p['categoria']
        if s not in setores:
            setores[s] = {'nome': s, 'total': 0, 'conferidos': 0}
        setores[s]['total'] += 1
        if p['conferido']:
            setores[s]['conferidos'] += 1
    return sorted(setores.values(), key=lambda x: x['nome'].lower())


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    if not estado_existe():
        return redirect(url_for('upload'))
    return redirect(url_for('setores'))


@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST':
        arquivo = request.files.get('arquivo')
        if not arquivo or arquivo.filename == '':
            flash('Selecione um arquivo Excel (.xlsx) antes de enviar.')
            return redirect(url_for('upload'))
        if not arquivo.filename.lower().endswith(('.xlsx', '.xlsm')):
            flash('Envie um arquivo no formato .xlsx')
            return redirect(url_for('upload'))

        nome_seguro = secure_filename(arquivo.filename)
        caminho = os.path.join(UPLOAD_DIR, nome_seguro)
        arquivo.save(caminho)

        try:
            importar_planilha(caminho)
        except ValueError as e:
            flash(str(e))
            return redirect(url_for('upload'))

        return redirect(url_for('setores'))

    return render_template('upload.html', tem_estado=estado_existe())


@app.route('/setores')
def setores():
    estado = carregar_estado()
    if not estado:
        return redirect(url_for('upload'))
    return render_template(
        'setores.html',
        setores=resumo_por_setor(estado),
        resumo=resumo_geral(estado),
    )


@app.route('/contagem/<setor>')
def contagem(setor):
    estado = carregar_estado()
    if not estado:
        return redirect(url_for('upload'))

    produtos_setor = [p for p in estado['produtos'] if p['categoria'] == setor]
    if not produtos_setor:
        return redirect(url_for('setores'))

    proximo = next((p for p in produtos_setor if not p['conferido']), None)
    total = len(produtos_setor)
    conferidos = len([p for p in produtos_setor if p['conferido']])

    return render_template(
        'contagem.html',
        setor=setor,
        produto=proximo,
        total=total,
        conferidos=conferidos,
    )


@app.route('/contagem/salvar', methods=['POST'])
def salvar_contagem():
    dados = request.get_json(force=True)
    produto_id = dados.get('id')
    quantidade = dados.get('quantidade')
    setor = dados.get('setor')

    estado = carregar_estado()
    if not estado:
        return jsonify({'erro': 'Nenhuma contagem em andamento.'}), 400

    try:
        quantidade = float(quantidade)
        if quantidade == int(quantidade):
            quantidade = int(quantidade)
    except (TypeError, ValueError):
        return jsonify({'erro': 'Quantidade inválida.'}), 400

    if quantidade < 0:
        return jsonify({'erro': 'Quantidade não pode ser negativa.'}), 400

    encontrado = False
    for p in estado['produtos']:
        if p['id'] == produto_id:
            p['quantidade_nova'] = quantidade
            p['conferido'] = True
            encontrado = True
            break

    if not encontrado:
        return jsonify({'erro': 'Produto não encontrado.'}), 404

    salvar_estado(estado)

    produtos_setor = [p for p in estado['produtos'] if p['categoria'] == setor]
    proximo = next((p for p in produtos_setor if not p['conferido']), None)
    conferidos = len([p for p in produtos_setor if p['conferido']])
    total = len(produtos_setor)

    return jsonify({
        'ok': True,
        'setor_concluido': proximo is None,
        'proximo_produto': proximo,
        'conferidos': conferidos,
        'total': total,
    })


@app.route('/resumo')
def resumo():
    estado = carregar_estado()
    if not estado:
        return redirect(url_for('upload'))

    produtos = estado['produtos']
    zerados = [p for p in produtos if p['conferido'] and (p['quantidade_nova'] or 0) == 0]
    nao_conferidos = sorted(
        [p for p in produtos if not p['conferido']],
        key=lambda x: (x['categoria'], x['produto'])
    )

    return render_template(
        'resumo.html',
        resumo=resumo_geral(estado),
        zerados=zerados,
        nao_conferidos=nao_conferidos,
    )


@app.route('/gerar-excel')
def gerar_excel():
    estado = carregar_estado()
    if not estado:
        return redirect(url_for('upload'))

    wb = Workbook()
    ws = wb.active
    ws.title = 'Contagem'

    cabecalho = ['Código', 'Produto', 'Categoria', 'Estoque anterior', 'Nova contagem', 'Diferença', 'Status']
    ws.append(cabecalho)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = 'A2'

    for p in sorted(estado['produtos'], key=lambda x: (x['categoria'], x['produto'])):
        anterior = p['quantidade_anterior'] or 0
        nova = p['quantidade_nova']
        if nova is None:
            diferenca = ''
            nova_exibida = ''
            status = 'Não conferido'
        else:
            diferenca = nova - anterior
            nova_exibida = nova
            status = 'Zerado' if nova == 0 else 'Conferido'

        ws.append([
            p['codigo'], p['produto'], p['categoria'],
            anterior, nova_exibida, diferenca, status,
        ])

    for col_cells in ws.columns:
        largura = max((len(str(c.value)) if c.value is not None else 0) for c in col_cells) + 2
        ws.column_dimensions[col_cells[0].column_letter].width = min(largura, 40)

    data_str = datetime.now().strftime('%d-%m-%Y')
    nome_arquivo = f'estoque_{data_str}.xlsx'
    caminho_saida = os.path.join(OUTPUT_DIR, nome_arquivo)
    wb.save(caminho_saida)

    return send_file(caminho_saida, as_attachment=True, download_name=nome_arquivo)


@app.route('/reiniciar', methods=['POST'])
def reiniciar():
    if estado_existe():
        os.remove(ESTADO_PATH)
    return redirect(url_for('upload'))


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5000'))
    app.run(debug=True, host='0.0.0.0', port=port)
