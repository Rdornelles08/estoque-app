# Publicação online

Este projeto está preparado para hospedagem Flask em serviços como o Render.

## Render
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`
- O Render fornece a variável `PORT` e `render.yaml` já contém essa configuração.

## Importante
A versão atual usa `data/estado.json` e arquivos em `data/` para persistência local. Em hospedagens com filesystem efêmero, esses dados podem ser perdidos após reinício/deploy.
Para uso comercial/produção, a próxima etapa deve migrar o estado para um banco de dados gerenciado (PostgreSQL, por exemplo).
