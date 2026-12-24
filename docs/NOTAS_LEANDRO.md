# Notas do Leandro

Diário do projeto: o que aconteceu, quando, e onde está cada roadmap.

## Roadmaps: situação em 2026-12-24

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
- **[Mapa de acessos](ROADMAPS/ROADMAP_ACCESS_MAP_2026-12-22.md)** (AM): proposto em 22/12, nada construído. Os defaults do §4 esperam decisão.

### Finalizados (`docs/FINISHED_ROADMAPS/`)

- **[Navegação, dois tipos de papel e perfil da equipe](FINISHED_ROADMAPS/ROADMAP_TEAM_PROFILE_AND_NAV_2026-12-21.md)** (TP0 a TP5), 21/12.
- **[Eventos do escritório e atribuição de tarefas](FINISHED_ROADMAPS/ROADMAP_OFFICE_EVENTS_AND_ASSIGNMENT_2026-12-21.md)** (EV0 a EV6), 21/12.
- **[Rede de atores do escritório](FINISHED_ROADMAPS/ROADMAP_OFFICE_ACTOR_NETWORK_2026-12-22.md)** (RA0 a RA4), 22/12.
- **[Painel como Quadro e Lista](FINISHED_ROADMAPS/ROADMAP_PAINEL_BOARD_AND_LIST_2026-12-22.md)** (PU0 a PU2), 22/12.
- **[Relatórios e dados para o gestor](FINISHED_ROADMAPS/ROADMAP_OFFICE_MANAGER_REPORTS_2026-12-22.md)** (MR0 a MR6), 22/12. O MR7 só será planejado quando os dados dele existirem. As duas conferências que só pessoas fazem, com os assistentes reais pela internet, ficam para o piloto.
- **[Data center e cozinha do escritório](FINISHED_ROADMAPS/ROADMAP_OFFICE_DATA_CENTER_AND_KITCHEN_2026-12-22.md)** (DC0 a DC4), 22/12.
- **[Peças de lego da ontologia](FINISHED_ROADMAPS/ROADMAP_ONTOLOGY_LEGO_PIECES_2026-12-22.md)** (ON0 a ON7), 22/12. Os defaults além de D-ON2 e D-ON6 esperam confirmação; o ON4 passo 5 espera o escritório.
- **[Construtor visual de fluxos e rótulos do escritório](FINISHED_ROADMAPS/ROADMAP_VISUAL_FLOW_BUILDER_AND_TENANT_LABELS_2026-12-22.md)** (WB0 a WB6), 22/12. Os defaults além de D-WB1 e D-WB2 esperam confirmação.
- **[Tela de seleção de escritório](FINISHED_ROADMAPS/ROADMAP_TENANT_SELECTION_SCREEN_2026-12-23.md)** (TS0 a TS5), 23/12.
- **[Início da plataforma e escopo do escritório em cada página](FINISHED_ROADMAPS/ROADMAP_PLATFORM_HOME_AND_TENANT_SCOPE_2026-12-24.md)** (PH0 a PH5), 24/12.
- **[Passos com modelo, níveis de automação, modelo por passo e subfluxos compartilhados](FINISHED_ROADMAPS/ROADMAP_MODEL_STEPS_AND_SHARED_SUBFLOWS_2026-12-24.md)** (MS1 a MS6), 24/12. O D-7 (outros provedores além do Gemini) segue aberto.
- **[Construtor de templates via MCP](FINISHED_ROADMAPS/ROADMAP_MCP_TEMPLATE_BUILDER_2026-12-24.md)** (BM1 a BM5), 24/12. Falta a conferência com um assistente de verdade (Claude Code ou Desktop) numa plataforma rodando.
- **[Assistentes no console da plataforma](FINISHED_ROADMAPS/ROADMAP_CONSOLE_ASSISTANTS_2026-12-24.md)** (CA1 a CA5), 24/12. Todas as decisões do §7 como recomendado. Falta a conferência da troca de endereços de retorno com um login de verdade no Google.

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

## Pendências a lembrar (situação em 2026-12-24)

- Commitar o trabalho desde `d343ecb`: o roadmap PH (início da plataforma), o roadmap MS, o roadmap BM e o roadmap CA. Os anteriores, TP, OR, EV, EN, RA, MR, PU, DC, ON, WB e TS, já estão commitados.
- Aplicar no Azure as três migrações do MS (`c5e7a9b1d3f4`, `d6f8b0c2e4a5`, `e7a9c1d3f5b6`) e a do CA (`f8b0d2e4a6c7`), sem ações destrutivas.
- Ligar o construtor de templates onde for usado: ligar `MCP_ENABLED` e `MCP_BUILDER_ENABLED` no `.env`, registrar o Claude Code na aba Assistentes do console e marcar o uso "Construtor de templates". Depois, conectar o Claude Code em `/mcp-build/` e montar um modelo de verdade conversando.
- Quando o app do Google for verificado: ligar "Session age claims" e pedir `auth_time` e `amr`, para que a troca de endereços de retorno exija uma senha digitada de novo (hoje vale um novo login pelo Google, sem senha obrigatória).
- O cabeçalho do roadmap da Rede de atores ainda diz "Status: Proposed", embora o Progress diga "Finished".
- O cabeçalho do roadmap FC ainda diz "nothing built", embora FC0 a FC6b e o passo 0 do FC7 estejam feitos.

## 2026-12-24

- Preparar o workflow builder como uma linguagem que pode ser usada via um MCP builder de forma que um LLM (de um AI cliente externo ou interno à plataforma) possa, por meio de linguagem natural, estruturar um workflow do zero.
- Discussão sobre micro-ações (abrir o e-mail, ler corpo e anexos, classificar a intenção, extrair entidades) dentro das macro-ações. Viraram o roadmap [passos com modelo, níveis de automação, modelo por passo e subfluxos compartilhados](FINISHED_ROADMAPS/ROADMAP_MODEL_STEPS_AND_SHARED_SUBFLOWS_2026-12-24.md) (MS), escrito, decidido (D-2 a D-6 como recomendado; D-7, outros provedores além do Gemini, segue aberto) e construído no mesmo dia:
  - A linha entre passo e trabalho dentro do passo: ler o e-mail na memória fica no código; classificar, extrair e decidir são passos do fluxo.
  - MS1: decisões com `equals`, `in`, `above`, `below`, `present` e `all`, conferidas pelo tipo do valor.
  - MS2: `entry.extract`, que lê o e-mail e os anexos antes de existir o caso.
  - MS3: listas de opções em `ontology.yaml` e `entry.classify`. A confiança do próprio modelo nunca tira uma dúvida (D-6).
  - MS4: níveis de automação. O autor do modelo permite que uma regra decida uma tarefa; o escritório escolhe, por projeto, se uma pessoa confere sempre, só na dúvida ou nunca. Uma aprovação de pagamento ou envio só é dada por regra abaixo de um limite do escritório, e nunca é recusada por regra (D-2).
  - MS5: perfis de modelo de IA (`model_profiles` em `template.yaml`), vários modelos por escritório, e cada projeto escolhe qual modelo atende cada perfil (D-3, D-4). Toda chamada ao modelo registra fluxo, passo e perfil; o projeto mostra tokens por passo.
  - MS6: bibliotecas (`kind: library`), fluxos que outros modelos usam como subfluxo, copiados para dentro do modelo e congelados na publicação (D-5). Só bibliotecas públicas.
  - Migrações `c5e7a9b1d3f4`, `d6f8b0c2e4a5` e `e7a9c1d3f5b6`, aplicadas só no banco local.
  - O que ficou diferente do plano está no §10 do roadmap: os perfis não são escolhidos na instalação, ainda não há preço por modelo (só tokens), o estúdio não abre o fluxo de uma biblioteca em modo leitura, e os números da automação ficam na página do projeto, não no Painel.
  - Docs atualizados: `FLOW_LAYER`, `ONTOLOGY_SYSTEM`, `WORKFLOW_STUDIO`, `INTAKE_AND_CASES`, `OFFICE_FLOW_VIEW_HEALTH_AND_MCP`, `docs/README.md` e os guias do estúdio, da administração, do console e do Painel.
- A nota do MCP builder (primeira linha do dia) virou o roadmap [construtor de templates via MCP](FINISHED_ROADMAPS/ROADMAP_MCP_TEMPLATE_BUILDER_2026-12-24.md) (BM), escrito, decidido (todas as recomendações do §7) e construído no mesmo dia:
  - Um segundo servidor MCP, `/mcp-build/`, só para a equipe Andar 42: escopo próprio (`andar42:build`), só um operador da plataforma aprova, só os assistentes da lista `MCP_BUILDER_CLIENTS` (depois trocada pelo uso marcado no console, roadmap CA), e o papel de operador é conferido de novo a cada chamada. Um token abre um servidor só.
  - Quinze ferramentas: ler o guia, os modelos, os rascunhos, as peças e os problemas; criar um modelo (sempre privado ao escritório), começar um rascunho, gravar e remover arquivos inteiros (cada gravação já responde os problemas); simular, acompanhar e comparar. Nenhuma publica, instala, apaga ou mexe no desenho.
  - Um guia da linguagem para o assistente (`builder_guide.md`), com a ordem de escrever as partes (`vocabulary.yaml` por último) e cada regra dos problemas; testes garantem que ele descreve todo arquivo e lista toda regra.
  - O estúdio lê o rascunho de novo quando a janela volta ao foco, e a página de consentimento mostra o pedido do construtor à parte.
  - Achado no caminho: com o `intake_flow` apontando para um fluxo ainda não escrito, os problemas do rascunho davam erro 500 também no estúdio. Corrigido, com teste.
  - Docs atualizados: `WORKFLOW_STUDIO` (§12 novo), `OFFICE_FLOW_VIEW_HEALTH_AND_MCP`, `docs/README.md`, o `README.md` da raiz e o guia do estúdio. Sem migração.
- Não havia tela para registrar os assistentes de IA: só o script e a lista do `.env`. Depois de estudar como o Kirya Core faz (lá a lista é configuração revisada, sem tela), escolhi a tela com a troca dos endereços de retorno protegida. Virou o roadmap [assistentes no console da plataforma](FINISHED_ROADMAPS/ROADMAP_CONSOLE_ASSISTANTS_2026-12-24.md) (CA), construído no mesmo dia:
  - Os usos de cada assistente viraram dados: a coluna `scopes` (`andar42:read`, oferecido aos escritórios; `andar42:build`, o construtor). Substitui o `MCP_BUILDER_CLIENTS`, e uma mudança vale na próxima chamada, sem reiniciar. Um assistente novo não é oferecido a ninguém até ganhar um uso.
  - A aba Assistentes do console: registrar, mudar nome e usos, desativar (pede o nome digitado quando há escritórios ou conexões), ativar de novo (a escolha de cada escritório volta), e os valores a colar no assistente. O alcance aparece como contagem, sem dizer quais escritórios.
  - A troca dos endereços de retorno é um passo à parte: nome digitado, login nos últimos 5 minutos e aviso a todos os operadores por 7 dias, acima das abas do console.
  - Achado no caminho: o Google não aceita pedido de novo login com senha (`prompt=login`, `max_age`). Então a prova é um novo login pelo Google, que um cookie roubado do Andar 42 não consegue fazer, mas que não obriga a digitar a senha. Anotado nas pendências.
  - A sessão agora guarda a hora do login (`auth_time`), mantida na renovação e na troca de escritório.
  - O script `register_ai_client.py` chama o mesmo serviço e ganhou `--scope`. Migração `f8b0d2e4a6c7`, aplicada só no banco local.
  - Docs atualizados: `OFFICE_FLOW_VIEW_HEALTH_AND_MCP`, `WORKFLOW_STUDIO` §12, `docs/README.md`, o `README.md` da raiz e o guia do console.
