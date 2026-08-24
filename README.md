# Controle de Estoque — Contagem pelo Celular

Sistema simples em Flask para fazer a contagem física de estoque direto pelo
celular, sem papel e sem digitar tudo depois no computador.

## Como funciona

1. Você importa a planilha Excel de estoque que a loja já usa.
2. O funcionário abre o sistema pelo navegador do celular.
3. Escolhe o setor (Mercearia, Bebidas, etc).
4. O sistema mostra um produto por vez, com um campo grande para digitar a
   quantidade contada. Ao salvar, o próximo produto aparece automaticamente
   — sem recarregar a página, para ser bem rápido.
5. No final, gera uma nova planilha Excel com estoque anterior, nova
   contagem e diferença, nomeada com a data (ex: `estoque_23-08-2026.xlsx`).

Não usa banco de dados: os dados da contagem em andamento ficam salvos em
`data/estado.json`, e são lidos/gravados a cada ação. Isso é suficiente para
uma loja com um único ponto de contagem por vez.

## Instalação

Requer Python 3.9+.

```bash
cd estoque_app
pip install -r requirements.txt
```

## Como rodar

```bash
python app.py
```

O sistema vai abrir em `http://localhost:5000` (ou `http://SEU-IP-LOCAL:5000`
pelo celular, desde que celular e computador estejam na mesma rede Wi-Fi).

Para descobrir o IP do computador na rede local:
- Windows: `ipconfig` (procure "Endereço IPv4")
- Mac/Linux: `ifconfig` ou `ip addr`

No celular, abra o navegador e acesse, por exemplo: `http://192.168.0.10:5000`

## Formato da planilha de entrada

A primeira linha deve ter cabeçalhos. O sistema reconhece variações comuns:

| Coluna reconhecida | Nomes aceitos                          |
| ------------------- | --------------------------------------- |
| Código               | Código, Codigo, Cod, SKU                |
| Produto (obrigatório)| Produto, Descrição, Descricao, Nome, Item |
| Categoria            | Categoria, Setor                        |
| Quantidade           | Quantidade, Qtd, Qtde, Estoque          |

Exemplo:

| Código | Produto    | Categoria  | Quantidade |
| ------ | ---------- | ---------- | ---------: |
| 001    | Arroz 5kg  | Mercearia  |         20 |
| 002    | Feijão 1kg | Mercearia  |         15 |

## Estrutura do projeto

```
estoque_app/
├── app.py                 # aplicação Flask (todas as rotas)
├── requirements.txt
├── templates/
│   ├── base.html
│   ├── upload.html         # tela de importar planilha
│   ├── setores.html        # tela de escolher setor
│   ├── contagem.html        # tela de contagem produto a produto
│   └── resumo.html          # tela de resumo e gerar Excel
├── static/
│   └── style.css            # visual mobile-first, botões grandes
└── data/
    ├── estado.json           # contagem em andamento (criado ao importar)
    ├── uploads/               # planilhas importadas
    └── outputs/               # planilhas geradas ao finalizar
```

## Começar uma nova contagem

Na tela de upload (ou no resumo), existe um botão **"Apagar e começar nova
contagem"** que zera o `estado.json` e permite importar uma planilha nova
do zero.

## Próximos passos (fora do escopo desta primeira versão)

Propositalmente NÃO implementados ainda, para manter o fluxo principal
simples e rápido de testar:

- Banco de dados (MySQL/PostgreSQL) e histórico de contagens
- Login de funcionários e permissões
- Leitor de código de barras
- Múltiplas lojas / sincronização em nuvem
- Dashboard e relatórios avançados
- Estoque mínimo e alertas de reposição
