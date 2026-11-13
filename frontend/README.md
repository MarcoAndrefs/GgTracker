# GG Tracker: frontend

Interface web para acompanhar vendas, a origem publicitária e as entregas de eventos de conversão para destinos de Meta, TikTok e Google.

Esta versão funciona em **modo de demonstração**. Os pedidos, identificadores e resultados apresentados são fictícios. O reenvio de uma entrega é uma simulação local e não envia eventos às plataformas de anúncios.

## Funcionalidades

- **Visão geral:** receita aprovada, quantidade de vendas aprovadas, ticket médio, situação das entregas e distribuição das vendas por plataforma.
- **Vendas:** busca e filtros combinados, detalhes do pedido, clique associado, eventos e exportação dos resultados em CSV.
- **Entregas:** consulta de status e tentativas, filtros e simulação de reenvio de entregas com falha para destinos ativos.
- **Destinos:** cadastro, edição e ativação ou desativação, com validação de campos e de identificadores duplicados na mesma plataforma.
- **Persistência local:** as alterações da demonstração ficam no `localStorage` do navegador. Elas não são compartilhadas entre computadores ou usuários.

## Tecnologias

| Finalidade | Tecnologia |
| --- | --- |
| Interface | React 19 e TypeScript 7 |
| Desenvolvimento e build | Vite 8 |
| Ícones | Lucide React |
| Testes de lógica | Vitest |
| Testes de interação em DOM simulado | React Testing Library e jsdom |
| Testes no navegador | Playwright |

As versões exatas estão no `package.json` e no `package-lock.json`.

## Executar localmente

Requisitos: **Node.js 22.12 ou superior** e npm.

Na pasta do frontend:

```bash
npm ci
npm run dev
```

Abra o endereço informado pelo Vite no terminal, normalmente `http://localhost:5173`.

## Verificações e build

| Comando | Finalidade |
| --- | --- |
| `npm run typecheck` | Verificar os tipos TypeScript. |
| `npm test` | Executar os testes de lógica e de interação em DOM simulado. |
| `npm run test:watch` | Manter os testes de lógica em execução durante o desenvolvimento. |
| `npm run build` | Verificar os tipos e gerar os arquivos de produção em `dist/`. |
| `npm run preview` | Servir o build de produção para conferência local. |

Para os testes de navegador, instale o Chromium usado pelo Playwright:

```bash
npx playwright install chromium
```

Mantenha o servidor de desenvolvimento aberto em um terminal e execute em outro:

```bash
npm run test:e2e
```

Esses testes verificam o frontend. Os testes do backend e as exigências específicas da disciplina devem ser validados separadamente pela equipe.

O [registro de validação da entrega inicial](docs/VALIDACAO.md) distingue as verificações executadas dos testes de navegador ainda pendentes.

## Organização do código

| Caminho | Responsabilidade |
| --- | --- |
| `src/domain/types.ts` | Tipos das vendas, cliques, eventos, entregas, destinos e filtros. |
| `src/data/demo.ts` | Criação dos dados fictícios da demonstração. |
| `src/lib/analytics.ts` | Filtros e cálculos dos indicadores e séries do painel. |
| `src/lib/format.ts` | Formatação de moeda, datas e nomes das plataformas. |
| `src/lib/csv.ts` | Geração da exportação CSV. |
| `src/services/trackerStore.ts` | Leitura e gravação local, validação de destinos e simulação de reenvio. |
| `src/pages/` | Telas de visão geral, vendas, entregas e destinos. |
| `src/components/` | Elementos de interface compartilhados. |
| `src/App.tsx` | Navegação e coordenação do estado da interface. |
| `src/App.test.tsx` | Integração das telas em DOM simulado. |
| `tests/e2e.mjs` | Verificação dos fluxos no navegador. |

## Integração futura

Este frontend ainda não está integrado à autenticação, à API, ao recebimento real de webhooks ou ao banco de dados do backend. Também não autentica nem envia conversões para Meta, TikTok ou Google.

O serviço local pode ser substituído por chamadas à API do backend quando o contrato estiver definido. Credenciais das plataformas devem permanecer no servidor. Não coloque tokens privados no código do frontend ou em variáveis públicas do Vite.

Veja [o guia de implementação](docs/FRONTEND.md) para entender os eventos da interface, as regras da demonstração e a relação com a modelagem de POO.

## Uso de IA

Esta implementação e sua documentação receberam auxílio de ChatGPT. Para o trabalho acadêmico, a equipe deve registrar esse uso e as revisões efetivamente realizadas pelos integrantes.
