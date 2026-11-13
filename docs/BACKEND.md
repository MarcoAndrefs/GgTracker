# Backend do GG Tracker

Este documento explica o que foi entregue no backend: o que cada commit adicionou, como as
classes se relacionam e como rodar e testar o código.

O backend recebe a notificação de pagamento de um gateway, registra a venda e a envia para a
plataforma de anúncio de onde veio o clique. Foi escrito em Python, com Flask para receber as
notificações e pytest para os testes.

## Como rodar

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python demonstracao.py     # mostra o fluxo completo no terminal
python -m pytest           # roda os 99 testes
python -m gg_tracker       # sobe o servidor em http://127.0.0.1:5050
```

### Com Docker

Com o Docker, o projeto roda em qualquer máquina sem instalar Python nem dependências:

```bash
docker compose up --build                                # sobe o servidor na porta 5050
docker compose run --rm backend python -m pytest         # roda os testes dentro do contêiner
docker compose run --rm backend python demonstracao.py   # roda a demonstração
```

O `Dockerfile` parte da imagem oficial do Python, instala o `requirements.txt` e copia o
código. O `docker-compose.yml` publica a porta 5050.

Com o servidor no ar, uma venda de teste pode ser enviada assim:

```bash
curl -X POST http://127.0.0.1:5050/webhook -d '{
  "id_transacao": "T-1", "tipo": "compra", "valor": "97.00", "moeda": "USD",
  "produto": "Curso", "cliente": {"email": "maria@exemplo.com"},
  "clique": {"plataforma": "tiktok", "id_clique": "ttclid-abc123"}
}'
```

`GET /entregas` lista o que foi enviado e `GET /saude` confirma que o servidor está no ar.

## Organização em camadas

As classes seguem a modelagem da apresentação de arquitetura do grupo.

| Camada | Pasta | Classes |
| --- | --- | --- |
| Domínio | `gg_tracker/dominio/` | `Venda`, `CliqueRastreado`, `EventoRastreamento`, `DestinoConversao`, `RegraRoteamento`, `EntregaEvento` |
| Aplicação | `gg_tracker/aplicacao/` | `ProcessadorWebhook`, `Notificacao`, `IntegracaoAnuncios` (abstrata) |
| Infraestrutura | `gg_tracker/infraestrutura/` | `IntegracaoMeta`, `IntegracaoTikTok`, `IntegracaoGoogle`, `TransporteSimulado`, servidor Flask |

O domínio não importa nada das outras camadas. A aplicação conhece só o contrato
`IntegracaoAnuncios`, e não as integrações concretas.

## O caminho de uma venda

1. O gateway faz `POST /webhook`. O servidor Flask entrega o corpo ao `ProcessadorWebhook`.
2. O processador confere a assinatura (HMAC-SHA256) quando há um segredo configurado.
3. A classe `Notificacao` lê o JSON e recusa o que vier incompleto. Se a notificação já foi
   processada, ela é marcada como duplicada e nada é enviado.
4. O processador cria a `Venda`. Valor zerado, negativo ou moeda desconhecida são recusados
   aqui, e a venda não chega a existir.
5. Pagamento aprovado vira um `EventoRastreamento`. Pagamento recusado só fica registrado.
6. Cada `RegraRoteamento` diz se o evento vai para os seus destinos.
7. Para cada destino é criada uma `EntregaEvento`, que chama `enviar_evento()` na integração
   da plataforma e guarda o resultado.

Renovação, reembolso e chargeback mudam a situação da venda, mas não são enviados como venda
nova. Uma venda complementar (upsell) que chega antes da compra original fica em espera e é
enviada quando a compra chega, já com o clique da compra.

## Os quatro pilares no código

| Pilar | Onde ver |
| --- | --- |
| Encapsulamento | `Venda`: atributos privados, situação só muda por métodos que validam a transição, e-mail e telefone só saem em hash. `DestinoConversao`: o token não aparece no `repr`. `ProcessadorWebhook`: histórico privado. |
| Abstração | `IntegracaoAnuncios` define o que é "enviar um evento" sem dizer como. `ProcessadorWebhook.processar()` esconde todas as etapas. |
| Herança | `IntegracaoMeta`, `IntegracaoTikTok` e `IntegracaoGoogle` herdam de `IntegracaoAnuncios` e reaproveitam `_postar()` e `_conferir_destino()`. |
| Polimorfismo | `EntregaEvento.executar(integracao)` chama `integracao.enviar_evento(...)` sem saber qual é a plataforma. |

## As integrações são simuladas

Nenhuma chamada sai para a internet. Chamar as APIs de verdade exigiria tokens reais de Meta,
TikTok e Google.

- Cada integração monta a requisição no formato da sua plataforma (endereço, cabeçalhos e
  corpo), mas quem faz o envio é um objeto de transporte recebido de fora.
- Na demonstração e no servidor, esse transporte é o `TransporteSimulado`, que guarda a
  requisição em memória e responde sucesso.
- Nos testes, o transporte é um mock (`unittest.mock.Mock`), e o teste confere o que seria
  enviado.

Os formatos seguem a documentação pública de cada plataforma de forma simplificada e não
foram validados contra as APIs reais.

## Commit por commit

| # | Commit | O que entrou |
| --- | --- | --- |
| 1 | Estrutura do projeto | `requirements.txt`, `.gitignore` e os pacotes das três camadas |
| 2 | `CliqueRastreado` | A origem do anúncio (plataforma, id do clique, campanha) e os erros do domínio |
| 3 | `Venda` | Validação de valor e moeda, situações e transições, dados pessoais só em hash |
| 4 | `EventoRastreamento` | A ocorrência ligada a uma venda e a regra do que conta como venda nova |
| 5 | `DestinoConversao` e `RegraRoteamento` | A configuração do pixel com token protegido e a seleção de destinos |
| 6 | `IntegracaoAnuncios` | A classe abstrata com o contrato `enviar_evento(evento, destino)` |
| 7 | Integrações concretas | Meta, TikTok e Google, mais o `TransporteSimulado` |
| 8 | `EntregaEvento` | O controle de cada envio: tentativas, sucesso, falha e reenvio |
| 9 | `ProcessadorWebhook` e `Notificacao` | A leitura da notificação e a coordenação: autenticar, evitar duplicidade, classificar, rotear e enviar |
| 10 | Servidor Flask | As rotas `/webhook`, `/entregas` e `/saude`, a configuração e o script de demonstração |
| 11 | Testes | 99 testes com pytest, com as integrações mockadas |
| 12 | Docker | `Dockerfile`, `docker-compose.yml` e `.dockerignore` |
| 13 | Documentação | Este arquivo e a seção de execução no README |

## O que os testes cobrem

Os testes verificam os comportamentos da seção "Validação" do README:

- Nenhum dado pessoal aparece em texto puro no que é enviado.
- Venda com valor ou moeda inválidos é recusada.
- Transição de situação inválida é bloqueada.
- A mesma notificação recebida várias vezes gera um único envio.
- Venda complementar recebida antes da compra original é associada corretamente.
- Renovação, reembolso e chargeback não são enviados como venda nova.
- Cada venda vai exatamente aos destinos previstos pelas regras.

## O que ficou de fora

- **Banco de dados.** As vendas e o histórico ficam em memória e se perdem quando o programa
  é reiniciado. O README já lista o PostgreSQL como evolução prevista.
- **Vários gateways.** O processador aceita um único formato de notificação. Não há uma classe
  por meio de pagamento.
- **Conversão de moeda.** O valor é enviado na moeda em que a venda foi feita.
- **Painel e relatórios.** ROAS, CPA e ranking por campanha não foram implementados.
- **Reenvio automático.** O reenvio das falhas existe (`reenviar_falhas()`), mas precisa ser
  chamado; nada o dispara sozinho.
- **Acessos simultâneos.** O controle de duplicidade não usa trava. Duas notificações iguais
  chegando exatamente ao mesmo tempo poderiam ser enviadas duas vezes.
