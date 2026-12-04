<div align="center">
  <img src="assets/logo.webp" alt="ARA 426" width="520" />
  <h1>Pulse</h1>
  <p><strong>Saúde dos seus serviços, em um só lugar.</strong></p>
  <p>Um agente local para acompanhar disponibilidade, latência e histórico de sites e APIs.</p>
  <p><img src="https://img.shields.io/badge/version-1.0.0-9d8cff?style=for-the-badge" alt="Versão 1.0.0" /> <img src="https://img.shields.io/badge/Python-3.10%2B-50d9a0?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10 ou superior" /> <img src="https://img.shields.io/badge/local--first-privacy-171b27?style=for-the-badge" alt="Local first" /></p>
</div>

---

## ARA 426 Pulse

O Pulse monitora os endereços públicos que você escolher. Ele verifica cada serviço automaticamente, mostra se está respondendo, mede o tempo de resposta e mantém as verificações recentes em um banco SQLite local. Quando algo falha, o painel evidencia o problema para você investigar.

![Demonstração animada do painel ARA 426 Pulse](assets/pulse-demo.gif)

<details>
<summary>Prévia do painel</summary>
<br />
<img src="assets/dashboard-preview.svg" alt="Painel do Pulse com indicadores e lista de monitores" />
</details>

## O que o agente faz

- **Monitora sites e endpoints HTTP/HTTPS** com verificações automáticas configuráveis.
- **Mede latência e disponibilidade** e mostra um resumo do estado dos serviços.
- **Guarda até 100 verificações recentes por monitor** para revelar mudanças ao longo do tempo.
- **Permite verificar sob demanda**, adicionar e remover monitores pela interface.
- **Exibe um painel responsivo** que funciona em desktop e celular.
- **Mantém os dados localmente** em SQLite, sem conta ou chave de API.
- **Recusa endereços privados e locais** e não segue redirecionamentos para destinos diferentes.

> O Pulse é um monitor de disponibilidade: ele registra as falhas no painel e no histórico. Ele não envia notificações externas.

## Início rápido

Requer Python 3.10 ou superior. O backend usa apenas a biblioteca padrão do Python.

```bash
python3 src/server.py
```

Abra **http://localhost:4260** no navegador. Adicione o nome e a URL pública do site ou endpoint. O agente faz uma verificação ao cadastrar e repete automaticamente a cada 60 segundos.

Para ajustar a porta, o intervalo (mínimo de 15 segundos) ou o local do banco de dados:

```bash
PORT=8080 CHECK_INTERVAL=30 ARA426_DB=./data/pulse.db python3 src/server.py
```

### Docker

```bash
docker compose up --build -d
```

O painel ficará em **http://localhost:4260**. O volume `pulse_data` preserva o histórico entre reinicializações.

## API local

O painel usa uma API JSON pequena, disponível no mesmo endereço do servidor.

| Método | Rota | Ação |
| --- | --- | --- |
| `GET` | `/api/monitors` | Lista monitores, estado, histórico e intervalo |
| `POST` | `/api/monitors` | Cria um monitor e executa a primeira verificação |
| `POST` | `/api/monitors/{id}/check` | Executa uma verificação imediata |
| `DELETE` | `/api/monitors/{id}` | Remove monitor e histórico |

Exemplo para cadastrar:

```bash
curl -X POST http://localhost:4260/api/monitors \
  -H 'Content-Type: application/json' \
  -d '{"name":"Minha API","url":"https://example.com/health"}'
```

## Como interpretar

- **Operacional:** a verificação recebeu uma resposta HTTP entre 200 e 399.
- **Indisponível:** houve falha de conexão ou o servidor respondeu com erro HTTP.
- **Latência:** tempo aproximado da requisição em milissegundos.
- **Barras do histórico:** verificações recentes; verde indica resposta e vermelho indica falha.

## Privacidade e limites

O histórico fica no arquivo `pulse.db` junto ao projeto (ou no volume Docker). São aceitos apenas endereços HTTP/HTTPS que resolvem para IPs públicos. A checagem usa uma requisição GET com timeout de oito segundos. Cada monitor guarda as 100 verificações mais recentes.

O agente monitora serviços acessíveis a partir da máquina onde está rodando; resultados podem variar conforme a rede e não substituem observabilidade de produção.

## Tecnologias

**Python · SQLite · HTML · CSS · JavaScript · Docker**

<div align="center"><sub>ARA 426 Pulse · Feito para dar visibilidade ao que precisa continuar online.</sub></div>
