# Andar 42

**Documento de projeto · v1.0 · 20/12/2026**

Produto independente multi-tenant e aplicação ao escritório de advocacia.

<a id="p2"></a>

## O que construir primeiro

Uma equipe deve conseguir receber um ofício, decidir se pode abrir o caso, revisar o prazo e demonstrar o que fez. O primeiro teste do Andar 42 é concluir esse percurso e conseguir repeti-lo em outro escritório por configuração.

> **Decisão de produto.** Lançar de forma independente. O projeto jurídico será uma instalação de um modelo versionado. Identidade, dados e execução devem funcionar mesmo sem conexão com a Kirya.

### Roteiro do documento

- [O trabalho que o produto organiza](#p3)
- [Do produto ao projeto de um cliente](#p4)
- [Casos de uso e limites do MVP](#p5)
- [Histórias da equipe de operação](#p6)
- [Histórias de gestão e configuração](#p7)
- [Escolha do motor de execução](#p8)
- [Editor, formulários e escritório](#p9)
- [O que extrair do Kirya Core](#p10)
- [Agency e Metamorph como precedentes](#p11)
- [Como duplicar sem perder o controle](#p12)
- [Stack sugerida e restrição Google](#p13)
- [Serviços e fronteiras da aplicação](#p14)
- [Modelo de dados e autoridade](#p15)
- [APIs, eventos e ações irreversíveis](#p16)
- [Topologia de referência no Google Cloud](#p17)
- [Isolamento, sigilo e ciclo de vida](#p18)
- [Operação, custos e recuperação](#p19)
- [Painel para organizar o dia](#p20)
- [Escritório virtual para acompanhar o fluxo](#p21)
- [Uma linguagem visual e um só estado](#p22)
- [Da edição à execução de um fluxo](#p23)
- [Catálogo mínimo de componentes](#p24)
- [Exemplo de definição e controle de IA](#p25)
- [Acoplamento gradual à Kirya](#p26)
- [Ontologia, trilha e conversa com os dados](#p27)
- [O que as notas do escritório pedem](#p28)
- [Como criar o projeto no Andar 42](#p29)
- [Configuração de referência do escritório](#p30)
- [Entrada, conflito e abertura do caso](#p31)
- [Da demanda à próxima providência](#p32)
- [As dez funções do escritório virtual](#p33)
- [Os três relógios da controladoria](#p34)
- [Gmail, documentos e sistemas externos](#p35)
- [Pasta, evidência e transferência](#p36)
- [OF-042 do início ao fim](#p37)
- [Homologação e critérios de ativação](#p38)
- [Produtos de mercado para estudar](#p39)
- [Produtividade e preço do primeiro caso](#p40)
- [Plano de entrega e decisões em aberto](#p41)
- [Fontes e rastreabilidade](#p42)

### Como interpretar as propostas

As notas de 17/12 e os fluxos de 19/12 sustentam o caso inicial. As arquiteturas, interfaces, nomes de campos, metas e estimativas deste documento são propostas. Os exemplos usam dados fictícios. As últimas páginas registram fontes e pontos que exigem confirmação.

<a id="p3"></a>

## O trabalho que o produto organiza

O Andar 42 é uma plataforma de operação de processos. Cada caso reúne documentos, mensagens, decisões, pendências e prazos que hoje uma pessoa precisa reconstruir consultando várias ferramentas.

### O que muda na rotina

Uma mensagem chega com um anexo. Alguém precisa descobrir a que caso ela pertence, quem tem competência para decidir e se há prazo. Ao abrir o Andar 42, essa pessoa encontra a mensagem, a página relevante, uma sugestão, a ação autorizada e o responsável pela etapa seguinte. Se faltar algo, a fila mostra o impedimento.

O escritório virtual torna essa divisão de trabalho visível. Uma mesa representa uma função, como recepção ou controladoria. O usuário vê que a controladoria aguarda uma decisão, seleciona a mesa e chega à evidência. Quem prefere uma tabela resolve a mesma pendência pelo painel.


```mermaid
flowchart TD
  n0["Entrada ou mudança"]
  n1["Caso e histórico"]
  n2["Regra verificável"]
  n3["Proposta da IA"]
  n4["Decisão humana"]
  n5["Efeito autorizado"]
  n6["Comprovante e próxima tarefa"]
  n0 --> n1
  n1 --> n2
  n1 --> n3
  n1 --> n4
  n2 --> n5
  n3 -->|"revisão"|n4
  n4 --> n5
  n5 --> n6
```

*A mesma operação pode ser acompanhada pela fila, pelas mesas ou pelo histórico.*

### Quem compra e por quê

O sócio ou diretor compra capacidade para absorver volume e evidência de execução. A coordenação ganha uma fila com responsáveis e escalonamento. A pessoa que faz o trabalho ganha contexto para tomar decisões. TI precisa controlar acessos, custos e integrações sem manter uma aplicação por cliente.

> **Métrica principal.** Casos concluídos no prazo, com evidência completa, por 100 horas humanas. Acompanhar em paralelo erros críticos, retrabalho e pendências vencidas para evitar que velocidade esconda perda de qualidade.

<a id="p4"></a>

## Do produto ao projeto de um cliente

O tenant é a organização contratante. O projeto define uma operação dentro dela. Um escritório pode ter vários projetos e milhares de casos sem replicar a instalação do software.


```mermaid
flowchart TD
  n0["Catálogo de modelos"]
  n1["Tenant A • escritório"]
  n2["Tenant B • escritório"]
  n3["Projeto de ofícios A"]
  n4["Outros casos A"]
  n5["Projeto de ofícios B"]
  n6["OF-042"]
  n7["OF-043"]
  n1 --> n3
  n1 --> n4
  n2 --> n5
  n0 -->|"instala"|n3
  n0 -->|"instala"|n5
  n3 --> n6
  n3 --> n7
```

*O modelo contém as definições. Cada instalação cria suas próprias conexões e permissões.*

| Unidade | O que contém | Limite de responsabilidade |
| --- | --- | --- |
| Plataforma | Motor, editor, formulários, trilha, identidade, políticas, medição e conectores. | O código comum não contém nomes de escritórios, regras de contagem ou colunas de clientes. |
| Modelo de projeto | Tipos de caso, fluxos, papéis, formulários, mapas de dados, testes e layout das mesas. | Versionado e distribuível. Só leva exemplos sintéticos e referências abstratas a conexões. |
| Tenant | Membros, grupos, plano, região, limites e credenciais da organização. | Uma pessoa com dois vínculos precisa trocar explicitamente de organização. |
| Projeto | Versão instalada, responsáveis, carteiras, calendários, conexões, regras e permissões. | Nenhum acesso implícito a outro projeto ou a todas as carteiras. |
| Caso | Objeto de negócio com sua linha do tempo. Pode acumular vários fluxos e reaberturas. | Preserva a história mesmo quando uma execução termina. |
| Execução | Uma tentativa lógica de cumprir um fluxo, fixada a uma versão, com etapas e esperas. | Retentar uma etapa mantém a identidade do efeito. Abrir nova demanda cria outra execução. |

> **Teste de reutilização.** Instalar o mesmo modelo em B com outra caixa, outro Drive e outro calendário. A implantação deve funcionar sem alteração de código e sem expor sequer a quantidade de casos de A.

<a id="p5"></a>

## Casos de uso e limites do MVP

O caso jurídico organiza o desenvolvimento. Os demais cenários servem para testar se o modelo de dados e o catálogo de etapas são suficientemente gerais.

| Operação | Entrada e trabalho | Decisão reservada | Indicador |
| --- | --- | --- | --- |
| Ofícios · piloto | E-mail, partes, conflito, prazo, minuta e retorno. | Liberação, prazo jurídico e envio. | Tempo até triagem e prazo validado. |
| Demais casos jurídicos | Formulário, documentos e memorando de abertura. | Aceite do caso e escolha da equipe. | Cadastros com todos os campos essenciais. |
| Compras | Solicitação, cotações, quadro comparativo e ordem. | Alçada de despesa e fornecedor. | Tempo até aprovação e desvios de alçada. |
| Seguros | Aviso, apólice, laudo e pedido de documentos. | Cobertura, exceções e pagamento. | Pendências documentais por sinistro. |
| Cadastro de fornecedor | Dados, certificados, vigências e verificações. | Ativação e atualização bancária. | Dias até cadastro completo. |
| Financeiro | Comprovante, conciliação e regra de contrato. | Cobrança excepcional e baixa. | Divergências por lote. |

### Um núcleo que sobrevive à troca de vertical

A mesma etapa de conferir evidência deve exibir tanto uma data em um ofício quanto um valor de cotação. O projeto define os campos e a função habilitada. Se a operação de compras exigir um novo conector de ERP, ele entra no catálogo com contrato e testes próprios. A lógica de escolha de fornecedor fica no modelo de compras.

### Primeiro corte de entrega

**P0.** Configuração assistida, um modelo jurídico, conectores Google, fila, identificação, decisão de conflito, pasta, três prazos, minuta revisável, registro de saída e providência. Painel e escritório simplificado com as mesmas ações. Publicação por equipe autorizada.

**P1.** Edição mais ampla, OCR conforme a amostra, Legal One se contratado, consulta conversacional, memorando de outros casos e novos modelos. Transferência e faturamento dependem de validação do escritório.

> **Fora do piloto.** Decisão jurídica autônoma, protocolo judicial, migração em massa, execução de código arbitrário por clientes e cobrança automática.

<a id="p6"></a>

## Histórias da equipe de operação

As histórias descrevem o resultado esperado. Os critérios de aceite podem virar testes de ponta a ponta com caixas e documentos sintéticos.

| ID · papel | Necessidade | Aceite observável |
| --- | --- | --- |
| 01 · Triagem | Quero ver cada mensagem uma vez para não abrir dois casos. | Ao receber duas notificações da mesma mensagem, a fila exibe uma entrada. Anexos de mesmo nome mantêm identidades distintas. |
| 02 · Recepção | Quero escolher um caso quando houver homônimos. | Com dois candidatos, vejo somente os permitidos. Até resolver o vínculo, nenhum arquivo vai para a pasta de cliente. |
| 03 · Conflito | Quero bloquear ou liberar a abertura com justificativa. | Ao bloquear, não surge pasta nem linha de ofício. Nova decisão registra autor e motivo, preservando a anterior. |
| 04 · Controle | Quero conferir cada prazo na fonte antes de ativá-lo. | A tela mostra trecho, página, fuso e política. Uma data incompleta gera pendência com dono. Alterá-la conserva o valor anterior. |
| 05 · Redação | Quero usar o modelo correto e localizar a origem das afirmações. | Ao gerar minuta, vejo versão, campos sem fonte e links para os trechos. Se o modelo falha, consigo redigir manualmente. |
| 06 · Revisão | Quero autorizar uma versão específica para destinatários conhecidos. | Editar cópia, corpo, anexo ou destinatário após a aprovação invalida o envio e reabre a revisão. |
| 07 · Secretaria | Quero saber se o envio gerou a providência esperada. | Quando o Gmail confirma e a sincronização lê a saída, há uma tarefa por regra. Se o estado for incerto, vejo reconciliação pendente. |
| 08 · Coordenação | Quero redistribuir trabalho sem perder os prazos. | Ao transferir a tarefa, o novo responsável recebe o alerta. O prazo original e o histórico de atribuições permanecem. |

### Exemplo de aceite negativo

Dada uma minuta aprovada às 10h, se às 10h02 o revisor perde acesso à carteira e às 10h03 a fila tenta enviar, o serviço reavalia a autorização. O envio fica suspenso e uma tarefa de nova aprovação entra na fila. O registro anterior continua visível para auditoria.

<a id="p7"></a>

## Histórias de gestão e configuração

Um produto multi-tenant precisa permitir implantação, atualização, suspensão e saída de um cliente por procedimentos repetíveis.

| ID · papel | Necessidade | Aceite observável |
| --- | --- | --- |
| 09 · Implantação | Quero instalar um modelo e descobrir o que falta conectar. | O assistente enumera capacidades, aponta campos sem mapeamento e bloqueia publicação com dependência obrigatória ausente. |
| 10 · Administração | Quero limitar uma equipe a uma carteira. | Uma busca, URL direta, exportação, notificação ou consulta MCP não revela o conteúdo nem a existência de itens restritos. |
| 11 · Analista | Quero experimentar uma alteração antes de publicar. | A simulação produz o caminho, as regras e as chamadas previstas sem escrever no provedor. A versão antiga continua executável. |
| 12 · Gestor | Quero alternar entre escritório e painel sem refazer a busca. | O mesmo projeto, caso, período, mesa, tarefa e filtros permanecem na troca. A contagem coincide sob a mesma revisão. |
| 13 · Auditoria | Quero explicar por que um envio foi autorizado. | Consigo relacionar regra, autor, versão, aprovação e recibo externo sem abrir o corpo da mensagem no log técnico. |
| 14 · TI | Quero antecipar interrupções de uma conexão. | A tela distingue validade conhecida, expiração indeterminada e último teste. Revogar OAuth suspende só os fluxos dependentes. |
| 15 · Sócio | Quero saber onde há espera e quanto custa cada caso. | O painel separa tempo humano, fila e tempo de máquina. Custos incompletos vêm marcados com cobertura ou ausência de dados. |
| 16 · Agente pessoal · P1 | Quero perguntar o que depende de mim hoje. | A resposta informa instante de atualização, fonte e link sob minha identidade. Não consegue aprovar uma minuta por conversa. |

### Definição de pronto

Para cada história, mostrar caminho feliz, falha segura, repetição e tentativa sem permissão. Registrar evidência de teste, versão usada e responsável. Antes do piloto, um segundo tenant sintético deve acompanhar toda a suíte.

<a id="p8"></a>

## Escolha do motor de execução

Recomendo testar primeiro Temporal com um catálogo pequeno de etapas configuráveis. A alternativa é Flowable se a modelagem BPMN e as tarefas humanas prontas pesarem mais que o reaproveitamento do Agency.

| Candidato | Vantagem relevante | Custo que permanece | Decisão proposta |
| --- | --- | --- | --- |
| [Temporal](https://github.com/temporalio/temporal) · MIT | Espera durável, sinais, timers e retomada. Já aparece no Agency. | Construir fila humana, publicação do grafo, políticas e operação do serviço. | Primeira prova técnica com SDK Python. |
| [Flowable](https://github.com/flowable/flowable-engine) · Apache 2.0 | BPMN, processos, decisões e tarefas humanas no ecossistema Java. | Adicionar runtime Java, mapear domínio e avaliar UI e módulos comerciais. | Comparar se analistas precisarem editar BPMN diretamente. |
| [Conductor OSS](https://github.com/conductor-oss/conductor) · Apache 2.0 | Definições declarativas e orquestração de serviços. | Provar aprovações, versionamento e isolamento com a pilha atual. | Reserva se o interpretador de grafo ficar caro. |

### Prova comparável em até cinco dias úteis

**Cenário comum.** Receber um documento, executar uma extração simulada, solicitar revisão, disparar lembrete e escrever em um provedor falso. Interromper o worker durante a espera, subir nova versão do fluxo e responder duas vezes à aprovação antiga.

**Critérios eliminatórios.** Recuperar a espera sem intervenção no banco, concluir a versão original, gerar apenas um efeito, recusar a decisão duplicada e reconstruir a trilha. Incluir um acesso negado entre tenants e um sinal que chega antes do início da espera.

**Como pontuar.** Para opções aprovadas, atribuir 0 a 5 em recuperação e testes (30%), tarefas humanas e tempo de implementação (25%), reuso Kirya (20%), operação e custo (15%) e autonomia de quem modela (10%). Guardar código, horas e falhas do teste. Não houve benchmark nesta etapa.

> **Regra de escolha.** Adotar um único motor no produto. Se BPMN for requisito de intercâmbio, testar Flowable com um modelo real antes de decidir implementar tradução de grafos.

<a id="p9"></a>

## Editor, formulários e escritório

O editor deve produzir uma definição que o servidor consiga validar sem abrir a interface. Essa fronteira permite trocar o editor ou trocar o motor sem redesenhar cada projeto.

| Projeto | Aplicação no Andar 42 | O que validar antes de incorporar |
| --- | --- | --- |
| [React Flow](https://github.com/xyflow/xyflow) · MIT | Base recomendada para arrastar etapas, conectar portas e exibir erros. | Serializar somente IDs, tipos e parâmetros aprovados. Manter coordenadas no layout. |
| [Workflow Builder](https://github.com/synergycodes/workflowbuilder) · Apache 2.0 | Acelerar uma prova de editor integrado ao Temporal. | Importar e exportar a definição própria. Medir dependências do runtime e esforço para nós jurídicos. |
| [JSON Forms](https://github.com/eclipsesource/jsonforms) · MIT | Gerar revisão e configuração com JSON Schema. | Campos condicionais, acessibilidade e validação no servidor. Criar componente próprio de evidência. |
| [PixiJS](https://github.com/pixijs/pixijs) · MIT | Renderizar mesas, pessoas e estados quando a cena crescer. | Começar em SVG e HTML. Migrar a cena se o desempenho justificar. Manter ações no DOM. |
| [Claw Empire](https://github.com/GreenSheep01201/claw-empire) e [Pixel Agents](https://github.com/pablodelucca/pixel-agents) | Estudar como representar atividade de agentes e passagem de trabalho. | Usar como referência de interação. Criar arte própria e conferir permissões de cada ativo. |
| [Langflow](https://github.com/langflow-ai/langflow) · MIT | Referência para configurar modelo, ferramentas e testes de um nó de IA. | Evitar uma segunda definição do fluxo operacional. Exigir saída tipada e permissões explícitas. |

### Integrações e documentos

Avaliar [Activepieces](https://github.com/activepieces/activepieces) para conectores pouco frequentes. Antes de incorporar o editor, verificar os termos de distribuição e dos módulos comerciais. Para [n8n](https://docs.n8n.io/sustainable-use-license/), validar especificamente o uso de credenciais de clientes e o licenciamento do serviço hospedado.

Testar [Docling](https://github.com/docling-project/docling) contra amostras digitalizadas se houver liberdade de execução. No cenário restrito ao Google, avaliar Document AI. Comparar erros em datas, conservação de páginas e custo por documento útil.

> **Controle de dependências.** Registrar versão, licença do componente e dos ativos, avisos, responsável e alternativa de saída. As licenças citadas são indicações dos repositórios consultados. A versão efetivamente distribuída exige uma conferência própria.

<a id="p10"></a>

## O que extrair do Kirya Core

Reutilizar contratos e práticas de governança preservando o funcionamento local. A inspeção foi de leitura, no repositório kirya_core, revisão 5f919224c2c0. Os caminhos abaixo partem de backend/app/.

| Área | Referência conferida | Aplicação e limite |
| --- | --- | --- |
| Catálogo de conectores | `connectors/contracts.py` e `connectors/runtime_registry.py` | Adaptar o padrão de contexto, teste de conexão e registro de adaptadores. Acrescentar contrato explícito de leitura e efeito. |
| Workspace | `connectors/google_workspace_runtime.py` | O adaptador lido sincroniza atividade. Usar como referência de configuração. Implementar captura de mensagem, anexos e escrita em Drive, Sheets e Gmail. |
| Identidade e escopo | `services/tenant_google_jit.py`, `services/authorization.py` | Tomar o tenant da sessão validada. Associar usuário a projeto e carteira. Evitar importar todo o modelo de diretório corporativo. |
| Ferramentas | `services/agent_projects.py`, `services/agent_resource_grants.py` | Mapear capacidades por instalação. Preparar referência externa de projeto e concessão para a fase federada. |
| Decisão | `services/policy_decision.py`, `services/approval_requests.py` | Preservar distinção entre permitir, negar e pedir aprovação. Aplicar política local antes de acessar uma ferramenta. |
| Auditoria | `services/activity_trail.py`, `api/app_trail.py` e `services/app_trail.py` | Manter eventos locais detalhados e exportar apenas ações e chaves aceitas pelo Core. Validar origem e repetição por ID. |

### Onde termina a reutilização

Criar no Andar 42 os conceitos de caso, etapa de negócio, mesa, prazo, minuta, fila e providência. O grafo corporativo pode representar capacidades e dependências no futuro. Manter os registros jurídicos no domínio e armazenamento do produto.

> **Primeira extração.** Escrever testes de contrato para conexão válida, conexão revogada, ausência de tenant, permissão revogada e registro duplicado. Só então portar os trechos úteis e remover dependências de ETL ou de tabelas do Core.

<a id="p11"></a>

## Agency e Metamorph como precedentes

O Agency oferece um padrão de execução governada. O Metamorph oferece um caminho de integração gradual. Ambos ajudam a reduzir o trabalho do produto independente.

### Kirya Agency · aba21304e340

Em `workflows/procurement.py`, a prova de conceito usa Temporal para ordenar atividades e esperar. Uma decisão gravada no PostgreSQL é relida ao retomar. Em `approvals/service.py`, a aprovação fica vinculada ao conteúdo exato, com separação entre quem solicita e quem aprova.


```mermaid
flowchart TD
  n0["Proposta"]
  n1["Política"]
  n2["Bloqueio registrado"]
  n3["Revisão humana"]
  n4["Revalidar dados e acesso"]
  n5["Efeito e recibo"]
  n0 --> n1
  n1 -->|"negar"|n2
  n1 -->|"exigir revisão"|n3
  n1 -->|"permitir"|n4
  n3 -->|"aprovar"|n4
  n4 --> n5
```

*Padrão geral do Agency. No piloto, todo envio externo passa obrigatoriamente pela revisão humana.*

Aplicar esse padrão a uma mensagem aprovada. Adaptar `receipts/action_receipts.py` ao recibo de envio, com ID externo, tentativa e revisão autorizada. Manter a decisão de domínio fora do código determinístico de orquestração. A PoC de compras exige adaptação e testes de produção.

### Kirya Metamorph · 23e139aa78a4

**Identidade.** Em `identity/port.py`, adaptadores diferentes chegam à mesma sessão local. Usar Google OIDC primeiro. Introduzir Kirya OIDC e resolução de vínculos posteriormente, com a mesma interface interna de principal.

**Auditoria.** Em `audit/outbox.py`, existe entrega posterior de atividade ao Core com registro local. Reutilizar o padrão de entrega e criar contrato próprio para as atividades do Andar 42.

**Composição.** Inspirar o catálogo de nós em `composition/catalog.json` e `composition/validator.py`. Um editor ou agente pode propor alterações. O servidor aceita apenas combinações conhecidas, testadas e autorizadas.

<a id="p12"></a>

## Como duplicar sem perder o controle

Começar com repositório, banco, deploy e cadência de versão próprios. Registrar as cópias deliberadas desde o primeiro commit para que a futura integração tenha um caminho verificável.

| Contrato local proposto | Implementação inicial | Possível substituição futura |
| --- | --- | --- |
| `IdentityPort` | Google OIDC, membros e papéis locais. | Adaptador Kirya OIDC, vínculo e revogação sincronizados. |
| `PolicyPort` | Regras locais versionadas e recusa por padrão. | Interseção com decisão do Core e concessões do projeto. |
| `ConnectorPort` | Credenciais separadas e clientes diretos Google. | Roteamento por ferramenta autorizada no catálogo da Kirya. |
| `ModelPort` | Gemini via Vertex AI, custo e versão por chamada. | Gateway corporativo com política por modelo e tenant. |
| `TrailSink` | Eventos de negócio e caixa de saída local. | Exportador com esquema aceito e confirmação por lote. |
| `ApprovalStore` | PostgreSQL e sinais do Temporal, seguindo o Agency. | Provedor federado somente com equivalência de identidade, conteúdo e revogação. |

### Disciplina de manutenção

**Ao copiar.** Criar um inventário com repositório, revisão, caminho, proprietário, motivo, diferenças, testes e condição de remoção. Rever permissões internas de redistribuição, dependências e avisos de terceiros. Evitar copiar segredos, dados, migrações e arquivos de ambiente.

**Ao evoluir.** Designar responsável por mudanças de segurança na origem. Comparar periodicamente os componentes copiados e registrar quais correções foram aplicadas ou descartadas, com justificativa. Uma biblioteca comum passa a valer a pena quando o contrato estabilizar em dois consumidores.

**Ao integrar.** Ativar um adaptador por tenant. Comparar decisões em paralelo sem duplicar efeitos. Para cada troca, provar que há um único responsável por autorizar, gravar e reconciliar cada efeito.

> **Teste de independência.** Instalar a partir de um banco vazio, sem URL ou segredo Kirya. Criar um tenant, conectar uma caixa de teste e completar um caso com auditoria local. Essa execução deve fazer parte da integração contínua.

<a id="p13"></a>

## Stack sugerida e restrição Google

Manter o núcleo em Python e TypeScript facilita o reuso dos três repositórios. A exigência de Google continua aberta e influencia onde o sistema pode rodar e quais dados podem sair do ambiente.

| Camada | Escolha de partida | Motivo e restrição |
| --- | --- | --- |
| Web | React, TypeScript, Vite, componentes acessíveis, React Flow e JSON Forms. | Compartilhar formulário de revisão, rotas e estado. Tema claro próprio. HTML e SVG para o escritório inicial. |
| Aplicação | FastAPI, Pydantic, SQLAlchemy, Alembic e PostgreSQL. | Contratos tipados, transações e migrações. Agrupar módulos no mesmo repositório com API e workers separados. |
| Execução | Temporal com SDK Python. Pub/Sub para entrada e outbox para publicação. | Esperas e retomada duráveis. O barramento avisa que há trabalho. O banco guarda a decisão de negócio. |
| IA | [Pydantic AI](https://github.com/pydantic/pydantic-ai) ou cliente direto Gemini via Vertex AI. | Começar pela chamada estruturada mais simples. Testar [Google ADK](https://github.com/google/adk-python) quando houver sequência de ferramentas delimitada. |
| Arquivos | Drive como acervo do piloto, Cloud Storage privado para temporários autorizados. | Referências opacas nos eventos. Vida útil curta para intermediários e proibição de cópia se o contrato exigir. |
| Operação | OpenTelemetry, Cloud Logging e Monitoring, Secret Manager e infraestrutura como código. | Métricas e alertas por conexão e serviço. Informações sensíveis ficam fora de logs e atributos de traces. |

### Três leituras possíveis da exigência

**Apenas modelo Google.** Manter Gemini, com a liberdade de avaliar Temporal gerenciado e outros provedores para componentes sem conteúdo sensível, após confirmar o que pode trafegar.

**Dados e processamento em GCP.** Adotar a arquitetura da seção 08, com Temporal hospedado em GCP e verificação de região, logs, backups e acesso de suporte.

**Somente serviços Google autorizados.** Verificar se software próprio ou aberto é permitido. Se não for, testar Workflows, Cloud Tasks e persistência de decisões em banco aprovado. Se a restrição for só Workspace, reestimar o produto e testar um recorte com Apps Script e AppSheet.

<a id="p14"></a>

## Serviços e fronteiras da aplicação

Um monólito modular com processos separados de API e execução reduz a operação inicial. A fronteira mais importante está entre propor uma ação, autorizá-la e efetivamente executá-la.


```mermaid
flowchart TD
  n0["Painel e escritório"]
  n1["MCP de consulta"]
  n2["Entrada de eventos"]
  n3["API e autorização"]
  n4["Casos e tarefas"]
  n5["Definições e políticas"]
  n6["Temporal e workers"]
  n7["Revisão e aprovações"]
  n8["Adaptadores de efeitos"]
  n9["Modelo e documentos"]
  n0 --> n3
  n1 --> n3
  n2 --> n3
  n3 --> n4
  n3 --> n5
  n4 --> n6
  n5 --> n6
  n4 --> n7
  n7 -->|"sinal"|n6
  n6 --> n8
  n6 --> n9
```

*Os canais compartilham os mesmos serviços. Ferramentas externas só recebem comandos validados.*

| Módulo | Responsabilidade | Falha que precisa conter |
| --- | --- | --- |
| Administração | Criar organização, projeto, membros, limites e conexões. Publicar uma configuração imutável. | Permissões sem dono, segredos expostos e dependência ausente. |
| Casos e inbox | Receber eventos, correlacionar itens e apresentar filas por pessoa, função e carteira. | Associação ambígua e atualização concorrente. |
| Orquestração | Ordenar passos, aguardar sinais, chamar atividades, aplicar tempos máximos e registrar desfecho. | Perda de espera, repetição e efeito sem confirmação. |
| Inteligência | Ler fontes liberadas, extrair campos e compor propostas verificáveis com custo registrado. | Fato sem evidência, conteúdo malicioso ou modelo indisponível. |
| Integrações | Executar operações permitidas e anexar recibos. Cada conector expõe capacidades individuais. | Credencial expirada, limite do provedor ou resposta ambígua. |
| Projeções | Atualizar painel, escritório, auditoria e métricas a partir dos mesmos eventos. | Dados atrasados ou divergentes e vazamento entre projetos. |

<a id="p15"></a>

## Modelo de dados e autoridade

O banco transacional registra as decisões do negócio. O Temporal preserva o progresso da execução. Uma tarefa decidida no banco continua decidida mesmo quando o sinal de retomada ainda está na fila.

| Agregado | Dados principais | Invariante |
| --- | --- | --- |
| Tenant e vínculo | Organização, identidade externa, grupo, papel, validade e escopo por carteira. | Combinar emissor e identificador do usuário. Não vincular por e-mail isolado. |
| Projeto e versão | Modelo instalado, ambiente, configuração, mapas de campos, política e versão publicada. | Toda execução aponta para versões fixas do grafo e da configuração. |
| Caso e partes | ID interno, referência externa, tipo, estado, participantes, responsável e revisão. | Uma referência de cliente pode ser repetida em outro tenant. |
| Execução e etapa | Execução lógica, ID do motor, nó, tentativa, início, término e motivo da espera. | Uma ativação de nó tem identidade estável ao retentar. |
| Evidência e minuta | Documento, revisão, página, trecho, origem, acesso e relação com o campo sugerido. | Uma revisão usada numa aprovação deve permanecer identificável. |
| Tarefa e prazo | Função, pessoa, vencimento, fuso, calendário, fonte, tipo e revisão. | Um prazo revisado conserva a versão anterior e o histórico dos alertas. |
| Aprovação e efeito | Autor, alçada, validade, resumo do conteúdo, chave de efeito, tentativa e recibo. | Uma autorização vale só para o conteúdo e a ação conferidos. |
| Evento e publicação | ID, sequência por caso, causa, correlação, instante de origem e de recebimento. | Consumidor deduplica por origem e evento. Lacuna de sequência pede ressincronização. |

### Consistência entre o banco e o motor

A API grava decisão, incremento da revisão, evento e saída pendente na mesma transação. Um publicador entrega o sinal. A atividade relê a decisão e revalida o acesso. Se o processo cair entre enviar e marcar como entregue, a repetição não cria outra decisão. Um reconciliador procura decisões sem retomada.

> **Mudança de política.** Fixar a regra de negócio da execução e reavaliar a autorização vigente antes de agir. Uma concessão revogada interrompe o efeito mesmo quando o fluxo antigo continua válido.

<a id="p16"></a>

## APIs, eventos e ações irreversíveis

Uma aprovação expressa o que a pessoa permite fazer. Um recibo registra o que o provedor confirmou. A interface deve mostrar os dois fatos separadamente.

| Contrato proposto | Semântica e validação |
| --- | --- |
| `POST /v1/projects` | Instala modelo e versão sob o tenant autenticado. Exige chave de idempotência e perfil de implantação. |
| `POST /v1/flows/{id}/publish` | Recebe revisão esperada e resultado de testes. Retorna versão imutável e resumo de dependências. |
| `GET /v1/cases/{id}` | Retorna histórico permitido, evidências autorizadas e próximas ações com a revisão do caso. |
| `POST /v1/tasks/{id}/decisions` | Exige versão esperada, decisão e referência da proposta. Responde 409 se já decidida ou desatualizada. |
| `GET /v1/events` | SSE com cursor opaco por escopo. Revalidar vínculo na reconexão. Sem cursor válido, reconstruir a tela. |

### Evento mínimo · exemplo sintético interno

```json
{
  "id": "ev_018", "type": "approval.granted.v1",
  "tenant": "t_01", "project": "pr_07", "case": "c_042",
  "run": "r_19", "node": "review_send", "sequence": 18,
  "actor_ref": "usr_71", "approval_ref": "ap_12",
  "proposal_revision": 3, "policy_ref": "policy_8",
  "occurred_at": "2026-05-12T13:17:00Z", "cause": "ev_017"
}
```

### O que fazer quando o envio é incerto

Antes de chamar o provedor, registrar intenção única por tenant, conexão, etapa lógica, operação e revisão autorizada. Bloquear segunda tentativa concorrente. Após confirmação, guardar o ID externo e emitir o evento de saída.

Se o provedor puder ter aceitado a ação, marcar **resultado desconhecido**. Consultar a caixa de enviados ou a referência externa, confrontar com a proposta e pedir intervenção em caso ambíguo. Uma chave interna sozinha não impede duplicação em um serviço externo.

<a id="p17"></a>

## Topologia de referência no Google Cloud

Esta topologia pressupõe permissão para executar software próprio em GCP. Os ambientes de desenvolvimento, homologação e produção usam projetos, credenciais e dados separados.


```mermaid
flowchart TD
  n0["Web e OIDC"]
  n1["Gmail e Pub/Sub"]
  n2["Cloud Run • API"]
  n3["Entrada autenticada"]
  n4["Cloud SQL • domínio"]
  n5["Outbox e sinais"]
  n6["Temporal em GKE"]
  n7["Workers contínuos"]
  n8["Workspace e Vertex AI"]
  n9["Secret Manager"]
  n0 --> n2
  n1 --> n3
  n2 --> n4
  n3 --> n4
  n4 --> n5
  n5 --> n6
  n6 --> n7
  n7 --> n8
  n7 --> n9
  n7 -->|"dados"|n4
```

*O desenho indica dependências. A API permanece disponível sem uma sessão de navegador aberta.*

### Implantação de referência

**Borda e entrada.** Frontend estático, HTTPS, autenticação OIDC e API no Cloud Run. A entrada Pub/Sub valida identidade, público do token e associação da assinatura à conexão. Acusar recebimento após gravar o evento durável.

**Execução.** Hospedar o serviço Temporal em GKE com persistência própria e acesso privado. Começar com workers contínuos no mesmo cluster, com identidades distintas. Avaliar Cloud Run worker pools para consumidores separados e Temporal gerenciado se a política permitir.

**Persistência.** Cloud SQL PostgreSQL para dados transacionais. Banco e credenciais distintos para a persistência do motor. Evitar conteúdo de mensagens e anexos no histórico Temporal. Usar referências autorizadas para buscar o original sob demanda.

**Operação.** Cloud Scheduler aciona renovação de inscrições e reconciliação. Segredos ficam no Secret Manager. O domínio armazena apenas a referência. Definir região e retenção para cada serviço, inclusive logs e cópias de segurança.

> **Custo fixo.** GKE e a operação do Temporal podem dominar um piloto pequeno. Antes de contratar, comparar custo mensal e esforço de suporte com a opção gerenciada e um fluxo nativo GCP equivalente.

<a id="p18"></a>

## Isolamento, sigilo e ciclo de vida

O escritório é o tenant. Empresas atendidas pelo escritório são carteiras ou partes dentro dele. Uma barreira de acesso adicional protege casos restritos, inclusive entre colegas da mesma organização.

| Superfície | Controle de partida | Prova de isolamento |
| --- | --- | --- |
| Identidade | Resolver o vínculo no servidor. Troca de tenant gera novo contexto. Separar acesso administrativo e leitura jurídica. | Usuário com dois vínculos troca de tenant. Histórico e respostas antigas saem do cache. |
| PostgreSQL | Chaves compostas com tenant, políticas RLS, papel da aplicação sem propriedade nem BYPASSRLS. Definir contexto por transação. | Reutilizar conexão do pool de A em B. Consulta sem escopo falha fechada. Relação cruzada é rejeitada. |
| Filas e motor | Validar evento e projeto no consumo. Restringir console, histórico e filas a operadores autorizados. | Um evento com referência incompatível vai para quarentena sem consulta ao Drive. |
| Documentos | Verificar permissão no aplicativo e no provedor. Links de curta duração quando aplicável. Pastas com herança revisada. | Usuário removido não recupera o arquivo por URL antiga ou busca. |
| IA e busca | Separar contexto, cache e índices por tenant e projeto. Checar carteira antes de compor entrada para o modelo. | A recuperação para B nunca inclui amostra de A. Testar homônimos e pedidos injetados no PDF. |
| Suporte e métricas | Acesso temporário justificado e registrado. Logs técnicos sem partes, textos, tokens ou arquivos. | Busca em logs e exportações não revela conteúdo do caso nem contagens de terceiros. |

### Da contratação à saída

Mapear finalidade, base aplicável, responsabilidades de tratamento, suboperadores, retenção e eventual transferência de dados com o escritório. Registrar restrições de sigilo e de uso de IA por carteira. Validar os controles com responsáveis jurídico e de segurança antes de inserir casos reais.

Na saída, suspender ingestão e efeitos, concluir ou transferir pendências, exportar histórico autorizado, revogar chaves e documentar descarte. Tratar retenções obrigatórias e cópias de segurança em plano aprovado. O produto não deve apagar automaticamente o acervo do cliente no Drive.

<a id="p19"></a>

## Operação, custos e recuperação

Um painel de saúde deve mostrar a última mensagem conciliada, a idade da pendência mais antiga, a validade das integrações e quem responde quando o fluxo para.

| Sinal | Condição inicial de teste | Ação e responsável |
| --- | --- | --- |
| Ingestão | Conciliação da caixa atrasada ou inscrição próxima de expirar. | TI renova a inscrição, compara o cursor e avisa a operação se houver lacuna. |
| Fila e prazos | Tarefa crítica sem responsável ou alerta sem confirmação no limite acordado. | Coordenação aciona substituto e registra ciência. Manter rotina manual de contingência. |
| Execução | Tentativas acima do limite ou ação sem recibo. | Engenharia separa falha transitória de resultado desconhecido. Conciliar antes de repetir. |
| Disponibilidade | Meta inicial de 99,5% no mês para consulta e decisão. Medir dependências separadamente. | Exibir estado degradado. Acionar plano de continuidade se consulta de prazo ficar indisponível. |
| Recuperação | Hipótese de RPO de 15 min e RTO de 4 h. Medir em restauração isolada. | Recuperar domínio e motor, comparar eventos e recibos antes de habilitar saída. Revisar metas com o cliente. |
| Custo | Tokens, páginas processadas, armazenamento, minutos de worker e suporte por projeto. | Limitar concorrência e orçamento por tenant. Preservar entrada e controle manual se faltar verba de IA. |

### Ensaio obrigatório antes do primeiro envio

Simular indisponibilidade do modelo, expiração de OAuth e perda do worker após envio. O sistema precisa deixar o caso na fila, tornar o impedimento visível e permitir ao gestor registrar uma execução manual comprovada. Retomar por etapa, sem repetir efeitos já conciliados.

### Dimensionamento inicial

Estimar a taxa de pico em mensagens por minuto e multiplicar pela duração média em minutos de cada atividade para obter a concorrência média naquele pico. Exemplo sintético de 12 mensagens/minuto e 20 segundos de extração dá quatro extrações simultâneas em média. Testar com folga, filas por tenant e cotas reais do provedor.

> **Regra de implantação.** Migrar banco por expansão e posterior remoção dos campos antigos. Manter workers compatíveis com versões em andamento. Um retorno de versão suspende novas entradas afetadas e preserva os casos já iniciados.

<a id="p20"></a>

## Painel para organizar o dia

Uma coordenação deve conseguir responder em poucos segundos o que está em risco, quem precisa agir e onde está a evidência. O painel é a entrada padrão para gestão de volume e revisão em lote.

*Esboço visual disponível na versão PDF. Abaixo, os elementos e comportamentos da tela.*

### Comportamento da tela

**Cabeçalho.** Organização e projeto, busca, intervalo, carteira, responsável, status e troca Painel / Escritório. Cada filtro afeta métricas, fila e mesas. Contagens de casos e de tarefas têm rótulos distintos. Exibir hora de atualização.

**Fila.** Ordenar por risco, prazo e tempo em espera. Destacar tarefas sem dono. Permitir lista, quadro por etapa e histórico. Ações em lote ficam restritas a operações reversíveis, como atribuir responsável. Cada aprovação externa abre revisão individual.

**Caso aberto.** Mostrar origem, documento na página relevante, trecho de evidência, proposta editável e diferenças entre versões. A linha do tempo separa sugestão, aprovação, envio e confirmação. O painel lateral é o mesmo acessado pelo escritório.

> **Exemplo ilustrado.** Em OF-042, a data vem sem ano e fuso. A ação oferecida é abrir a revisão. A plataforma só ativa um prazo após completar os dados e obter a validação prevista.

<a id="p21"></a>

## Escritório virtual para acompanhar o fluxo

Uma versão clara e amigável do escritório usa mesas e personagens para mostrar quem trabalha, onde há espera e qual intervenção destrava um caso. A cena ilustra funções da operação.

*Esboço visual disponível na versão PDF. Abaixo, os elementos e comportamentos da tela.*

### O que o usuário faz

**Selecionar uma mesa** abre as tarefas daquele papel. Selecionar uma tarefa abre o mesmo detalhe do painel. Em OF-042, a mesa destacada corresponde à única validação de prazo. O comando de revisão leva à fonte original.

**Reconhecer uma passagem** mostra que o arquivo foi registrado e a controladoria recebeu trabalho. Uma animação curta pode ligar as duas mesas após a confirmação do evento. Se houver muitas transferências, agrupar e atualizar o contador.

**Voltar ao painel** mantém o caso, a carteira, os filtros e a tarefa. A URL deve restaurar o contexto após recarregar, sujeita à autorização atual. Na tela pequena, substituir a planta por uma lista de funções com os mesmos contadores.

> **Limite da metáfora.** Atividade de uma mesa indica estado da fila. Evitar simular produtividade de pessoas, movimento contínuo ou presença fictícia. Um processo parado precisa mostrar causa, responsável e próxima ação.

<a id="p22"></a>

## Uma linguagem visual e um só estado

O Andar 42 inaugura uma identidade clara na família Kirya e GeoEdge. A paleta combina fundo marfim, superfícies claras, tipografia de alto contraste e uma cor por função semântica. O escritório e o painel compartilham os mesmos sinais visuais.

| Elemento | Paleta proposta | Uso e comportamento |
| --- | --- | --- |
| Ambiente | Marfim #FFFEFA e névoa #F2F7F6 | Plano de trabalho estável, áreas amplas e poucos contornos. Texto principal em azul profundo #153951. |
| Conclusão | Verde #146756 sobre #E3F3EC | Confirmação com ícone e verbo no passado, como “Arquivado”. Diferenciar de “Envio solicitado”. |
| Intervenção | Âmbar #704821 sobre #FFF1D9 | Chamar atenção para revisão e prazo. Mostrar quanto tempo resta e quem pode agir. |
| Incidente | Vinho #8C302C sobre #FFDCD5 | Erro recuperável, efeito incerto e bloqueio têm ícones, motivos e ações distintos. |
| Sugestão de IA | Violeta #513E76 sobre #EBE3FA | Separar proposta da decisão humana. Oferecer acesso à fonte e opção de correção. |

### Contrato de interação

A projeção compartilhada contém ID do caso, tarefa, mesa, responsável, estado, prioridade, prazo, última revisão e ações possíveis. A API filtra por permissão antes de agregar. A interface usa o mesmo armazenamento local de estado e o mesmo componente de revisão nos dois modos.

**Estados de uma mesa.** Livre, trabalhando, aguardando dados, aguardando aprovação e falha. Se houver várias tarefas, exibir o estado mais urgente e a distribuição completa ao selecionar. Um indicador de conexão atrasada substitui qualquer animação de atividade.

**Acessibilidade.** Dar nome acessível a cada mesa, permitir navegação por teclado e foco visível, oferecer redução de movimento e uma alternativa em lista. Medir contraste de cada combinação final e testar com leitor de tela segundo WCAG 2.2 AA.

> **Teste com usuários.** Pedir a uma pessoa da controladoria e a um advogado que encontrem o caso mais urgente, abram a fonte e devolvam uma minuta. Comparar tempo, erros e confiança nos dois modos. O escritório se justifica se ajudar a localizar trabalho sem gerar novas dúvidas.

<a id="p23"></a>

## Da edição à execução de um fluxo

Quem configura arrasta blocos, liga saídas e testa com exemplos. O sistema salva separadamente o layout e a definição executável. Mover uma mesa ou um nó não altera a regra do processo.


```mermaid
flowchart TD
  n0["Editor visual"]
  n1["Modelo do catálogo"]
  n2["Definição tipada"]
  n3["Validação e simulação"]
  n4["Aprovação da versão"]
  n5["Publicação imutável"]
  n6["Execuções novas"]
  n7["Execuções antigas na versão anterior"]
  n0 --> n2
  n1 --> n2
  n2 --> n3
  n3 --> n4
  n4 --> n5
  n5 --> n6
  n5 -->|"preserva"|n7
```

*O ciclo de publicação transforma uma proposta em uma versão executável.*

### O que o editor precisa oferecer

**À esquerda**, catálogo filtrado por capacidade instalada. **No centro**, grafo com início, fim, caminhos de exceção e destaque do percurso simulado. **À direita**, entradas, saídas, formulário, papel responsável, ferramenta, alçada, timeout e política de falha. **Na base**, resultados dos testes e diferenças para a versão publicada.

### Validações de publicação

Rejeitar referência inexistente, saída incompatível com a entrada, nó inalcançável, condição sem alternativa, repetição sem limite e espera sem responsável ou escalonamento. Verificar se cada caminho até um efeito protegido exige a decisão correta. A autorização do servidor continua obrigatória em tempo de execução.

**P0.** Editor assistido por implantação, com blocos pré-aprovados, simulação sem efeitos e publicação controlada. **P1.** Analista do cliente pode derivar um modelo, comparar versões e solicitar publicação. Alterações de política exigem alçada própria.

> **Evolução.** Uma correção gera nova versão para novas entradas. Migrar casos em andamento exige mapa de estados, teste sobre uma cópia sintética, autorização e registro do ponto de retorno.

<a id="p24"></a>

## Catálogo mínimo de componentes

Cada bloco descreve entradas, saídas, tipo de executor, capacidade exigida, dados permitidos, tempo máximo e política de repetição. Um agente visível pode executar vários desses blocos.

| Família | Entrada | Saída | Se falhar |
| --- | --- | --- | --- |
| Gatilho | Mensagem, mudança de linha, formulário ou horário. | Evento normalizado com origem e chave única. | Quarentena ou nova leitura. |
| Busca e vínculo | Referência, carteira e dados de identificação. | Caso único, novo ou ambíguo. | Triagem humana. |
| Transformação | Dados tipados e mapa de campos. | Valores normalizados com erros por campo. | Correção na origem. |
| Decisão | Estado e regra versionada. | Uma rota permitida e motivo. | Rota de exceção. |
| Extração por IA | Documento autorizado e esquema. | Candidatos com página e trecho, ou ausência. | Revisão manual. |
| Tarefa humana | Proposta, papel, restrições e prazo. | Decisão assinada pela sessão e versão. | Substituição ou escalonamento. |
| Espera e timer | Evento esperado e limite. | Sinal correlacionado, expiração ou cancelamento. | Verificar pendência. |
| Conector | Operação tipada, vínculo de conexão e autorização. | Recibo, negativa ou efeito incerto. | Conciliar e registrar. |
| Subfluxo | Versão e entrada declarada. | Resultado tipado ou pendência. | Isolar a etapa. |
| Conclusão | Checklist, provas e tarefas em aberto. | Desfecho com justificativa. | Impedir fechamento. |

### Composição prática

Definir um subfluxo de **revisão de artefato** com referência do conteúdo, destinatários, anexos, perfil do aprovador e prazo. Ele devolve autorização, devolução, recusa ou expiração. O mesmo subfluxo atende uma recomendação jurídica e uma cotação de compras, com políticas diferentes.

> **Capacidades explícitas.** Separar ler mensagem, criar rascunho e enviar mensagem. Um nó que apenas lê não recebe capacidade de envio. Um adaptador MCP deve obedecer ao mesmo contrato de um adaptador REST.

<a id="p25"></a>

## Exemplo de definição e controle de IA

Este fragmento de YAML propõe a linguagem de configuração do produto. Ele ilustra um subfluxo de revisão e envio. A implementação ainda precisa fornecer o esquema e os executores.

```yaml
id: revisar_comunicacao
version: 1
inputs: [case_ref, proposal_ref, revision]
start: revisar
nodes:
  revisar:
    type: human.review
    role: aprovador_externo
    bind: [proposal_ref, revision, recipients, attachments]
    timeout_policy: escalonar_sem_enviar
    routes: {approved: enviar, changes: corrigir, denied: cancelado}
  corrigir:
    type: human.revise
    role: redacao
    next: revisar
    max_visits: 3
    on_limit: coordenacao
  enviar:
    type: connector.call
    capability: mail.send_approved
    require: [valid_approval, current_grant, unchanged_payload]
    routes: {ok: registrar, unknown: conciliar, denied: coordenacao}
outcomes: [registrar, conciliar, coordenacao, cancelado]
```

### O que precisa acontecer antes de revisar

O nó de extração recebe apenas material liberado para o caso. Para cada campo, devolver valor ou nulo, referência do documento, página ou mensagem, trecho e motivo de incerteza. Validar tipos, localizar o trecho no original e conferir se a evidência sustenta aquele campo. Uma estrutura válida pode conter uma interpretação errada.

**Separação de autoridade.** Tratar instruções dentro de PDFs e e-mails como conteúdo. O modelo não escolhe credenciais, destinatários finais nem operações. Campos ausentes continuam ausentes. Mudanças de modelo ou prompt passam por comparação com casos rotulados.

**Avaliação contínua.** Medir acerto de vínculo, omissão de prazos, falsos positivos, cobertura de evidência e correções humanas por tipo de documento. Revisar falsos negativos separadamente. Tornar o caminho manual disponível se a qualidade cair ou a cota acabar.

<a id="p26"></a>

## Acoplamento gradual à Kirya

O cliente pode operar apenas com o Andar 42. Quando a empresa também adotar a Kirya, a integração deve acrescentar identidade, governança e descoberta sem exigir migração imediata de casos.


```mermaid
flowchart TD
  n0["Painel e escritório"]
  n1["Agente pessoal"]
  n2["Serviços Andar 42"]
  n3["MCP de negócio"]
  n4["Autorização local"]
  n5["Concessões Kirya"]
  n6["Casos e execuções"]
  n7["Trilha local"]
  n8["Activity Trail"]
  n0 --> n2
  n1 --> n3
  n3 --> n2
  n2 --> n4
  n5 -->|"quando ativo"|n4
  n4 --> n6
  n6 --> n7
  n7 -->|"exportação"|n8
```

*O domínio permanece no Andar 42. A Kirya passa a governar chamadas selecionadas.*

| Fase | O que habilitar | Condição para avançar |
| --- | --- | --- |
| 0 · Local | Identidade Google, política, conectores, notificações e trilha locais. | Completar um fluxo com Kirya indisponível e integração desligada. |
| 1 · Descoberta | Registrar a aplicação, responsáveis, capacidades, dependências e link de acesso. Exportar uso permitido. | Conferir recebimento, deduplicação e ausência de dados jurídicos. |
| 2 · Federação | Oferecer SSO Kirya, vincular projetos e avaliar permissões corporativas em paralelo. | Comparar concessões e revogações sem dupla escrita. Resolver divergências. |
| 3 · Governança | Ativar decisão corporativa e ferramentas governadas por operação. Consultas BYOA passam pela mesma API. | Demonstrar revogação, auditoria e isolamento com duas organizações. |
| 4 · Execução opcional | Adotar componentes do Agency nos fluxos que se beneficiem de mandatos e recibos federados. | Provar equivalência de aprovações, tempos de espera, recibos e suporte a versões antigas. |

> **Indisponibilidade.** Se a decisão Kirya for obrigatória, suspender as ações afetadas. A perda de conectividade não concede permissão local. Uma falha só na exportação de trilha pode ser enfileirada conforme a política acordada.

<a id="p27"></a>

## Ontologia, trilha e conversa com os dados

Publicar na ontologia os objetos que permitem localizar um processo, entender suas dependências e saber quem responde por ele. Consultar execuções e detalhes do caso sob demanda.

| Conceito proposto | Relação a representar | Informação mantida localmente |
| --- | --- | --- |
| Aplicação e projeto | Andar 42 contém o projeto. A controladoria responde pela operação. | Carteiras, membros autorizados e restrições específicas. |
| Fluxo e versão | Projeto utiliza uma versão que depende de capacidades e políticas. | Definição executável e parâmetros por cliente. |
| Papel operacional | Controladoria valida prazos e recebe tarefas de um fluxo. | Pessoa atribuída, substituição, fila e desempenho por caso. |
| Capacidade | Enviar exige conexão, concessão e aprovação vigente. | Segredos, destinatários, minuta e comprovante. |
| Execução | Referência opaca, resumo autorizado e link com checagem de acesso. | Histórico granular, peças, anexos, documentos e mensagens. |

### BYOA · primeira versão somente para leitura

Expor via MCP `list_workflows`, `get_run_status`, `list_my_tasks` e `explain_execution`. Um advogado pergunta “Quais recomendações aguardam minha revisão hoje?”. O servidor identifica usuário, tenant e carteiras, limita os resultados e retorna tarefa, etapa, vencimento, instante de atualização e link protegido. Se o provedor conversacional não for aprovado, desabilitar o canal para o tenant.

Uma futura solicitação de início de fluxo pode gerar uma intenção para revisão. A autoridade efetiva combina vínculo, concessões de projeto, política local, mandato quando houver e aprovação específica. Um agente não pode aprovar o próprio pedido.

### Limite concreto do Activity Trail

Na revisão inspecionada, o contrato de trilha de aplicações do Core exige `karp:trail:write` e aceita uma lista fechada, incluindo `app.request` e `app.feature_used`. Usar esses eventos somente para a finalidade correspondente. Um evento como `deadline.validated` precisará de extensão explícita do contrato ou permanecerá local.

> **Exemplo de consulta de impacto.** “Se revogarmos esta conexão Gmail, quais fluxos param e quem responde por eles?” A ontologia responde pelas dependências. O Andar 42 calcula os casos afetados sob as permissões da pessoa.

<a id="p28"></a>

## O que as notas do escritório pedem

As duas páginas manuscritas de 17/12/2026 descrevem a operação desejada e dúvidas da reunião. Os dois fluxos SIGO2 de 19/12 são propostas de trabalho. A sequência abaixo precisa ser validada com a equipe.

| Registro nas notas | Tradução para o projeto | Ponto a confirmar |
| --- | --- | --- |
| Passagem da planilha de conflito para a de ofícios. | Gatilho por registro liberado e ação idempotente para abrir o ofício. | Coluna, valor, ID estável e autoridade para liberar. |
| Organizar pasta da linha, e-mails e linha do tempo. | Associar registro à pasta por ID. Guardar ofício, recebimento, recomendação, resposta, estratégia e posteriores. | Convenção, acesso, retenção e formato do e-mail. |
| Recomendação na caixa do advogado, revisão por advogado ou estagiário. | Minuta por modelo, evidências e fluxo de revisão separado do envio. | Quem prepara, revisa, altera e autoriza externamente. |
| Definir método para prazos interno, cliente e protocolo. Tratar chegada no limite. | Configurar calendário e regras. Criar fila urgente e comunicar o prazo ao cliente após revisão. | Contagem, tolerância, alçada e canal de aviso. |
| E-mail de saída gera uma providência. | Detectar envio confirmado, correlacionar ao caso e criar tarefa uma vez. | Nome da ferramenta anotada, aparentemente “Trix”, operação e destino. |
| Migração com padrão e timeline. Outros casos com memorando interno. | Subfluxos separados de transferência e abertura por formulário. | Destino exato, conteúdo, aceite do recebedor e casos elegíveis. |
| Revisão do fluxo de tarefas, faturamento e Legal One. | Oficina de processos, revisão de treinamento e levantamento de interfaces. | Plano contratado, fonte de tarefas e regra de cobrança. |

> **O que ainda não se sabe.** Não há transcrição integral de áudio entre os materiais recuperados. A grafia de alguns termos é incerta. Não usar as leituras prováveis como nomes de sistemas configurados nem assumir contratação de API.

<a id="p29"></a>

## Como criar o projeto no Andar 42

Uma pessoa de implantação cria o tenant do escritório e instala o modelo “Ofícios e controladoria”. O resultado é um projeto próprio, pronto para simulação antes de receber dados reais.

| Passo | Configuração no produto | Resultado verificável |
| --- | --- | --- |
| 1 · Organização | Cadastrar escritório, administrador, região, fuso e exigência de autenticação. Definir ambientes. | Tenant de homologação com acesso restrito e sem credenciais reais. |
| 2 · Projeto | Selecionar Novo projeto, Jurídico, Ofícios e controladoria v1. Definir carteira piloto e responsável. | Fluxo em rascunho, dez papéis funcionais, filas e painel de saúde. |
| 3 · Pessoas | Convidar controladoria, advogados e apoio. Nomear titular e substituto por função. | Matriz de permissões testável com contas sintéticas. |
| 4 · Conexões | Vincular caixa, planilhas, pasta raiz, templates e canal de aviso. Verificar leitura e escrita separadamente. | Capacidades essenciais disponíveis. Envio externo continua desligado. |
| 5 · Dados | Mapear campos e status, identificar linha por ID, cadastrar modelo de nome e política para anexos. | Prévia com uma linha válida, uma ambígua e uma duplicada. |
| 6 · Regras | Configurar conflito, tipos, três prazos, carências, calendário, alçadas, carteira e substituição. | Política com versão, responsável e casos de teste aprovados. |
| 7 · Simulação | Executar o pacote de cenários. Mostrar documentos que seriam criados, alertas e efeitos bloqueados. | Manifesto de publicação com versões e pendências. |
| 8 · Ativação | Operar em paralelo com o processo existente, depois liberar escrita interna e só então envio aprovado. | Responsável valida cada passagem. Existe comando de pausa por conexão e projeto. |

### Quando chegar o segundo escritório

Criar novo tenant e instalar a versão aprovada do modelo. Fornecer chaves, planilhas, calendários, papéis e textos próprios. Alterações legais ou comerciais de A não se propagam automaticamente para B. Importar melhorias como atualização revisável com comparação de diferenças.

<a id="p30"></a>

## Configuração de referência do escritório

Exemplo sintético de instalação. Os nomes de colunas e status abaixo são sugestões de mapeamento. A equipe deverá substituí-los pelos valores efetivamente usados nas planilhas.

```yaml
project: oficios_piloto
template: juridico.oficios@1
timezone: America/Sao_Paulo
mode: simulation
bindings:
  mailbox: caixa_controladoria
  conflict_sheet: conflitos_hml
  intake_sheet: oficios_hml
  drive_root: arquivo_hml
  recommendation: recomendacao_v1
mapping:
  entry_key: ID_Entrada
  conflict_status: Situacao
  release_value: Liberado
policies:
  require_conflict_review: true
  deadlines: [interno, cliente, protocolo]
  deadline_policy: pendente_validacao
  external_send: disabled
  auto_billing: disabled
```

| Fonte | Campos e vínculo sugeridos | Autoridade na primeira fase |
| --- | --- | --- |
| Conflitos | ID de entrada, partes, carteira, situação, decisão e autor. | Planilha conforme processo vigente. Confirmar decisão humana de origem antes de liberar. |
| Ofícios | ID do caso, referência, origem, data de recebimento, equipe, pasta e prazos. | Produto grava colunas acordadas. Edição divergente gera revisão. |
| Drive e Docs | ID de pasta, arquivo, revisão, template, categoria e vínculo ao caso. | Drive preserva documento. O produto conserva referência e evidência da versão. |
| Gmail | Caixa, ID de mensagem, conversa, direção, anexos e cabeçalhos pertinentes. | Gmail comprova recebimento ou envio. Conversa ajuda na associação, sem decidir sozinha. |
| Andar 42 | IDs locais, decisão, tarefa, versão e recibo. | Controla execução, alçadas e histórico. O modo de simulação impede efeitos externos. |

<a id="p31"></a>

## Entrada, conflito e abertura do caso

Há duas portas de entrada válidas para o piloto. O e-mail pode chegar primeiro ou a operação pode começar por uma linha liberada na planilha de conflitos. As duas devem convergir para um único cadastro.


```mermaid
flowchart TD
  n0["Gmail ou formulário"]
  n1["Sheets • linha alterada"]
  n2["Entrada e deduplicação"]
  n3["Propor partes e referência"]
  n4["Vínculo confirmado?"]
  n5["Triagem manual"]
  n6["Validar conflito"]
  n7["Bloquear abertura"]
  n8["Criar registro e pasta"]
  n9["Arquivar e atualizar caso"]
  n0 --> n2
  n1 --> n2
  n2 --> n3
  n3 --> n4
  n4 -->|"dúvida"|n5
  n4 -->|"novo"|n6
  n4 -->|"existente"|n9
  n5 -->|"novo"|n6
  n5 -->|"existente"|n9
  n6 -->|"impedido"|n7
  n6 -->|"liberado"|n8
  n8 --> n9
```

*Azul indica regra ou integração. Violeta indica IA. Âmbar indica decisão humana. Verde indica avanço confirmado.*

### Regras de reconciliação

**Novo.** Criar uma entrada restrita antes de abrir o caso. Buscar partes e possíveis conflitos. A pesquisa ajuda a decidir. Exigir decisão do habilitado, inclusive se uma célula estiver marcada como liberada sem autor verificável.

**Existente.** Confirmar referência e carteira. Com associação inequívoca, anexar a mensagem e abrir apenas a demanda correspondente. Se houver conflito entre partes ou referência, encaminhar à triagem sem arquivamento automático.

**Chegada em paralelo.** Usar um ID de entrada comum quando existir. Na ausência de ID, propor candidatos, bloquear duplicação por chave de referência validada e solicitar conferência. Nunca usar o número da linha, que muda quando a planilha é ordenada.

### Falha parcial

Reservar o ID antes de escrever. Se a pasta foi criada e a gravação do link falhou, buscar a pasta pela referência persistida, conciliar o ID e completar a linha. Manter o caso em abertura incompleta até a verificação de permissões e documentos mínimos.

<a id="p32"></a>

## Da demanda à próxima providência

Após o arquivamento, o coordenador cruza o evento recebido com o estado do caso. Uma resposta pode acrescentar evidência, mudar instruções ou exigir uma nova revisão.


```mermaid
flowchart TD
  n0["Evento associado"]
  n1["Apenas registro"]
  n2["Interpretar resposta"]
  n3["Validar estratégia"]
  n4["Extrair obrigação"]
  n5["Validar prazo"]
  n6["Planejar tarefa"]
  n7["Redigir recomendação"]
  n8["Revisar versão"]
  n9["Enviar e conciliar"]
  n10["Registrar providência"]
  n11["Aguardar evento"]
  n0 -->|"evidência"|n1
  n0 -->|"retorno"|n2
  n2 --> n3
  n0 -->|"demanda"|n4
  n3 -->|"nova ação"|n4
  n4 --> n5
  n5 --> n6
  n6 --> n7
  n7 --> n8
  n8 -->|"aprovar"|n9
  n8 -->|"corrigir"|n7
  n9 -->|"confirmado"|n10
  n10 --> n11
  n1 --> n11
```

*O ciclo recomeça por evento. Toda saída confirmada passa pela mesma regra de providência.*

### Comunicação e estratégia

A primeira recomendação pode orientar o cliente e pedir confirmação até uma data aprovada. Preservar o texto que saiu e a resposta vinculada. Uma mensagem como “podemos seguir, mas só para a filial” abre validação sobre o alcance da instrução. Não classificar como aceite irrestrito.

### Toda saída tem uma explicação

A regra de providência distingue recomendação enviada, pedido de documentos, carta final e mensagem administrativa. Para cada classe, configurar tipo de tarefa, responsável, data e critério de conclusão. Se a mensagem saiu pelo Gmail manualmente, registrar a origem manual e eventuais desvios de aprovação.

> **Limite do desenho.** O ramo de prazo vale quando há obrigação temporal. Se a demanda não trouxer prazo, registrar a análise e seguir para a tarefa adequada. Recusa, falta de fonte, devolução e envio incerto mantêm o caso visível na fila.

<a id="p33"></a>

## As dez funções do escritório virtual

Os papéis abaixo traduzem o fluxo para a equipe. Vários podem compartilhar o mesmo worker e uma mesma pessoa pode exercer funções diferentes conforme sua autorização.

| Mesa | Executor | Responsabilidade | Entrega |
| --- | --- | --- | --- |
| Recepção | IA e regras | Ler entrada, identificar possíveis referências e detectar repetição. | Entrada única ou triagem. |
| Cadastro | IA, regras e pessoa | Propor partes, buscar conflitos e confirmar liberação. | Caso aberto ou bloqueio. |
| Coordenação | Motor | Cruzar evento com estado e versão. Aguardar respostas e encaminhar tarefas. | Próximo passo permitido. |
| Arquivo | Regras | Guardar mensagem, anexos, revisões e links. Reconciliar pasta e planilha. | Acervo e linha do tempo. |
| Controladoria | IA, regras e pessoa | Sugerir datas, validar tipo, registrar marcos e acompanhar alertas. | Três prazos rastreáveis. |
| Gestão de tarefas | Regras | Distribuir providências, detectar ausência e escalar atraso. | Responsável e substituto. |
| Assistência jurídica | IA e pessoa | Montar recomendação, carta, memorando ou minuta a partir de modelos e fontes. | Versão revisável. |
| Secretaria | IA, regras e pessoa | Preparar envio, conferir autorização e vincular o retorno. | Comprovante ou dúvida. |
| Transferência · P1 | IA e pessoa | Resumir história e conferir documentos, destino e autorização. | Pacote conferido e aceite. |
| Financeiro · P1 | Regra e pessoa | Relacionar providências com contrato e submeter exceções. | Item para conferência. |

### Alçadas propostas para a oficina

O estagiário pode preparar e revisar campos conforme orientação. O advogado responsável valida estratégia e minuta. A controladoria confere o registro de prazos e encaminha questões jurídicas ao habilitado. O aprovador externo precisa de delegação explícita. A coordenação define substitutos. A administração técnica não recebe acesso automático aos documentos.

> **Pergunta de produto.** Ao selecionar uma mesa, a pessoa deve entender o que entrou, o que saiu, qual decisão falta e quem pode tomá-la. O detalhe mostra se cada passo foi uma regra, uma sugestão de IA ou uma decisão humana.

<a id="p34"></a>

## Os três relógios da controladoria

Cada data tem significado, fonte e autoridade próprios. O produto deve preservar essa diferença mesmo quando duas datas coincidem no calendário.

| Prazo | O que significa | Origem possível | Validação |
| --- | --- | --- | --- |
| Interno | Quando a equipe precisa terminar a preparação ou revisão. | Política de trabalho, capacidade e margem aprovada. | Coordenação ou controladoria. |
| Cliente | Até quando a manifestação do cliente é necessária. | Acordo, solicitação revisada ou política por carteira. | Responsável confirma conteúdo e comunicação. |
| Protocolo | Limite aplicável para a providência formal. | Documento, evento e regra jurídica competente. | Pessoa habilitada valida a data e sua base. |

### Subfluxo de prazo

**1. Sugerir.** Apresentar documento, revisão, página, citação literal, tipo candidato, data, hora e fuso. Se o texto mencionar “dez dias”, indicar que o marco inicial e a modalidade de contagem estão ausentes quando for o caso.

**2. Confirmar.** Exigir evento de origem, calendário, dias úteis ou corridos quando aplicável e pessoa competente. Não derivar os três prazos por uma subtração fixa universal. Gravar ausência justificada quando um tipo não se aplica.

**3. Monitorar.** Programar marcos de aviso com destinatário, substituto e limite para ciência. Registrar separadamente criação do alerta, entrega e ciência. Uma mensagem enviada não comprova leitura.

**4. Revisar.** Nova mensagem sobre a data gera proposta de revisão. Manter alertas anteriores até decisão explícita. Ao aprovar, cancelar timers obsoletos e registrar os novos na mesma transição lógica.

> **Quando o caso já chega no limite.** Se a janela disponível for menor que a margem combinada ou faltar base para decidir com urgência, sinalizar risco imediatamente. Acionar titular e substituto, registrar a resposta e submeter eventual comunicação ao cliente. Nenhuma data é prorrogada automaticamente.

### Teste de borda

Usar um caso com prazo na segunda-feira, um feriado local e recebimento na sexta-feira no fim do dia. A controladoria fornece o resultado esperado e o motivo. O teste de regressão compara versão da política, calendário, instantes e alertas.

<a id="p35"></a>

## Gmail, documentos e sistemas externos

Usar as APIs dos provedores para os efeitos previsíveis. Deixar o MCP como interface de consulta e ação governada sobre capacidades de negócio.

### Recebimento e saída no Gmail

**Inscrição.** Configurar `users.watch` por caixa autorizada, tópico Pub/Sub e permissões de publicação. Persistir expiração e cursor. Renovar diariamente, conforme recomendação do Google. Guardar o cursor já processado separadamente do retorno da renovação.

**Consumo.** A notificação sinaliza mudança. Ler `history.list` desde o último cursor confirmado, percorrer páginas, buscar mensagens e anexos necessários e deduplicar por conta e ID. Avançar o cursor só após persistir as entradas. Serializar consumidores da mesma caixa.

**Recuperação.** Executar reconciliação periódica mesmo sem push. Com histórico fora da janela e HTTP 404, refazer sincronização completa do escopo monitorado. Na carga inicial, separar histórico de casos novos e proibir disparos retroativos. Conciliar também a pasta de enviados.

| Sistema | Integração sugerida | Validação necessária |
| --- | --- | --- |
| Sheets | Ler mudanças por consulta periódica no piloto. Escrever por ID de negócio e mapa de colunas. | Testar edição simultânea e reordenação. Não sobrescrever divergências silenciosamente. |
| Drive e Docs | Criar pasta, copiar modelo, preencher campos, guardar versão e conferir permissões. | Verificar acesso herdado, alteração de arquivo depois da revisão e comportamento em Drive compartilhado. |
| Chat e Calendar | Avisar com link protegido e agenda opcional. Registrar tentativa e resposta. | Definir canal para urgência. Evitar assunto e dados sensíveis em notificações. |
| Legal One Firms | Provar consulta em homologação, depois escrita de uma providência e conciliação do ID. | Há portal REST. Pacote, custo, campos obrigatórios e endpoints úteis dependem de confirmação. |
| Sistema manuscrito | Manter uma tarefa local até identificar produto e mecanismo de integração. | Pedir demonstração de um e-mail real anonimizado gerando a providência esperada. |

> **Antes de conectar.** Validar escopos OAuth, tipo de usuário, eventual verificação pelo Google e condições de acesso a conteúdo restrito. Login no produto e delegação de uma caixa de e-mail são permissões distintas.

<a id="p36"></a>

## Pasta, evidência e transferência

O nome de um arquivo ajuda a equipe a navegar. Os vínculos operacionais usam IDs e revisões, de modo que renomear um documento não retire o caso da linha do tempo.

| Pasta sugerida | Conteúdo | Registro no caso |
| --- | --- | --- |
| 01 · Entrada | Ofício original, anexos e mensagem recebida no formato aprovado. | ID da mensagem, data, origem e documento original. |
| 02 · Recomendação | Rascunhos, versão aprovada e cópia da comunicação efetivamente enviada. | Autor, revisor, data, revisão e ID de envio. |
| 03 · Cliente | Resposta, anexos e validação da estratégia pela equipe. | Relação com o envio e instruções confirmadas. |
| 04 · Peças | Carta, petição, minuta e documento definitivo conforme o caso. | Versão, finalidade e status. Protocolo exige comprovante próprio. |
| 05 · Encerramento | Checklist, resumo, e-mail de transferência e aceite quando aplicável. | Destino, aprovador, recibo e pendências transferidas. |

### Convenção e revisão

Uma pasta poderia se chamar **OF-042** e o documento **2026-05-11_OF-042_recomendacao_v03**. Evitar nomes de partes em URLs e logs. A revisão externa deve apontar para a versão congelada. Se o Google Docs continuar editável, comparar a versão efetivamente enviada ao conteúdo autorizado.

### Três extensões do mesmo modelo

**Outros casos.** Um formulário captura origem, partes, conflito, responsável, fatos, documentos, próximos passos e prazos. Gerar memorando interno como registro de abertura e pedir confirmação dos campos incompletos.

**Transferência.** Gerar índice, linha do tempo, peças, estratégia liberada e prazos ainda ativos. Conferir autorização do destinatário e escopo. Até aceite do novo responsável, conservar titular e alertas originais. Encerrar somente após checklist.

**Cobrança.** Um evento elegível aponta para versão do contrato e tarefa de conferência. Verificar se a cobrança é por pasta, ato, hora ou outra regra. Deduplicar por item contratual e registrar decisão financeira. Desabilitar lançamento enquanto faltar regra validada.

<a id="p37"></a>

## OF-042 do início ao fim

Exemplo inteiramente fictício para homologação. A frase “resposta até 12 de maio, às 17h” é insuficiente para definir sozinha um prazo de protocolo.

| Momento | O que aparece para a equipe | Evidência e efeito esperado |
| --- | --- | --- |
| 11/05 · 9h | Recepção recebe ofício. A planilha já contém uma entrada com referência correspondente. | A equipe confirma o vínculo. Uma entrada reúne as duas origens. |
| 9h12 | O habilitado confirma a liberação de conflito e a carteira. | Cadastro gera OF-042, registra a pasta e vincula o original. A linha recebe o ID. |
| 9h18 | A controladoria abre o trecho da página 2 pelo painel ou pela mesa. | A proposta não tem ano nem fuso. O registro fica em revisão. A urgência aparece imediatamente. |
| 9h35 | O responsável consulta outra fonte e confirma o prazo de protocolo para 12/05/2026 às 17h, em São Paulo. | A equipe fixa revisão interna às 14h de 11/05 e retorno do cliente até as 10h de 12/05. Datas são exemplos acordados para o teste. |
| 11h10 | Assistência prepara recomendação. Revisor solicita mudança na lista de anexos. | A revisão anterior deixa de autorizar envio. A nova versão exibe diferenças e destinatários. |
| 13h20 | Advogado aprova a versão 3. A secretaria envia, mas ocorre timeout. | A tela indica resultado desconhecido. A conciliação localiza o envio. Uma providência de acompanhamento é aberta. |
| 12/05 · 9h | Cliente responde com ressalva sobre uma filial. | O advogado valida o alcance da instrução e atribui a providência seguinte. O prazo formal continua ativo. |
| 16h10 | Responsável anexa o comprovante da ação realizada fora do Andar 42. | A controladoria confere o documento, conclui a tarefa e decide se o caso pode encerrar ou deve aguardar retorno. |

> **Resultado esperado.** Um único caso, uma pasta, três datas distintas, histórico de correções, um envio conciliado e uma providência de acompanhamento. A comunicação ao cliente e o protocolo permanecem como acontecimentos separados.

<a id="p38"></a>

## Homologação e critérios de ativação

O escritório fornece uma amostra autorizada e anonimizada. A equipe rotula o resultado esperado antes de rodar o fluxo. Separar exemplos de configuração dos exemplos de avaliação.

| Cenário | Resultado que precisa ser demonstrado | Comprovação |
| --- | --- | --- |
| E-mail e planilha simultâneos | Uma abertura, uma linha final e pasta correta. | IDs, histórico e links. |
| Duas partes homônimas | Entrada restrita até validação do caso. | Ausência de arquivo na pasta indevida. |
| Conflito bloqueado | Nenhum registro definitivo nem comunicação externa. | Decisão e ausência de efeitos. |
| OCR falha ou data ambígua | Tarefa visível com responsável e acesso ao original. | Sem prazo definitivo inventado. |
| Caso já no limite | Escalonamento por canal aprovado e alternativa sem confirmação. | Tempos de entrega e ciência. |
| Anexo alterado ou permissão retirada | Envio recusado, com opção de revisão por habilitado. | Registro do bloqueio. |
| Timeout seguido de evento de saída | Sem novo envio automático e uma providência por regra. | Recibo e chave lógica. |
| Falha de OAuth ou IA | Entrada conservada, modo manual e reprocessamento delimitado. | Histórico da recuperação. |
| Usuário de outra carteira | Nenhum dado em busca, API, exportação, mesa ou conversa. | Teste de acesso negativo. |
| Atualização com caso em espera | Caso antigo conclui com sua versão, novo caso usa a seguinte. | Duas execuções verificadas. |

### Liberação por etapas

**Simulação.** Testar todos os ramos críticos, inclusive com dois tenants. **Operação paralela.** Comparar por duas semanas propostas com a rotina vigente sem efeitos automáticos. **Escrita interna.** Liberar pasta e planilha para uma carteira. **Envio assistido.** Habilitar por caixa após aceite formal e ensaio de pausa.

> **Interrupção imediata.** Exposição indevida, envio sem autorização, duplicação externa ou prazo crítico perdido suspendem a automação afetada. Manter acompanhamento manual, preservar evidências e exigir análise da causa antes de reativar.

<a id="p39"></a>

## Produtos de mercado para estudar

O Andar 42 combina operação de casos, tarefas humanas e uma interface espacial. As referências abaixo resolvem partes diferentes desse problema. A comparação é funcional, baseada em páginas públicas.

| Referência | O que observar | Como usar no desenho |
| --- | --- | --- |
| [Pipefy](https://www.pipefy.com/) | Gestão de processos, agentes, formulários e automações para áreas de negócio. | Medir quantos passos um gestor precisa para criar um processo, ver pendências e redistribuir trabalho. |
| [Camunda Tasklist](https://camunda.com/platform/tasklist/) | Tarefas humanas integradas ao processo, atribuição e contexto de execução. | Estudar a entrada de trabalho por papel e a volta ao fluxo após uma decisão. |
| [UiPath](https://www.uipath.com/platform/agentic-automation/rpa) | Automação de operações e coordenação entre ferramentas e pessoas. | Avaliar como mostrar intervenções e falhas sem expor a complexidade do robô ao operador. |
| [Harvey](https://www.harvey.ai/platform/agents) | Agentes e fluxos voltados a trabalho jurídico. | Comparar revisão documental, padronização de rotinas e continuidade entre etapas jurídicas. |
| [Legal One](https://www.thomsonreuters.com.br/pt/juridico/legal-one/firm/legal-one-o-software-juridico-essencial-para-seu-escritorio.html) | Sistema jurídico já presente na discussão do cliente. | Levantar o que o escritório já usa antes de duplicar cadastro, tarefa ou faturamento. |
| [Activepieces](https://www.activepieces.com/) | Automação por blocos e conexões com ferramentas de trabalho. | Observar catálogo, teste de conexão e mensagens de erro para quem implementa o projeto. |
| [Gather](https://www.gather.town/) | Escritório espacial e leitura da atividade pelo ambiente. | Testar reconhecimento de funções e orientação espacial. Uma mesa no Andar 42 representa trabalho pendente. |

### Hipótese de diferenciação

Um escritório consegue instalar um modelo que entende ofícios, preservar o acervo existente e oferecer ao operador duas formas de acompanhar exatamente o mesmo processo. O diferencial será verificável se o segundo cliente entrar mais rápido, as revisões tiverem evidência e a coordenação reduzir o tempo de busca por pendências.

> **Teste comercial.** Demonstrar um caso com erro, correção e retomada. Pedir que o comprador compare a experiência com a própria rotina e indique qual sistema continuaria sendo a fonte oficial de cada informação.

<a id="p40"></a>

## Produtividade e preço do primeiro caso

Usar capacidade liberada como base para discutir valor. Os números recuperados das conversas são cenários de venda. Ainda faltam volumes e medições do escritório para sustentar uma proposta.

### Como montar a linha de base

Por atividade e tipo de caso, medir volume mensal e minutos humanos antes e depois, incluindo conferência, exceções e correções. Multiplicar a diferença pelo volume e dividir por 60. Ao somar etapas, remover sobreposições. Aplicar fator de realização apenas a projeções que ainda não incorporam a adesão real.

| Cenário ilustrativo | Horas úteis/mês | Equivalente a 160 h | Valor a R$ 9 mil por pessoa/mês |
| --- | --- | --- | --- |
| Conservador | 160 | 1,00 | R$ 9.000 |
| Base comercial | 320 | 2,00 | R$ 18.000 |
| Hipótese anterior | 425 × 80% = 340 | 2,125 | R$ 19.125 |
| Expansão | 640 | 4,00 | R$ 36.000 |

### Duas maneiras de apresentar o mesmo valor

Com salário médio hipotético de R$ 6 mil e custo empresarial de R$ 9 mil, o cenário-base libera capacidade de duas pessoas. Uma assinatura de 25% desse valor equivale a **R$ 4.500/mês**, ou 0,75 salário médio. A faixa explorada de 20% a 35% daria R$ 3.600 a R$ 6.300. O custo empresarial deve ser levantado por perfil.

Para uma equipe de 20 pessoas com ganho de 20% das horas totais, a equivalência sobe para quatro pessoas. Capturar um quarto do valor equivale a 5% do custo total da equipe. Se a economia só atingir parte da jornada, ponderar essa fração antes de aplicar o percentual.

### Referência de proposta discutida

Setup de **R$ 45 mil** e mensalidade de **R$ 4.900** totalizam **R$ 103.800 em doze meses**. A faixa inicial discutida foi R$ 35–45 mil e R$ 3.900–4.900/mês. Vincular o setup à implantação e aos testes, detalhar franquia, suporte e custos externos. Separar o investimento no produto comum da implantação do cliente.

> **Leitura responsável.** Horas liberadas podem absorver volume e melhorar qualidade. Só há economia de caixa se houver redução de despesa ou contratação evitada. Deduzir custos variáveis, suporte e adoção antes de calcular retorno.

<a id="p41"></a>

## Plano de entrega e decisões em aberto

Planejamento inicial para uma equipe pequena com liderança de produto, engenharia backend e frontend, apoio de infraestrutura e uma pessoa de controladoria disponível. Reestimar após as provas técnicas.

| Janela indicativa | Entrega e responsável principal | Critério de saída |
| --- | --- | --- |
| Semana 1 | Produto e escritório mapeiam uma jornada real. TI esclarece Google, caixas e Legal One. | Exemplo rotulado, matriz de alçadas, restrições e fonte oficial por campo. |
| Semana 2 | Engenharia testa orquestração, Gmail e identificação entre dois tenants. | Aprovação retomada, falha recuperada e nenhuma duplicação na prova. |
| Semanas 3–4 | Backend e frontend entregam instalação do modelo, caixa, triagem, conflito, pasta e histórico. | Casos sintéticos percorrem o fluxo sem vazamento. Projeto B usa o mesmo pacote. |
| Semanas 5–6 | Controladoria configura prazos. Produto entrega revisão, painel, escritório inicial e mensagens assistidas. | Uma revisão pode ser devolvida e retomada nos dois modos. Envio real continua desligado. |
| Semanas 7–8 | Operações conduz piloto paralelo, métricas e treinamento, incluindo uso do Legal One onde aplicável. | Relatório de divergências e correções. Aprovação das primeiras escritas internas. |
| Após aceite | Ativação por carteira, suporte e medição. Reavaliar envio, API externa e segundo cliente. | Ensaio de rollback, monitoramento e responsável de plantão definidos. |

### O que pedir no primeiro workshop

**Ao escritório.** Uma linha de conflito e de ofício anonimizadas, um exemplo completo de pasta, prazo ambíguo, caso urgente, retorno com ressalva e e-mail que dispara providência. Confirmar assinaturas, substituições, migração e faturamento.

**À TI.** Escopo da restrição Google, conta e delegação para a caixa, região, circulação de anexos, autorização de modelos e termos de API. Registrar o dono de cada integração.

**À equipe do produto.** Definir motor após prova, modelo mínimo, campos obrigatórios e indicadores de base. Demonstrar um fluxo com a IA indisponível.

> **Próximo marco.** Aprovar uma especificação executável de ofícios com casos de teste e duas instalações isoladas. A janela acima descreve um piloto assistido. Não inclui produto completo, aprovação externa de provedores nem migração histórica.

<a id="p42"></a>

## Fontes e rastreabilidade

Versão 1.0 preparada em 20 de dezembro de 2026. As referências técnicas estão ligadas diretamente aos respectivos tópicos. Este índice distingue observação de código, documentação pública e proposta de arquitetura.

### Materiais do projeto

**17/12.** Duas fotografias das notas manuscritas sobre controladoria, ofícios, documentos, equipe e Legal One. **19/12.** SIGO2-fluxo-automacao-v0.md e SIGO2-visao-agentes-v0.md, lidos integralmente. **17 a 20/12.** Discussões sobre stack, escritório virtual, integração, produtividade, preço e nome do produto. SIGO2 foi mantido como referência histórica.

### Repositórios privados consultados via MyKirya

| Revisão e acesso | Amostra de código examinada | O que a leitura sustenta |
| --- | --- | --- |
| [Core · 5f919224](https://github.com/kognitalab/kirya_core/tree/5f919224c2c08c68d2cc01f990d98a5d9e110361/backend/app) | [Workspace](https://github.com/kognitalab/kirya_core/blob/5f919224c2c08c68d2cc01f990d98a5d9e110361/backend/app/connectors/google_workspace_runtime.py), [trilha de aplicações](https://github.com/kognitalab/kirya_core/blob/5f919224c2c08c68d2cc01f990d98a5d9e110361/backend/app/services/app_trail.py), serviços e registro de conectores. | Escopo do adaptador e contrato fechado da trilha. |
| [Agency · aba21304](https://github.com/kognitalab/kirya_agency/tree/aba21304e34038bec455b9ac13d1a2b86bbe277e/backend/app) | [Workflow de compras](https://github.com/kognitalab/kirya_agency/blob/aba21304e34038bec455b9ac13d1a2b86bbe277e/backend/app/workflows/procurement.py) e [aprovações](https://github.com/kognitalab/kirya_agency/blob/aba21304e34038bec455b9ac13d1a2b86bbe277e/backend/app/approvals/service.py). | Padrão da prova de conceito para aprovação e retomada. |
| [Metamorph · 23e139aa](https://github.com/kognitalab/kirya_metamorph/tree/23e139aa78a40fd2807d2a482f1336104ca6c092/backend/app) | [Identidade](https://github.com/kognitalab/kirya_metamorph/blob/23e139aa78a40fd2807d2a482f1336104ca6c092/backend/app/identity/port.py), [outbox](https://github.com/kognitalab/kirya_metamorph/blob/23e139aa78a40fd2807d2a482f1336104ca6c092/backend/app/audit/outbox.py) e diretório de composição. | Sessão local e entrega posterior de atividade. |

### Documentação primária para implementação

**Integrações.** Gmail [push](https://developers.google.com/workspace/gmail/api/guides/push), [sincronização](https://developers.google.com/workspace/gmail/api/guides/sync) e [escopos OAuth](https://developers.google.com/workspace/gmail/api/auth/scopes). Thomson Reuters [Legal One Firms Brasil](https://developerportal.thomsonreuters.com/legal-one-firms-brazil), inclusive a ressalva do portal sobre campos obrigatórios.

**Execução.** Temporal [workflows](https://docs.temporal.io/workflows), [atividades](https://docs.temporal.io/activities) e [sinais no Python](https://docs.temporal.io/develop/python/message-passing). Google [Cloud Run](https://cloud.google.com/run/docs/overview/what-is-cloud-run), [backups Cloud SQL](https://cloud.google.com/sql/docs/postgres/backup-recovery/backups) e [saída estruturada do Gemini](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/control-generated-output).

**Acesso e experiência.** [PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [autorização MCP](https://modelcontextprotocol.io/specification/latest/basic/authorization), [WCAG 2.2](https://www.w3.org/TR/WCAG22/) e [LGPD, texto oficial](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm). Referências para desenho e validação com os responsáveis.

> **Limites da revisão.** A inspeção foi estática e amostral. A presença de um módulo no repositório não garante compatibilidade ou operação em produção. Os conectores, os tempos, a matriz de acesso e o ganho de produtividade ainda precisam de validação no piloto.
