# GG Tracker

**Tracking server-side para operações de mídia paga, desenvolvido em Python com Programação Orientada a Objetos.**

---

## Visão geral

O GG Tracker é uma plataforma que registra as vendas de uma operação online e as envia, diretamente
do servidor, para as plataformas de anúncio, como TikTok, Meta e Google. Cada venda chega à
plataforma completa, confiável e associada ao anúncio que a originou.

O projeto foi pensado para quem toma decisões de investimento em mídia paga: lojas virtuais,
gestores de tráfego, media buyers e agências que administram várias contas ao mesmo tempo.

O desenvolvimento segue o paradigma de Programação Orientada a Objetos, com ênfase no
**encapsulamento**, princípio que sustenta a integridade dos dados e a conformidade com a LGPD.

---

## Contexto

Em uma operação de mídia paga, todo investimento depende de uma pergunta central: **qual anúncio
gerou esta venda?**

A resposta a essa pergunta tem dois destinos:

- **A gestão da operação.** É com ela que o gestor identifica as campanhas lucrativas, amplia o
  investimento no que funciona e interrompe o que não traz retorno.
- **O algoritmo das plataformas.** As plataformas de anúncio usam as vendas que recebem para
  aprender quem tem mais chance de comprar. Quanto mais completas forem essas informações, melhor
  o algoritmo direciona os anúncios e menor tende a ser o custo de cada novo cliente.

O método tradicional registra a venda a partir do navegador do cliente, por meio de um código
chamado pixel. Esse modelo vem perdendo eficiência, porque parte das conversões nunca chega à
plataforma:

| Causa | Efeito |
| --- | --- |
| Bloqueadores de anúncio | Impedem o funcionamento do pixel |
| Navegadores com foco em privacidade | Limitam ou apagam os dados do visitante |
| Restrições de privacidade em dispositivos móveis | Permitem que o usuário recuse o rastreamento |
| Páginas fechadas antes do carregamento completo | Interrompem o envio da conversão |

Operações de maior porte enfrentam ainda outros desafios:

- **Múltiplos meios de pagamento**, cada um com o seu próprio formato de notificação.
- **Múltiplas contas e pixels**, separados por idioma, país ou conta de anúncio, exigindo que cada
  venda chegue ao destino correto.
- **Notificações duplicadas ou fora de ordem**, que podem inflar os resultados ou desassociar uma
  venda complementar da compra que a originou.
- **Eventos que não representam novas vendas**, como renovações de assinatura, reembolsos e
  chargebacks, que distorcem as métricas quando tratados como aquisição.

---

## A solução

O GG Tracker transfere o registro da venda do navegador para o servidor. A venda só é registrada
depois que o meio de pagamento confirma a transação, o que torna a informação mais completa e
também mais confiável: pagamentos recusados nunca são contabilizados como venda.

Além de entregar as conversões às plataformas, o sistema organiza os dados para a gestão da
operação, mostrando o que foi vendido, de qual campanha cada venda veio, quanto retornou sobre o
investimento e quanto foi perdido em reembolsos e chargebacks.

---

## Público-alvo

| Perfil | Benefício |
| --- | --- |
| **Lojas virtuais** | Registro completo das conversões, sem depender do navegador do cliente |
| **Gestores de tráfego e media buyers** | Visão clara do desempenho de cada campanha, catálogo e criativo, para decidir onde investir |
| **Agências** | Gestão centralizada de várias contas, pixels e meios de pagamento |
| **Área financeira** | Receita líquida, perdas com reembolsos e chargebacks e lucro real da operação |

---

## Funcionalidades

### Recebimento das vendas
- Recebe automaticamente as notificações (webhooks) enviadas pelos meios de pagamento.
- Converte formatos diferentes em um padrão único de dados.
- Verifica a autenticidade de cada notificação recebida.

### Qualidade e integridade dos dados
- Garante que uma mesma venda nunca seja contabilizada duas vezes.
- Classifica cada evento como compra, venda complementar (upsell), renovação, reembolso ou
  chargeback, aplicando a regra adequada a cada caso.
- Associa a venda complementar à compra original do mesmo cliente, mesmo quando as notificações
  chegam fora de ordem.
- Padroniza valores em uma única moeda antes do envio.

### Privacidade e segurança
- Envia dados pessoais, como e-mail e telefone, apenas de forma criptografada, conforme exigido
  pelas plataformas de anúncio e pela LGPD.
- Mantém as credenciais de acesso às plataformas protegidas, sem exibi-las em registros ou
  mensagens de erro.

### Entrega às plataformas
- Envia cada venda para uma ou mais plataformas, de acordo com regras por idioma, moeda, catálogo
  ou conta de anúncio.
- Inclui valor, moeda e identificador do clique em cada envio, o que melhora a correspondência da
  venda com o anúncio.
- Registra a resposta de cada plataforma e permite reenviar os envios que falharem.

### Acompanhamento da operação
- Painel com receita, número de vendas, vendas complementares e valor médio por cliente.
- Ranking de desempenho por campanha, catálogo e produto.
- Cálculo de retorno sobre investimento (ROAS), custo por aquisição (CPA) e lucro.
- Acompanhamento de testes A/B, como a comparação entre versões diferentes de uma página de vendas.
- Notificações em tempo real de vendas, reembolsos e chargebacks.

---

## Funcionamento

1. O cliente clica em um anúncio. O identificador desse clique acompanha a navegação até o
   pagamento.
2. O meio de pagamento confirma a transação e notifica o GG Tracker.
3. O sistema verifica a autenticidade da notificação, padroniza e valida os dados.
4. O sistema confirma que a venda ainda não foi registrada, evitando duplicidade.
5. O evento é classificado. Renovações, reembolsos e chargebacks seguem regras próprias e não são
   contabilizados como novas vendas.
6. Os dados pessoais são criptografados.
7. As regras de envio definem quais plataformas e pixels devem receber a venda.
8. A venda é enviada, e a resposta de cada plataforma é registrada.
9. O painel e as notificações são atualizados.

---

## Arquitetura orientada a objetos

O sistema é estruturado em classes com responsabilidades bem definidas. Cada classe se comunica com
as demais apenas por meio de seus métodos públicos, sem acesso direto aos dados internos de outros
objetos.

| Classe | Responsabilidade |
| --- | --- |
| **Cliente** | Armazena os dados do comprador e disponibiliza apenas a versão criptografada |
| **Pedido** | Representa uma transação, com valor, moeda, produto, situação e origem |
| **Evento** | Representa a venda já padronizada e pronta para envio |
| **Gateway** | Define como interpretar a notificação de cada meio de pagamento |
| **Destino** | Define como enviar a venda a cada plataforma de anúncio |
| **RegraDeEnvio** | Determina para quais destinos cada venda deve seguir |
| **Rastreador** | Coordena todo o processo: recebe, valida, evita duplicidade, classifica e envia |
| **Relatório** | Consolida os resultados apresentados no painel |

Cada meio de pagamento e cada plataforma de anúncio é implementado como uma classe específica.
Assim, incorporar um novo gateway ou uma nova rede de anúncios exige apenas a criação de uma nova
classe, sem alterações no restante do sistema.

### Os pilares da orientação a objetos no projeto

| Pilar | Aplicação |
| --- | --- |
| **Encapsulamento** | Os dados de cada objeto são protegidos e só podem ser alterados por métodos que aplicam as regras do negócio |
| **Abstração** | As demais partes do sistema solicitam ao Rastreador que registre uma venda, sem precisar conhecer os detalhes de cada etapa |
| **Herança** | Os gateways e destinos específicos partem de modelos gerais e herdam o comportamento comum |
| **Polimorfismo** | O Rastreador envia a venda a qualquer plataforma pela mesma operação, e cada destino a executa à sua maneira |

---

## Encapsulamento

O encapsulamento é o princípio central do GG Tracker. Mais do que uma boa prática de programação,
ele é o mecanismo que impede o sistema de assumir estados inválidos ou de expor informações
sensíveis. Cada objeto é responsável pelos próprios dados e decide quais alterações aceita.

| Dado protegido | Classe | Garantia |
| --- | --- | --- |
| **E-mail e telefone** | Cliente | Nunca são expostos em sua forma original. O sistema só tem acesso à versão criptografada, de modo que a conformidade com a LGPD não depende de verificação manual |
| **Valor e moeda** | Pedido | Valores zerados, negativos ou em moeda desconhecida são recusados no momento do registro. Um pedido inválido não chega a existir no sistema |
| **Situação do pedido** | Pedido | Apenas transições válidas são permitidas. Um pedido aprovado pode ser reembolsado, mas um pedido reembolsado não volta a ser aprovado |
| **Credenciais das plataformas** | Destino | Permanecem restritas ao objeto e não aparecem em registros, mensagens de erro ou relatórios |
| **Histórico de vendas enviadas** | Rastreador | Só pode ser alterado pelo próprio Rastreador, o que garante que nenhuma venda seja enviada duas vezes |

Dessa forma, a proteção dos dados e a consistência das informações deixam de depender do cuidado
de quem utiliza o sistema: passam a ser garantidas pela própria estrutura do código.

---

## Validação

Os testes do projeto concentram-se nos comportamentos que sustentam a confiabilidade dos dados:

- Nenhum dado pessoal aparece em sua forma original nas vendas enviadas.
- Pedidos com valor ou moeda inválidos são recusados.
- Transições de situação inválidas são bloqueadas.
- Uma mesma notificação recebida várias vezes resulta em um único envio.
- Uma venda complementar recebida antes da compra original é associada corretamente.
- Renovações, reembolsos e chargebacks não são contabilizados como novas vendas.
- Cada venda é entregue exatamente aos destinos previstos pelas regras de envio.

---

## Evolução prevista

- Armazenamento em banco de dados, com reenvio automático das vendas que não forem entregues.
- Integração com os dados de investimento das plataformas, para cálculo automático de ROAS e lucro
  por campanha.
- Indicadores de qualidade do envio, como a proporção de vendas com identificador de clique.
- Alertas automáticos para quedas no volume de envios ou aumento anormal de chargebacks.

---

## Tecnologias

| Tecnologia | Uso |
| --- | --- |
| **Python 3** | Linguagem principal do projeto |
| **Flask** | Recebimento das notificações dos meios de pagamento |
| **hashlib** | Criptografia dos dados pessoais |
| **PostgreSQL** | Armazenamento das vendas e do histórico de envios |
| **pytest** | Testes automatizados |

---

## Como executar o backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python demonstracao.py     # mostra o fluxo completo no terminal
python -m pytest           # roda os testes
python -m gg_tracker       # sobe o servidor em http://127.0.0.1:5050
```

Ou com Docker, sem instalar nada além dele:

```bash
docker compose up --build
```

O código está em `gg_tracker/`, dividido nas camadas de domínio, aplicação e infraestrutura.
As integrações com Meta, TikTok e Google são simuladas: nenhuma chamada sai para a internet.

Com o servidor no ar, abra http://127.0.0.1:5050 para usar o painel de demonstração, que envia
vendas de teste e mostra o que o backend faz com cada uma. O roteiro de apresentação está em
[docs/PAINEL.md](docs/PAINEL.md).

A explicação completa do backend está em [docs/BACKEND.md](docs/BACKEND.md).
