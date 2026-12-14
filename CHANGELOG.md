# Changelog

Todas as mudanças relevantes do ARA 426 Pulse são registradas aqui.
O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [Não publicado] — 2026-12-14

### Corrigido

- **Privacidade (bind):** o servidor escutava em `0.0.0.0` (todas as
  interfaces, acessível pela rede local). Agora o padrão é `127.0.0.1`
  (só este computador), configurável pela variável `HOST` apenas de forma
  explícita e documentada.
- **Docker:** o `docker-compose.yml` publicava a porta em todas as
  interfaces do host (`4260:4260`); agora publica só em
  `127.0.0.1:4260:4260`. Dentro do contêiner o `HOST=0.0.0.0` continua
  necessário para o mapeamento de porta funcionar.
- **Docker:** a detecção da raiz do projeto assumia `src/server.py`; no
  contêiner (`/app/server.py`) a pasta `web/` não era encontrada e o painel
  não era servido. A raiz agora é detectada nos dois layouts.
- O diretório do banco (`ARA426_DB=./data/pulse.db`) é criado
  automaticamente quando não existe.

### Adicionado

- Testes automatizados em `tests/` (sem rede externa) e CI no GitHub
  Actions (`.github/workflows/ci.yml`, Python 3.12).
- Diagrama do fluxo de monitoramento em `assets/grafico.svg`.
- `.gitattributes` (Python como linguagem principal) e `.gitignore`
  ampliado (bancos SQLite e dados locais).
- README reescrito em pt-BR, com GIF no topo, privacidade, API, testes,
  estrutura e limitações.

### Alterado

- `LICENSE` completada para o texto integral da MIT (1064 bytes),
  Copyright (c) 2026 allyxzs.

## [1.0.0] — lançamento

- Monitoramento de disponibilidade e latência de sites e APIs públicas,
  com verificações automáticas, histórico em SQLite local e painel web.
