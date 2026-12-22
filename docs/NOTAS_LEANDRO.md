# Notas do Leandro

Diário do projeto: o que aconteceu, quando, e onde está cada roadmap.

## Roadmaps: situação em 2026-12-22

### Abertos (`docs/ROADMAPS/`)

- **[Founder Customer, Ofícios e Controladoria](ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md)** (FC): o roadmap mãe.
  - FC0 feito (commit `3ed306f`).
  - FC2 feito, com pontas abertas: e-mail de convite e parte do passo 8 (commit `7983be3`).
  - FC1 (provas técnicas) só tem a PR1 em `scripts/proofs/pr1_durable_flow`.
  - FC3, FC4, FC5, FC6 e FC6b construídos e testados localmente em 21/12. O que depende de Azure ficou anotado por passo.
  - FC7: só o passo 0 (console da plataforma). Os passos 1 a 4 acontecem no escritório.
  - FD (descoberta) e FC8 (ativação) dependem do cliente.
- **[Sala do escritório](ROADMAPS/ROADMAP_OFFICE_ROOM_2026-12-21.md)** (OR): OR0 a OR4 feitos em 21/12. Fica aberto só por causa do OR5 (presença), não planejado.
- **[Encontros na sala](ROADMAPS/ROADMAP_OFFICE_ENCOUNTERS_2026-12-21.md)** (EN): EN0 a EN3 feitos em 21/12. Fica aberto só por causa do EN4 (chat unificado com Google Chat), não planejado.
- **[Relatórios e dados para o gestor](FINISHED_ROADMAPS/ROADMAP_OFFICE_MANAGER_REPORTS_2026-12-22.md)** (MR): proposto em 22/12, com D-MR1 a D-MR5, D-MR12 e D-MR14 decididos.
  - **Em construção**: já há código MR1, MR3, MR4, MR5 e MR6 no working tree, mas o status do documento ainda diz "nothing built".
- **[Painel como Quadro e Lista](ROADMAPS/ROADMAP_PAINEL_BOARD_AND_LIST_2026-12-22.md)** (PU): proposto em 22/12, com D-PU1 a D-PU3 decididos. Espera o MR0 para começar.
- **[Mapa de acessos](ROADMAPS/ROADMAP_ACCESS_MAP_2026-12-22.md)** (AM): proposto em 22/12, nada construído. Os defaults do §4 esperam decisão.

### Finalizados (`docs/FINISHED_ROADMAPS/`)

- **[Navegação, dois tipos de papel e perfil da equipe](FINISHED_ROADMAPS/ROADMAP_TEAM_PROFILE_AND_NAV_2026-12-21.md)** (TP0 a TP5), 21/12.
- **[Eventos do escritório e atribuição de tarefas](FINISHED_ROADMAPS/ROADMAP_OFFICE_EVENTS_AND_ASSIGNMENT_2026-12-21.md)** (EV0 a EV6), 21/12.
- **[Rede de atores do escritório](FINISHED_ROADMAPS/ROADMAP_OFFICE_ACTOR_NETWORK_2026-12-22.md)** (RA0 a RA4), 22/12.

## 2026-12-21

- 08:54, primeiro commit (`f811b13`). Entram o documento do projeto v2.0 e a proposta comercial do Projeto ARCO.
- Escrito o roadmap do cliente fundador (FC), com as seis exigências desde a primeira entrega: Azure, Gemini com a chave do cliente (BYOK), MCP somente leitura (BYOA), fluxos tipados em LangGraph, escritório virtual e criptografia pós-quântica.
- Manhã:
  - FC0 fechado (09:17): ambiente conda `andar42`, ports do Kirya. O que veio de lá está em `COPIED_FROM_KIRYA_2026-12-21.md`.
  - FC2 fechado (10:44): núcleo da plataforma, login Google, trilha de auditoria, RLS por tenant, idempotência.
- Final da manhã e tarde, construídos e testados localmente:
  - FC3: camada de fluxo, com definição, validador, compilador, worker e timers.
  - FC4: entrada por e-mail, planilhas e abertura de caso.
  - FC5: prazos, Gemini, minuta, revisão e envio.
  - FC6: escritório, visão do fluxo, MCP e saúde.
- Tarde:
  - FC6b: interface e configurações. Migração da lib visual para shadcn/ui, Painel em TanStack Table, sala em pixel art com avatares LPC, a vista "Rede" e a página de papéis.
  - FC7, passo 0: console do operador da plataforma.
  - Commit `066622c`, "migração de lib visual e ajustes" (19:33), o último commit até agora.
- Docs de referência do dia: `FLOW_LAYER`, `INTAKE_AND_CASES`, `DEADLINES_ANSWERS_AND_ALERTS`, `OFFICE_FLOW_VIEW_HEALTH_AND_MCP`, `CRYPTO_INVENTORY`, os guias em `PLATFORM_GUIDE/` e os mockups em `mockups_2026-12-21/`.
- Noite, quatro roadmaps escritos e construídos no mesmo dia:
  - TP: o Painel virou vista do Escritório. Papel na plataforma e papel no escritório ficaram separados. Entrou o perfil (profissão e senioridade), que descreve mas não autoriza (D-TP1).
  - OR: a sala ocupa a tela, com pan e zoom no estilo Gather. Estações por equipe, com agentes sentados como pessoas. Avatar andando pelo teclado ou controle. Trocar alguém de estação muda a função.
  - EV: tabela `office_events` e o vocabulário de eventos. Vista "Eventos", toda decisão atribuída a uma pessoa, e a coluna "Com quem" com Assumir e Atribuir.
  - EN: menu ao chegar perto de um colega (Nada, Deixar recado, Ver o que está fazendo), recados e o popup com o trabalho da área.

## 2026-12-22

- Rede de atores (RA0 a RA4) finalizada e movida para `FINISHED_ROADMAPS`. Pessoas, agentes e sistemas em três colunas, painel lateral do ator e "seguir um caso". O desenho saiu do React Flow para HTML com SVG.
- Escrito o roadmap MR (relatórios para o gestor) e tomadas as decisões D-MR1 a D-MR5, D-MR12 e D-MR14:
  - números por pessoa entram no escopo;
  - catálogo de indicadores da plataforma, genérico para qualquer template;
  - Gemini Enterprise, Claude e ChatGPT web como assistentes;
  - `/mcp/` aberto para a internet.
- O D-MR2 respondeu o D-EN6: o "Hoje" de um colega fica visível.
- Começou a construção do MR: indicadores, exportações, ferramentas MCP do gestor e da equipe, política de assistentes de IA e o resumo por e-mail. Migrações `e5a7c9b1d3f6`, `f6b8d0a2c4e7` e `a7c9e1b3d5f8`.
- Escrito o roadmap PU: um Painel só, com layouts Quadro e Lista. O look "Cartões" sai.
- Escrito o roadmap do mapa de acessos (AM): o que a service account alcança, por conta, recurso e arquivo.
- Análise de [como o SIGO entra como nó de triagem de conflitos](SIGO_CONFLICT_SCREENING_AS_A_NODE_2026-12-22.md). Proposta: trazer só a busca de clientes, e não portar o SIGO como serviço.

## Pendências a lembrar

- Commitar o trabalho desde `066622c`: TP, OR, EV, EN, RA e o MR em andamento.
- Atualizar o status do roadmap MR, que ainda diz "nothing built".
- O cabeçalho do roadmap da Rede de atores ainda diz "Status: Proposed", embora o Progress diga "Finished".
