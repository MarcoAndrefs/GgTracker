# Painel de demonstração do backend

O painel é uma página que mostra o backend funcionando. Cada botão envia uma notificação de
pagamento de verdade para o servidor, e as tabelas mostram o que o servidor registrou e o que
ele enviaria às plataformas de anúncio.

Ele não substitui o frontend do projeto, que fica em `frontend/`. O painel serve para
apresentar e testar o backend: é uma página só, sem instalação, servida pelo próprio servidor.

## Como abrir

```bash
python -m gg_tracker          # ou: docker compose up --build
```

Depois abra **http://127.0.0.1:5050** no navegador.

## O que tem na tela

| Área | O que mostra |
| --- | --- |
| Barra do topo | Se o servidor está no ar, o botão que derruba as plataformas simuladas, o reenvio de falhas e a limpeza dos dados |
| Indicadores | Vendas aprovadas, receita aprovada, entregas enviadas e entregas com falha |
| Simular o gateway de pagamento | Botões que enviam notificações para `POST /webhook` |
| Resposta do backend | O JSON enviado e o que o servidor respondeu |
| Vendas registradas | A lista de `GET /vendas`, com o e-mail do cliente só em hash |
| Entregas às plataformas | A lista de `GET /entregas`, com situação e número de tentativas |
| O que foi enviado a cada plataforma | A requisição montada para Meta, TikTok ou Google, com o token mascarado |

## Roteiro para apresentar

Cada passo mostra uma regra do backend. Comece clicando em **Limpar dados**.

| # | Clique em | O que acontece | O que isso mostra |
| --- | --- | --- | --- |
| 1 | **TikTok** | A venda aparece como aprovada e surge uma entrega para o Pixel TikTok | O fluxo completo: receber, registrar, rotear e enviar |
| 2 | Abra a requisição em "O que foi enviado" | O e-mail aparece como um código de 64 caracteres | Encapsulamento: o dado pessoal só sai em hash |
| 3 | **Enviar a mesma notificação de novo** | Resposta "Duplicada"; nenhuma entrega nova | A mesma venda nunca é enviada duas vezes |
| 4 | **Meta** e depois **Google** | Cada venda vai para o destino da sua plataforma, em formato diferente | Herança e polimorfismo: três integrações, a mesma chamada |
| 5 | **Venda complementar (upsell)** | Nova venda ligada à anterior, com a mesma origem | O upsell herda o clique da compra original |
| 6 | **Pagamento recusado** | Venda recusada, sem entrega | Pagamento recusado não é contabilizado |
| 7 | **Compra com valor negativo** | Erro 422; nada aparece nas tabelas | A classe `Venda` recusa o que é inválido |
| 8 | **Reembolso** e depois **Chargeback** | A venda vira reembolsada; o chargeback é recusado | As transições de situação são validadas |
| 9 | **Upsell que chega antes da compra**, depois **…e a compra original chega depois** | Primeiro "Aguardando"; depois as duas vendas são enviadas | Notificações fora de ordem são tratadas |
| 10 | **Plataformas: no ar** (vira "fora do ar"), depois **TikTok** | A entrega aparece como "Falhou" | O backend registra a falha |
| 11 | **Plataformas: fora do ar** (volta ao ar), depois **Reenviar falhas** | A entrega vira "Enviada", com 2 tentativas | O reenvio das falhas |

A seção **Notificação personalizada** permite montar qualquer notificação, por exemplo com uma
moeda inválida ou sem clique.

## Rotas usadas pelo painel

| Rota | O que faz |
| --- | --- |
| `GET /` | Abre o painel |
| `POST /webhook` | Recebe a notificação de pagamento |
| `GET /vendas` | Lista as vendas, sem dado pessoal |
| `GET /entregas` | Lista as entregas |
| `POST /entregas/reenviar` | Reenvia as entregas que falharam |
| `GET /simulacao` | Mostra as requisições simuladas e a resposta atual das plataformas |
| `POST /simulacao` | Troca a resposta das plataformas simuladas (`{"codigo_de_resposta": 500}`) |
| `POST /simulacao/reiniciar` | Apaga os dados da demonstração |

As três rotas `/simulacao` só existem no modo de demonstração, em que o envio às plataformas é
simulado.

## Limites

- **O envio é simulado.** Nenhuma requisição sai para Meta, TikTok ou Google.
- **Os dados ficam em memória.** Ao reiniciar o servidor, as vendas somem. O banco de dados
  ainda não está ligado ao backend.
- **Sem assinatura.** O painel envia as notificações sem assinatura. Se o servidor for iniciado
  com `GG_SEGREDO_WEBHOOK` definido, ele recusa as notificações do painel com erro 401.
- **Sem login.** A página e as rotas são abertas. É uma ferramenta de demonstração local.

O código do painel está em `gg_tracker/infraestrutura/painel/index.html`, e as rotas em
`gg_tracker/infraestrutura/servidor.py`.
