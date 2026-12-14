<div align="center">
  <img src="assets/logo.webp" alt="ARA 426" width="520" />
  <h1>ARA 426 Pulse</h1>
  <p><strong>Saúde dos seus serviços, em um só lugar.</strong></p>
</div>

![Demonstração animada do painel ARA 426 Pulse](assets/pulse-demo.gif)

Um agente local para acompanhar disponibilidade, latência e histórico de sites e APIs. Ele verifica cada serviço automaticamente, mostra se está respondendo, mede o tempo de resposta e mantém as verificações recentes em um banco SQLite local. Quando algo falha, o painel evidencia o problema para você investigar.

![Prévia do painel do Pulse com indicadores e lista de monitores](assets/dashboard-preview.svg)

## O que o agente faz

- **Monitora sites e endpoints HTTP/HTTPS** com verificações automáticas configuráveis.
- **Mede latência e disponibilidade** e mostra um resumo do estado dos serviços.
- **Guarda até 100 verificações recentes por monitor** (o painel desenha as 24 últimas como barras) para revelar mudanças ao longo do tempo.
- **Permite verificar sob demanda**, adicionar e remover monitores pela interface.
- **Exibe um painel responsivo** que funciona em desktop e celular.
- **Mantém os dados localmente** em SQLite, sem conta ou chave de API.
- **Recusa endereços privados e locais** e não segue redirecionamentos.

> O Pulse é um monitor de disponibilidade: ele registra as falhas no painel e no histórico. Ele não envia notificações externas.

## Como o monitoramento funciona

![Diagrama do fluxo de monitoramento do Pulse](assets/grafico.svg)

1. Você cadastra um nome e uma URL pública.
2. O Pulse resolve o DNS e **recusa qualquer IP que não seja global** (loopback, rede privada, link-local, reservado etc.), além de URLs com credenciais embutidas.
3. A cada intervalo, ele faz um **GET** na URL, com timeout de 8 segundos e **sem seguir redirecionamentos** — uma resposta 3xx conta como "respondeu", mas o destino não é visitado.
4. Status, latência e horário vão para o SQLite local, mantendo as 100 verificações mais recentes por monitor.
5. O painel mostra disponibilidade, latência média e o histórico em barras.

**Como interpretar:** resposta HTTP entre 200 e 399 = **operacional**; erro HTTP ou falha de conexão = **indisponível**; a latência é o tempo aproximado da requisição em milissegundos.

## Como rodar

Requer Python 3.10 ou superior. O backend usa apenas a biblioteca padrão do Python — nada para instalar.

```bash
python3 src/server.py
```

Abra **http://127.0.0.1:4260** no navegador. Adicione o nome e a URL pública do site ou endpoint: o agente faz uma verificação ao cadastrar e repete automaticamente a cada 60 segundos.

Configuração por variáveis de ambiente:

| Variável | Padrão | Significado |
| --- | --- | --- |
| `HOST` | `127.0.0.1` | Interface de escuta. O padrão aceita conexões só deste computador; só mude se souber o que está fazendo (o painel não tem autenticação). |
| `PORT` | `4260` | Porta do painel. |
| `CHECK_INTERVAL` | `60` | Segundos entre verificações (mínimo de 15). |
| `ARA426_DB` | `pulse.db` na raiz do projeto | Arquivo SQLite do histórico (o diretório é criado se não existir). |

Exemplo:

```bash
PORT=8080 CHECK_INTERVAL=30 ARA426_DB=./data/pulse.db python3 src/server.py
```

### Docker (opcional)

```bash
docker compose up --build -d
```

O painel fica em **http://127.0.0.1:4260** e o volume `pulse_data` preserva o histórico entre reinicializações. Dentro do contêiner o servidor escuta em `0.0.0.0` (necessário para o mapeamento de porta), mas o `docker-compose.yml` publica a porta **só no `127.0.0.1` do host** — o painel não fica exposto na rede local.

## Privacidade

- **O painel só escuta neste computador** (`127.0.0.1:4260` por padrão). Nada é publicado na rede, salvo se você mudar `HOST` explicitamente — e o painel não tem login, então não faça isso numa rede que você não controla.
- **A única rede que o Pulse usa é a que você comandou:** um GET em cada site/API que você cadastrou, a cada 60 segundos (ou no intervalo configurado), com `User-Agent: ARA-426-Pulse/1.0`. Sem monitores cadastrados, nenhuma requisição sai da máquina.
- **Endereços privados e locais são recusados:** antes de cada verificação, o domínio é resolvido e todos os IPs precisam ser globais; `localhost`, `127.0.0.1`, `192.168.x.x` etc. não podem ser monitorados, e redirecionamentos não são seguidos.
- **Os dados ficam aqui:** monitores e histórico vivem no arquivo SQLite local (`pulse.db` ou o volume Docker). Sem conta, sem telemetria, sem nuvem.

## API local

O painel usa uma API JSON pequena, no mesmo endereço do servidor:

| Método | Rota | Ação |
| --- | --- | --- |
| `GET` | `/api/monitors` | Lista monitores, estado, histórico e intervalo |
| `POST` | `/api/monitors` | Cria um monitor e executa a primeira verificação |
| `POST` | `/api/monitors/{id}/check` | Executa uma verificação imediata |
| `DELETE` | `/api/monitors/{id}` | Remove monitor e histórico |

Exemplo para cadastrar:

```bash
curl -X POST http://127.0.0.1:4260/api/monitors \
  -H 'Content-Type: application/json' \
  -d '{"name":"Minha API","url":"https://example.com/health"}'
```

## Testes

```bash
python3 -m unittest discover -s tests -v
```

Os testes não usam rede externa: o banco vai para um arquivo temporário, os alvos de verificação são endereços privados (recusados antes de qualquer requisição) e o servidor sobe em `127.0.0.1` numa porta efêmera. O CI (`.github/workflows/ci.yml`) roda a mesma suíte em Python 3.12 a cada push e pull request.

## Estrutura

```
ara426/
├── src/server.py          # servidor, API, verificações e SQLite (stdlib)
├── web/                   # painel (HTML, CSS e JavaScript sem build)
├── tests/test_server.py   # testes sem rede externa
├── assets/                # logo, GIF, prévia do painel e grafico.svg
├── Dockerfile             # imagem opcional (Python 3.12 slim)
├── docker-compose.yml     # publica só em 127.0.0.1:4260 no host
└── pulse.db               # criado ao rodar (fora do Git)
```

## Limitações

- **Sem notificações:** falhas aparecem no painel e no histórico; nada é enviado para e-mail, chat ou celular.
- **Sem autenticação:** a proteção é o bind em `127.0.0.1`. Não exponha o painel mudando `HOST` sem uma camada sua de controle de acesso.
- **Verificações em sequência:** no ciclo automático, os monitores são checados um após o outro; um alvo lento (até o timeout de 8 s) atrasa os seguintes.
- **Validação e requisição resolvem o DNS separadamente:** existe uma janela teórica de *DNS rebinding* entre conferir os IPs e fazer o GET. Para um monitor local de sites públicos, o risco é baixo, mas ele existe.
- **Histórico curto:** só as 100 verificações mais recentes por monitor são mantidas.
- Os resultados refletem a rede da máquina onde o Pulse roda e não substituem observabilidade de produção.

## Licença

[MIT](LICENSE) — Copyright (c) 2026 allyxzs.

<div align="center"><sub>ARA 426 Pulse · Feito para dar visibilidade ao que precisa continuar online.</sub></div>
