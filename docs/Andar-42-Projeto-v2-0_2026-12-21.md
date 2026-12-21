# Andar 42

**Documento de projeto · v2.0 · 21/12/2026**

Produto independente multi-tenant e aplicação ao escritório de advocacia. Substitui a v1.0 de 20/12/2026. A versão em PDF continua sendo a v1.0; os dois esboços de tela foram trazidos dela para este arquivo.

<a id="p2"></a>

## O que construir primeiro

Uma equipe deve conseguir receber um ofício, decidir se pode abrir o caso, revisar o prazo e demonstrar o que fez. O primeiro teste do Andar 42 é concluir esse percurso e conseguir repeti-lo em outro escritório por configuração.

> **Decisão de produto.** Lançar de forma independente, hospedado no Azure. O projeto jurídico será uma instalação de um modelo versionado. Identidade, dados e execução funcionam sem um serviço Kirya em execução. O código de chave própria de modelo (BYOK) e de agentes externos por MCP (BYOA) vem da Kirya desde a primeira entrega.

<a id="mudancas-v2"></a>

### O que mudou na v2.0

Decisões tomadas em 21/12/2026 e correções da revisão da v1.0. Cada item aponta para a seção alterada.

| Tema | v1.0 | v2.0 |
| --- | --- | --- |
| Nuvem | Topologia de referência no Google Cloud. | Azure para aplicação, banco, segredos e observação. Ver [Topologia de referência no Azure](#p17). |
| IA generativa | Gemini via Vertex AI, com a exigência Google em aberto. | Somente modelos Gemini, com a chave do cliente (BYOK). Ver [Gemini com chave do cliente e agentes externos](#byok-byoa). |
| Agentes do cliente | Consulta por MCP em P1. | Consulta por MCP, somente leitura, em P0, com reuso do servidor MCP da Kirya. |
| Fluxos | Editor visual assistido em P0. | Definição tipada, validador, execução em LangGraph, simulação e visualização do grafo em P0. Edição por arrastar em P1. Ver [Da edição à execução de um fluxo](#p23). |
| Escritório virtual | "Escritório simplificado" em P0. | Confirmado em P0 como argumento de venda, com escopo fechado. Ver [Escritório virtual](#p21). |
| Motor de execução | Temporal, Flowable ou Conductor. | LangGraph como camada de fluxo. A prova decide a camada durável: estado em PostgreSQL com agendador próprio ou Temporal. Ver [Escolha do motor de execução](#p8). |
| Reuso da Kirya | Tabela de referências por área. | Plano de porte por capacidade, com origem, modo e fase. Ver [O que extrair do Kirya Core](#p10). |
| Criptografia | Não tratada. | Postura pós-quântica desde o primeiro commit, com o módulo de criptografia da Kirya. Ver [Criptografia pós-quântica desde o início](#pqc). |
| Eventos do Workspace | Aviso do Gmail por Pub/Sub. | Avisos por push do Gmail e do Drive e avisos à equipe pelo Google Chat em P0, com conciliação periódica como rede de segurança. Ver [Eventos e avisos no Google Workspace](#eventos-workspace). |
| Escopo | Um único P0. | P0 separado em mínimo da plataforma e fatia do cliente fundador. Ver [Casos de uso e limites do MVP](#p5). |
| Vocabulário | Papéis com nomes diferentes entre histórias, mesas e exemplos. | [Vocabulário do produto](#glossario) e nomes alinhados nas histórias e nas mesas. |
| Decisões em aberto | Espalhadas por dez seções. | Reunidas no [Registro de decisões](#decisoes). |
| Proposta comercial | Cenários de valor, sem custos nem condições. | Estrutura de custos, efeito do BYOK e [Condições do cliente fundador](#condicoes-fundador). |
| Prazo | Oito semanas até o piloto paralelo. | Fases reestimadas, com descoberta antes do preço fechado. Ver [Plano de entrega](#p41). |

### Roteiro do documento

**01 · Conceito**
- [O trabalho que o produto organiza](#p3)
- [Do produto ao projeto de um cliente](#p4)
- [Vocabulário do produto](#glossario)

**02 · Aplicações**
- [Casos de uso e limites do MVP](#p5)

**03 · Histórias**
- [Histórias da equipe de operação](#p6)
- [Histórias de gestão e configuração](#p7)

**04 · Código aberto**
- [Escolha do motor de execução](#p8)
- [Editor, formulários e escritório](#p9)

**05 · Reuso interno**
- [O que extrair do Kirya Core](#p10)
- [Agency e Metamorph como precedentes](#p11)
- [Como duplicar sem perder o controle](#p12)

**06 · Tecnologia**
- [Stack sugerida no Azure](#p13)
- [Gemini com chave do cliente e agentes externos](#byok-byoa)

**07 · Arquitetura funcional**
- [Serviços e fronteiras da aplicação](#p14)
- [Modelo de dados e autoridade](#p15)
- [APIs, eventos e ações irreversíveis](#p16)

**08 · Infraestrutura**
- [Topologia de referência no Azure](#p17)
- [Isolamento, sigilo e ciclo de vida](#p18)
- [Criptografia pós-quântica desde o início](#pqc)
- [Operação, custos e recuperação](#p19)

**09 · Experiência**
- [Painel para organizar o dia](#p20)
- [Escritório virtual para acompanhar o fluxo](#p21)
- [Uma linguagem visual e um só estado](#p22)

**10 · Fluxos modulares**
- [Da edição à execução de um fluxo](#p23)
- [Catálogo mínimo de componentes](#p24)
- [Exemplo de definição e controle de IA](#p25)

**11 · Kirya**
- [Acoplamento gradual à Kirya](#p26)
- [Ontologia, trilha e conversa com os dados](#p27)

**12 · Primeiro cliente**
- [O que as notas do escritório pedem](#p28)
- [Como criar o projeto no Andar 42](#p29)
- [Configuração de referência do escritório](#p30)
- [Entrada, conflito e abertura do caso](#p31)
- [Da demanda à próxima providência](#p32)
- [As dez funções do escritório virtual](#p33)
- [Os três relógios da controladoria](#p34)
- [Eventos e avisos no Google Workspace](#eventos-workspace)
- [Gmail, documentos e sistemas externos](#p35)
- [Pasta, evidência e transferência](#p36)
- [OF-042 do início ao fim](#p37)
- [Homologação e critérios de ativação](#p38)

**13 · Referências**
- [Produtos de mercado para estudar](#p39)

**14 · Viabilidade**
- [Produtividade e preço do primeiro caso](#p40)
- [Condições do cliente fundador](#condicoes-fundador)

**15 · Execução**
- [Plano de entrega](#p41)
- [Registro de decisões](#decisoes)

**16 · Evidências**
- [Fontes e rastreabilidade](#p42)

### Como interpretar as propostas

As notas de 17/12 e os fluxos de 19/12 sustentam o caso inicial. As arquiteturas, interfaces, nomes de campos, metas e estimativas deste documento são propostas. Os exemplos usam dados fictícios. O [Registro de decisões](#decisoes) reúne o que ainda exige confirmação e as últimas seções registram as fontes.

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

<a id="glossario"></a>

## Vocabulário do produto

A v1.0 usava nomes diferentes para a mesma coisa nas histórias, nas mesas e nos exemplos. Os termos abaixo valem para todo o documento, para o modelo de dados e para a interface.

| Termo | Significado no Andar 42 | Observação |
| --- | --- | --- |
| Ofício | Comunicação formal recebida pelo escritório que exige resposta ou providência dentro de um prazo. | A natureza e a origem dos ofícios do escritório ainda precisam ser confirmadas (D-09). |
| Entrada | Mensagem, linha de planilha ou formulário recebido e ainda não associado a um caso. | Fica restrita até o vínculo ser confirmado. |
| Caso | Objeto de negócio com linha do tempo, pasta, partes e prazos. No piloto, um ofício aberto, como OF-042. | Um caso acumula várias demandas. |
| Demanda | Pedido dentro de um caso que inicia uma execução, como responder ao ofício ou tratar o retorno do cliente. | Cada demanda cria uma execução. |
| Execução | Uma tentativa de cumprir um fluxo para uma demanda, fixada a uma versão. | Termina; o caso permanece. |
| Etapa | Um nó do fluxo em uma execução. | Regra, IA, pessoa ou conector. |
| Tarefa | Trabalho atribuído a uma função ou pessoa, com prazo e decisão esperada. | É o que aparece na fila e nas mesas. |
| Providência | Tarefa de acompanhamento gerada por um acontecimento, em especial um e-mail de saída confirmado. | Termo das notas do escritório. |
| Parte | Pessoa ou empresa envolvida em um caso, usada na verificação de conflito. | |
| Carteira | Conjunto de casos de um mesmo cliente do escritório. É a unidade de restrição de acesso dentro do projeto. | Confirmar se o escritório usa essa divisão (D-10). |
| Função | Divisão do trabalho definida pelo modelo, como recepção ou controladoria. Pode ser exercida por regra, IA, pessoa ou uma combinação. | A v1.0 também chamava de "papel funcional". |
| Mesa | Representação de uma função no escritório virtual. | Nem toda função tem mesa. |
| Papel de acesso | O que uma pessoa pode fazer no produto: administrar o tenant, administrar o projeto, operar uma função, aprovar envio externo ou auditar. | Atribuído por projeto e carteira. |
| Alçada | Limite do que um papel de acesso pode decidir sozinho. | |
| Proposta | Sugestão produzida por IA ou regra, sempre com evidência, que aguarda decisão. | |
| Aprovação | Decisão de uma pessoa sobre um conteúdo e uma ação específicos. | |
| Efeito | Ação com consequência fora do Andar 42, como enviar um e-mail ou criar uma pasta. | |
| Recibo | Registro do que o provedor externo confirmou sobre um efeito. | |
| BYOK | Chave própria: o tenant fornece a credencial do modelo Gemini usada em seus projetos. | Do inglês *bring your own key*. |
| BYOA | Agente próprio: a pessoa consulta o Andar 42 pelo assistente de IA que já usa, por MCP. | Do inglês *bring your own agent*. |

"Coordenação" tinha dois sentidos na v1.0. Nesta versão, **coordenação do fluxo** é a função automática que decide o próximo passo, e **coordenador da equipe** é a pessoa que redistribui trabalho e define substitutos.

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

A v1.0 tinha um único P0 que somava a plataforma e o projeto do escritório. Separar os dois permite estimar e cobrar cada parte de forma distinta: o mínimo da plataforma é investimento no produto comum, a fatia do cliente fundador é implantação.

| Corte | O que entra | O que fica de fora deste corte |
| --- | --- | --- |
| P0 · mínimo da plataforma | Tenant, projeto, carteira e papéis de acesso com isolamento testado em dois tenants. Fila e tarefas. Aprovação vinculada ao conteúdo, efeito com recibo e conciliação. Trilha local. Definição tipada de fluxo, validador, execução em LangGraph, simulação e visualização do grafo. Entrada de eventos por push do Google Workspace. Painel e escritório virtual sobre a mesma projeção. Gemini com a chave do tenant. Consulta por MCP, somente leitura. | Edição do fluxo por arrastar, editor de layout das mesas, mais de um provedor de modelo, ações por MCP, federação com a Kirya. |
| P0 · fatia do cliente fundador | Modelo "Ofícios e controladoria". Leitura da caixa, planilhas de conflito e de ofícios, pasta no Drive, três prazos, minuta por modelo, revisão, envio aprovado, registro de saída e providência. Seis mesas. Pacote de homologação. | Legal One, transferência, faturamento, memorando de outros casos. |
| P1 | Edição visual de fluxos pelo cliente, OCR dedicado se a amostra exigir, Legal One se contratado, memorando de outros casos, transferência, faturamento e novos modelos. | |

Cada tipo de nó do catálogo e cada conector entram em P0 somente se o fluxo de ofícios precisar deles. Os demais cenários da tabela acima servem para revisar o desenho, sem gerar código agora.

> **Fora do piloto.** Decisão jurídica autônoma, protocolo judicial, migração em massa, execução de código arbitrário por clientes e cobrança automática.

<a id="p6"></a>

## Histórias da equipe de operação

As histórias descrevem o resultado esperado. Os critérios de aceite podem virar testes de ponta a ponta com caixas e documentos sintéticos. Todas as histórias desta seção são P0. Cada uma tem ao menos um cenário correspondente em [Homologação e critérios de ativação](#p38).

| ID · função ou papel | Necessidade | Aceite observável |
| --- | --- | --- |
| 01 · Recepção | Quero ver cada mensagem uma vez para não abrir dois casos. | Ao receber duas notificações da mesma mensagem, a fila exibe uma entrada. Anexos de mesmo nome mantêm identidades distintas. |
| 02 · Recepção | Quero escolher um caso quando houver homônimos. | Com dois candidatos, vejo somente os permitidos. Até resolver o vínculo, nenhum arquivo vai para a pasta de cliente. |
| 03 · Cadastro | Quero bloquear ou liberar a abertura com justificativa. | Ao bloquear, não surge pasta nem linha de ofício. Nova decisão registra autor e motivo, preservando a anterior. |
| 04 · Controladoria | Quero conferir cada prazo na fonte antes de ativá-lo. | A tela mostra trecho, página, fuso e política. Uma data incompleta gera pendência com dono. Alterá-la conserva o valor anterior. |
| 05 · Assistência jurídica | Quero usar o modelo correto e localizar a origem das afirmações. | Ao gerar minuta, vejo versão, campos sem fonte e links para os trechos. Se o modelo falha, consigo redigir manualmente. |
| 06 · Aprovador externo | Quero autorizar uma versão específica para destinatários conhecidos. | Editar cópia, corpo, anexo ou destinatário após a aprovação invalida o envio e reabre a revisão. |
| 07 · Secretaria | Quero saber se o envio gerou a providência esperada. | Quando o Gmail confirma e a sincronização lê a saída, há uma tarefa por regra. Se o estado for incerto, vejo reconciliação pendente. |
| 08 · Coordenador da equipe | Quero redistribuir trabalho sem perder os prazos. | Ao transferir a tarefa, o novo responsável recebe o alerta. O prazo original e o histórico de atribuições permanecem. |

### Exemplo de aceite negativo

Dada uma minuta aprovada às 10h, se às 10h02 o revisor perde acesso à carteira e às 10h03 a fila tenta enviar, o serviço reavalia a autorização. O envio fica suspenso e uma tarefa de nova aprovação entra na fila. O registro anterior continua visível para auditoria.

<a id="p7"></a>

## Histórias de gestão e configuração

Um produto multi-tenant precisa permitir implantação, atualização, suspensão e saída de um cliente por procedimentos repetíveis.

| ID · papel | Fase | Necessidade | Aceite observável |
| --- | --- | --- | --- |
| 09 · Implantação | P0 | Quero instalar um modelo e descobrir o que falta conectar. | O assistente enumera capacidades, aponta campos sem mapeamento e bloqueia publicação com dependência obrigatória ausente. |
| 10 · Administração | P0 | Quero limitar uma equipe a uma carteira. | Uma busca, URL direta, exportação, notificação ou consulta MCP não revela o conteúdo nem a existência de itens restritos. |
| 11 · Analista de implantação | P0 | Quero experimentar uma alteração antes de publicar. | A simulação produz o caminho, as regras e as chamadas previstas sem escrever no provedor. A versão antiga continua executável. |
| 12 · Gestor | P0 | Quero alternar entre escritório e painel sem refazer a busca. | O mesmo projeto, caso, período, mesa, tarefa e filtros permanecem na troca. A contagem coincide sob a mesma revisão. |
| 13 · Auditoria | P0 | Quero explicar por que um envio foi autorizado. | Consigo relacionar regra, autor, versão, aprovação e recibo externo sem abrir o corpo da mensagem no log técnico. |
| 14 · TI | P0 | Quero antecipar interrupções de uma conexão, inclusive da chave do modelo. | A tela distingue validade conhecida, expiração indeterminada e último teste. O mesmo vale para os canais de aviso do Workspace. Revogar OAuth ou a chave Gemini suspende só os fluxos dependentes e mantém o caminho manual. |
| 15 · Sócio | P0 para espera, P1 para custo | Quero saber onde há espera e quanto custa cada caso. | O painel separa tempo humano, fila e tempo de máquina. Custos incompletos vêm marcados com cobertura ou ausência de dados. |
| 16 · Agente pessoal | P0, somente leitura | Quero perguntar ao assistente de IA que já uso o que depende de mim hoje. | A resposta informa instante de atualização, fonte e link sob minha identidade e minhas carteiras. O assistente não consegue aprovar uma minuta nem iniciar um efeito. |

### Definição de pronto

Para cada história, mostrar caminho feliz, falha segura, repetição e tentativa sem permissão. Registrar evidência de teste, versão usada e responsável. Antes do piloto, um segundo tenant sintético deve acompanhar toda a suíte.

<a id="p8"></a>

## Escolha do motor de execução

A execução tem duas camadas. A camada de fluxo descreve o grafo: etapas, rotas, subfluxos e pausas para decisão humana. A camada durável garante que uma espera de dias sobreviva a uma queda, que os lembretes disparem no horário e que um efeito não se repita. A decisão de 21/12 é apoiar a camada de fluxo em uma biblioteca de mercado, o LangGraph, em vez de escrever um interpretador próprio. A prova técnica passa a decidir apenas a camada durável.

### O que a inspeção mostrou

- O Kirya Core não usa motor de fluxo. Roda hoje em Azure App Service com Azure Database for PostgreSQL. Os arquivos de implantação em AKS existem e nunca foram executados.
- O Agency usa Temporal apenas em modo de desenvolvimento, com persistência em SQLite e sem arquivos de implantação. O que se reaproveita dele é o padrão de aprovação e recibo, que não depende do motor.
- Core, Agency e Metamorph não usam LangGraph. Ele é novo para essa base de código.
- O Temporal Cloud no Azure está em prévia pública desde 17/11/2026, com acesso por aprovação e duas regiões (Central US e Australia East). Fora disso, Temporal no Azure significa operar o serviço em AKS.

### Camada de fluxo · LangGraph

[LangGraph](https://github.com/langchain-ai/langgraph) · MIT, versão 1.3.5 em 21/12/2026, com gravação de estado em PostgreSQL por pacote também MIT.

| O que o LangGraph entrega | O que continua sendo do Andar 42 |
| --- | --- |
| Grafo com nós, rotas condicionais e subgrafos, que recebe a definição tipada de cada fluxo. | A definição publicada e versionada, o validador e a simulação. |
| Pausa para decisão humana e retomada com a resposta. | O registro da decisão no banco, que é a autoridade. A retomada do grafo é só o aviso. |
| Estado gravado a cada etapa no PostgreSQL do produto. | Manter conteúdo de documentos fora do estado e separar as execuções por tenant. |
| Nós escritos em Python comum, com Pydantic AI e a chave do tenant dentro deles. | Efeito único: intenção registrada, recibo e conciliação, porque um nó é executado de novo desde o início ao retomar. |

Três lacunas da biblioteca aberta definem o que a prova precisa cobrir:

- **Lembretes e prazos.** Não há agendador. Temporizadores de alerta e de expiração de aprovação ficam em uma tabela própria e um worker.
- **Retomada após queda.** A execução vive no processo que a chamou. Um worker do produto precisa localizar execuções interrompidas e retomá-las do último estado gravado.
- **Versão fixa por execução.** O LangGraph aplica o grafo mais novo a todas as execuções, inclusive as pausadas. Para que um caso em andamento termine na versão em que começou, cada versão publicada é registrada como um grafo de nome próprio.

### Camada durável · candidatos da prova

| Candidato | Vantagem relevante | Custo que permanece | Papel na prova |
| --- | --- | --- | --- |
| LangGraph com estado em PostgreSQL e agendador próprio | Nenhum serviço novo. Os workers rodam em um segundo Web App do mesmo plano. | Escrever e testar o agendador e a retomada após queda. | Escolhido: passou na prova PR1 em 21/12. |
| LangGraph sobre [Temporal](https://github.com/temporalio/temporal) · MIT | Espera, timers e retomada maduros. O Temporal publica uma extensão para executar grafos LangGraph. | Um serviço a mais para operar (AKS) ou contratar (prévia no Azure, fora do Brasil). Extensão não avaliada. | Candidato 2, se o primeiro falhar em um critério eliminatório. |
| [DBOS Transact](https://github.com/dbos-inc/dbos-transact-py) · MIT ou [Durable Task Scheduler](https://learn.microsoft.com/azure/durable-task/scheduler/durable-task-scheduler) do Azure | Camada durável pronta, a primeira no próprio PostgreSQL e a segunda como serviço gerenciado. | Combinação com LangGraph a investigar. | Reserva. |
| [Flowable](https://github.com/flowable/flowable-engine) · Apache 2.0 | BPMN, decisões e tarefas humanas prontas. | Runtime Java, fora da pilha da equipe. Substituiria o LangGraph. | Só se BPMN virar requisito de intercâmbio. |

O [Conductor OSS](https://github.com/conductor-oss/conductor) saiu da comparação. Ele exige servidor Java e infraestrutura própria e não traz reuso.

### Prova em até cinco dias úteis por candidato

**Cenário comum.** Receber um documento, executar uma extração simulada, solicitar revisão, disparar lembrete e escrever em um provedor falso. O fluxo é lido de uma definição tipada, como em [Da edição à execução de um fluxo](#p23). Interromper o worker durante a espera, publicar nova versão do fluxo e responder duas vezes à aprovação antiga.

**Critérios eliminatórios.** Recuperar a espera sem intervenção no banco, concluir a versão original, gerar apenas um efeito, recusar a decisão duplicada e reconstruir a trilha. Incluir um acesso negado entre tenants e uma decisão que chega antes do início da espera.

**Como pontuar.** Para opções aprovadas, atribuir 0 a 5 em recuperação e testes (30%), tempo de implementação das tarefas humanas e dos temporizadores (25%), operação e custo no Azure (25%), reuso Kirya (10%) e autonomia de quem modela (10%). Guardar código, horas e falhas do teste. Não houve benchmark nesta etapa.

> **Regra de escolha.** Adotar uma única camada durável no produto. Se o candidato 1 passar nos critérios eliminatórios, ele é o escolhido, por não acrescentar um serviço a operar. A prova PR1 passou em todos os critérios em 21/12/2026, e o candidato 1 foi escolhido; o resultado está em `scripts/proofs/pr1_durable_flow/RESULT.md`.

<a id="p9"></a>

## Editor, formulários e escritório

O servidor valida a definição de um fluxo sem abrir a interface. Essa fronteira permite trocar a visualização ou o motor sem redesenhar cada projeto. As licenças e a atividade dos repositórios abaixo foram conferidas no GitHub em 21/12/2026.

| Projeto | Aplicação no Andar 42 | Decisão proposta |
| --- | --- | --- |
| [React Flow](https://github.com/xyflow/xyflow) · MIT | Desenhar o grafo do fluxo, o percurso de um caso e o resultado da simulação. Em P1, arrastar etapas e conectar portas. | Adotar. A Kirya usa reagraph e cytoscape, que servem para grafos de rede e não para fluxos com portas. Serializar somente IDs, tipos e parâmetros aprovados. Manter coordenadas no layout. |
| [JSON Forms](https://github.com/eclipsesource/jsonforms) · MIT | Gerar formulários de revisão e de configuração a partir de JSON Schema. | Adotar, com componente próprio de evidência. A alternativa é [react-jsonschema-form](https://github.com/rjsf-team/react-jsonschema-form) · Apache 2.0, mais usada. Decidir em um dia de prova com o formulário de revisão de prazo. Validar sempre no servidor. |
| SVG e HTML, sem biblioteca | Renderizar as seis mesas, os estados e a passagem de trabalho do escritório virtual em P0. | Adotar. Ações ficam no DOM, o que preserva teclado e leitor de tela. |
| [PixiJS](https://github.com/pixijs/pixijs) · MIT | Renderizar a cena quando houver muitas mesas ou animação contínua. | Adiar. Migrar só se o desempenho medido justificar. |
| [Workflow Builder](https://github.com/synergycodes/workflowbuilder) · Apache 2.0 | Exemplo de editor sobre React Flow. | Só referência. Projeto pequeno; não usar como base. |
| [Claw Empire](https://github.com/GreenSheep01201/claw-empire) · Apache 2.0 e [Pixel Agents](https://github.com/pixel-agents-hq/pixel-agents) · MIT | Estudar como representar atividade de agentes e passagem de trabalho. | Só referência de interação. Claw Empire não recebe alterações desde março de 2026. Criar arte própria e conferir a licença de cada ativo gráfico, que pode diferir da licença do código. |
| [Langflow](https://github.com/langflow-ai/langflow) · MIT | Referência para configurar modelo, ferramentas e testes de um nó de IA. | Só referência. Evitar uma segunda definição do fluxo operacional. |

### Integrações e documentos

**Conectores.** Os conectores Google do piloto são escritos com as bibliotecas oficiais do Google, já usadas no Kirya Core. O [Activepieces](https://github.com/activepieces/activepieces) fica para avaliação em P1, para conectores pouco frequentes: o núcleo é MIT e os diretórios de recursos empresariais têm licença comercial. O [n8n](https://docs.n8n.io/sustainable-use-license/) fica fora do produto, porque sua licença restringe oferecer o software como serviço hospedado a clientes.

**Leitura de documentos.** Começar enviando o PDF diretamente ao Gemini, que lê documentos digitalizados, e medir erros em datas, conservação de páginas e custo por documento útil na amostra do escritório. Testar o [Docling](https://github.com/docling-project/docling) · MIT se a amostra mostrar falhas que uma etapa de OCR anterior resolveria. A escolha é o item D-16.

> **Controle de dependências.** Registrar versão, licença do componente e dos ativos, avisos, responsável e alternativa de saída. As licenças citadas são as indicadas pelos repositórios na data da consulta. A versão efetivamente distribuída exige uma conferência própria.

<a id="p10"></a>

## O que extrair do Kirya Core

O primeiro código do Andar 42 é copiado da Kirya, não escrito do zero. Esta seção é o plano de porte. Ela vem de três leituras do repositório kirya_core: a da v1.0, na revisão 5f919224c2c0, e duas em 21/12, na revisão e0b3e487, uma para BYOK e BYOA e outra para medir, capacidade por capacidade, o que pode ser copiado. Os caminhos partem de backend/app/, salvo indicação. As fases FC0 a FC6 são as do [roadmap do cliente fundador](ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md).

### Regras do porte

- Copiar de uma revisão fixa e registrar cada arquivo no inventário de cópias, no mesmo commit, com o que foi cortado.
- Trazer os testes junto com o código. Um módulo portado está pronto quando seus testes passam no Andar 42.
- Nenhuma importação de pacote da Kirya e nenhuma chamada a um serviço Kirya. Um arquivo copiado que ainda importa a ontologia, os módulos de custo ou o registro de conectores não está terminado.
- **Extrair os modelos primeiro.** No Core, quase todos os modelos ficam em um único arquivo de 3.105 linhas, `models/database.py`, junto com o grafo da ontologia, e algumas tabelas da plataforma apontam para ele. O Andar 42 precisa de um arquivo próprio só com as tabelas da plataforma. Todos os outros portes dependem deste.
- Não alterar os repositórios da Kirya.

### O que é portado, como e quando

O modo é **como está** (copiar e ajustar nomes e caminhos), **cortar** (copiar e remover as dependências listadas) ou **padrão** (acoplado demais ao Core; escrever código novo seguindo a ideia).

| Capacidade | Origem no Kirya Core | Modo | Cortar ou acrescentar | Fase |
| --- | --- | --- | --- | --- |
| Modelos da plataforma | `models/database.py`: usuário, tenant, vínculo, convite, evento de auditoria | cortar | Cortar tudo o que depende do grafo. Acrescentar projeto, carteira e segurança por linha. | FC0 |
| Criptografia | `core/crypto/` (envelope versionado, chaves, JWT, tokens, senhas, política de TLS do banco) e seus testes | como está | Sem o módulo de formatos antigos. Ver [Criptografia pós-quântica desde o início](#pqc). | FC0 |
| CSRF, ocultação em logs, rastreamento, limite de taxa | `services/csrf.py`, `log_redaction.py`, `observability.py`, `services/rate_limit.py` | como está | O limite de taxa é em memória; basta para o piloto. | FC0 |
| Cabeçalhos de segurança, ocultação de erros, saúde e prontidão | Blocos dentro de `main.py`; `services/readiness.py` | como está | Copiar os blocos, não o arquivo de 841 linhas. | FC0 |
| Códigos de erro | `error_codes.py` | padrão | Mesmo formato, códigos próprios deste produto. | FC0 |
| Traduções | `presentation_locale.py`, `presentation_messages.py`, `i18n/`; no frontend, `locale.tsx`, `messages.ts`, `i18n/` | como está | O português do Brasil já é o idioma padrão. Começar com catálogos vazios. | FC0 |
| Infraestrutura de testes | `tests/conftest.py`, `tests/marker_rules.py`, `tests/pg_fixture.py`, `scripts/select_tests.py`, `scripts/flaky_tests.py`, o fluxo `tests.yml` | cortar | Cortar os ajustes específicos da Kirya. | FC0 |
| Implantação no Azure | Módulos OpenTofu `postgres`, `keyvault` e `identity`; o fluxo `deploy-azure.yml`, que publica em App Service | cortar | Dispensar AKS, Helm e os módulos de OpenAI e Metamorph. | FC0 |
| Casca do frontend | `frontend-next/src`: `AppShell.tsx`, cabeçalho, menu da conta, `services/authService.ts`, `tenant/ui.tsx`, aviso e diálogo | cortar | Navegação e tema novos. Não copiar `apiService.ts`, de 8.557 linhas; escrever um cliente pequeno por domínio. | FC0 |
| Login e sessão | `api/auth.py`, `services/auth_service.py`, `middleware/auth_middleware.py`, `api/google.py`, `services/google_oidc.py`, `tenant_google_jit.py` e correlatos, com seus testes | cortar | Cortar Microsoft Entra, o provedor do Metamorph e a recuperação por e-mail. **Acrescentar troca de tenant:** o Core usa sempre o primeiro vínculo da pessoa. | FC2 |
| Segundo fator | `api/mfa.py`, `services/mfa_*.py`, `models/mfa.py` | cortar | Só se houver senha local (D-20). | FC2 |
| Autorização | `services/authorization.py`, primeiras 220 de 501 linhas | cortar | Cortar as permissões da ontologia. Papéis de acesso próprios. O Core não tem segurança por linha no PostgreSQL; essa parte é nova. | FC2 |
| Trilha, gravação | Modelo de evento de auditoria, `services/audit_conventions.py`, `services/request_context.py` | como está | Acrescentar caso e causa ao evento. | FC2 |
| Trilha, leitura | `services/activity_trail.py`, de 974 linhas | padrão | Presa à ontologia. Escrever um leitor simples com os mesmos filtros e paginação. | FC2 |
| Cofre de segredos | `services/connector_secrets.py` | como está | Só importa configuração e criptografia. | FC2 |
| E-mail de convite | `workers/password_email_worker.py`, `services/password_email_queue.py` | cortar | Manter só o convite. | FC2 |
| Fila durável de passos | `services/run_control.py`, de 739 linhas, e `workers/operation_worker.py` | padrão | Reserva de linha, prazo de reserva, batimento, tentativas e recuperação. Cortar os modelos e os manipuladores da ontologia. Acrescentar o horário de vencimento, para os temporizadores. | FC3 |
| Telas de membros e convites | `frontend-next/src/tenant/MembersPage.tsx`, `InvitationLink.tsx`, `TenantConfigurationPage.tsx` | cortar | Acrescentar atribuição de carteira. | FC2 |
| Aprovação vinculada ao conteúdo e recibos | Kirya Agency: `approvals/service.py`, `receipts/action_receipts.py` | cortar | Cortar personas, mandatos e a ligação com o Temporal. O `approval_requests.py` do Core depende de restrições da ontologia e não é a origem. | FC3 |
| Cliente Google | `google_drive_module/drive_client.py` e a paginação de `drive_fetch.py` | cortar | Ampliar os escopos, hoje só de leitura. Acrescentar repetição em falha, que o Core não tem. | FC4 |
| Contrato de conector | `connectors/contracts.py` | padrão | O registro e o serviço de credenciais dependem do grafo. Manter a ideia de teste de conexão e de contexto tipado. | FC4 |
| Provedor de modelo por tenant | `common/llm_provider.py`, de 1.418 linhas, e `common/llm_models.py` | cortar | Manter o protocolo e a resolução por tenant. Cortar os módulos de uso e custo e os outros provedores. **Acrescentar o provedor Gemini.** | FC5 |
| Tela de cadastro da chave | `frontend-next/src/tenant/LLMConfiguration.tsx` | cortar | Um provedor só. | FC5 |
| Servidor MCP | `mcp_adapter/`, cerca de 7.000 linhas sem as ferramentas de desenvolvimento | cortar | Cortar as ferramentas da Kirya e as ligações com a ontologia. Manter o servidor, a verificação do token e o principal. Acrescentar quatro ferramentas. | Prova em FC1, FC6 |
| Servidor OAuth para clientes de IA | `services/oauth_server.py`, `models/oauth.py`, `services/tenant_ai_client_policy.py` | cortar | Registrar o cliente Gemini. | Prova em FC1, FC6 |
| Tela de clientes de IA | `frontend-next/src/tenant/AiClientsPage.tsx` e correlatos | cortar | Só o nível de acesso de leitura. | FC6 |

### O que a Kirya não tem

Estes itens são escritos do zero e formam a maior parte do trabalho das fases FC3 a FC6:

- Leitura e envio pelo Gmail. O Core não tem código de Gmail.
- Qualquer escrita em Drive, Sheets ou Docs, e o Google Chat. Os conectores Google do Core só leem.
- Avisos por push do Workspace.
- Segurança por linha no PostgreSQL. O Core isola tenants só no código da aplicação.
- Troca de tenant para quem tem dois vínculos.
- Projeto e carteira como escopos de acesso.
- Provedor Gemini e cliente de IA Gemini registrado.
- Camada de fluxo, tarefas, temporizadores, prazos, minuta, painel e escritório virtual.

Os demais conectores do Core (AWS, Azure, GCP, GitHub, GitLab, Asana, Databricks e bancos SQL) alimentam o grafo da ontologia e não são usados aqui.

### Onde termina a reutilização

Criar no Andar 42 os conceitos de caso, etapa de negócio, mesa, prazo, minuta, fila e providência. O grafo corporativo pode representar capacidades e dependências no futuro. Manter os registros jurídicos no domínio e armazenamento do produto.

> **Primeira extração.** Extrair os modelos da plataforma e portar o módulo de criptografia com seus testes. Só então portar login, trilha e cofre, que dependem dos dois. Para cada porte, os testes trazidos precisam passar sem nenhum módulo da Kirya presente.

<a id="p11"></a>

## Agency e Metamorph como precedentes

O Agency oferece um padrão de execução governada. O Metamorph oferece um caminho de integração gradual. Ambos ajudam a reduzir o trabalho do produto independente.

### Kirya Agency · aba21304e340

Em `workflows/procurement.py`, a prova de conceito usa Temporal para ordenar atividades e esperar, com o servidor em modo de desenvolvimento. Uma decisão gravada no PostgreSQL é relida ao retomar. Em `approvals/service.py`, a aprovação fica vinculada ao conteúdo exato, com separação entre quem solicita e quem aprova.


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

**Composição.** O catálogo em `composition/catalog.json` e o validador em `composition/validator.py` tratam de telas de aplicações de dados, não de fluxos. O que se aproveita é o método: catálogo fechado, limites declarados e toda definição tratada como não confiável, mesmo quando o próprio sistema a escreveu. Um editor ou agente pode propor alterações. O servidor aceita apenas combinações conhecidas, testadas e autorizadas.

**MCP.** O Metamorph também expõe um servidor MCP com OAuth 2.1, neste caso com registro dinâmico de clientes. O do Core é a base escolhida, por já ter política de clientes por tenant.

> **Limite da conferência.** A cópia local do Metamorph está 162 revisões atrás da revisão citada. Nela, `identity/` tem apenas contas locais, e `identity/port.py` e `audit/outbox.py` não existem. Confirmar esses dois arquivos na revisão 23e139aa antes de planejar o reuso de identidade e de entrega de auditoria.

<a id="p12"></a>

## Como duplicar sem perder o controle

Começar com repositório, banco, deploy e cadência de versão próprios. Registrar as cópias deliberadas desde o primeiro commit para que a futura integração tenha um caminho verificável.

| Contrato local proposto | Implementação inicial | Possível substituição futura |
| --- | --- | --- |
| `IdentityPort` | Google OIDC, membros e papéis locais. | Adaptador Kirya OIDC, vínculo e revogação sincronizados. |
| `PolicyPort` | Regras locais versionadas e recusa por padrão. | Interseção com decisão do Core e concessões do projeto. |
| `ConnectorPort` | Credenciais separadas e clientes diretos Google. | Roteamento por ferramenta autorizada no catálogo da Kirya. |
| `ModelPort` | Gemini com a chave do tenant, custo e versão por chamada. | Gateway corporativo com política por modelo e tenant. O kirya_gateway já tem chave por tenant, ainda sem Gemini. |
| `TrailSink` | Eventos de negócio e caixa de saída local. | Exportador com esquema aceito e confirmação por lote. |
| `ApprovalStore` | PostgreSQL e sinal ao motor escolhido, seguindo o Agency. | Provedor federado somente com equivalência de identidade, conteúdo e revogação. |

Na primeira entrega, cada contrato é um módulo com uma única implementação e funções simples. Não criar registro de adaptadores, configuração de troca nem classes abstratas antes de existir a segunda implementação. O valor do contrato agora é manter as chamadas à Kirya e ao Google atrás de uma fronteira nomeada.

### Disciplina de manutenção

**Ao copiar.** Criar um inventário com repositório, revisão, caminho, proprietário, motivo, diferenças, testes e condição de remoção. Rever permissões internas de redistribuição, dependências e avisos de terceiros. Evitar copiar segredos, dados, migrações e arquivos de ambiente.

**Ao evoluir.** Designar responsável por mudanças de segurança na origem. Comparar periodicamente os componentes copiados e registrar quais correções foram aplicadas ou descartadas, com justificativa. Uma biblioteca comum passa a valer a pena quando o contrato estabilizar em dois consumidores.

**Ao integrar.** Ativar um adaptador por tenant. Comparar decisões em paralelo sem duplicar efeitos. Para cada troca, provar que há um único responsável por autorizar, gravar e reconciliar cada efeito.

> **Teste de independência.** Instalar a partir de um banco vazio, sem URL ou segredo Kirya. Criar um tenant, conectar uma caixa de teste e completar um caso com auditoria local. Essa execução deve fazer parte da integração contínua.

<a id="p13"></a>

## Stack sugerida no Azure

Manter o núcleo em Python e TypeScript, nas mesmas bibliotecas do Kirya Core, facilita o reuso e a manutenção pela mesma equipe. A aplicação roda no Azure. O e-mail e os arquivos do escritório continuam no Google Workspace, e o modelo generativo é o Gemini.

| Camada | Escolha de partida | Motivo e restrição |
| --- | --- | --- |
| Web | React, TypeScript, Vite e Tailwind, como no Core. React Flow e JSON Forms. | O Core não usa biblioteca de componentes; seguir o mesmo padrão. Tema claro próprio. HTML e SVG para o escritório. |
| Aplicação | FastAPI, Pydantic, SQLAlchemy, Alembic e PostgreSQL, nas versões fixadas pelo Core. | Contratos tipados, transações e migrações. Um repositório, com processos separados de API e de execução. |
| Execução | [LangGraph](https://github.com/langchain-ai/langgraph) · MIT como camada de fluxo, com estado em PostgreSQL. Camada durável definida pela prova. Caixa de saída no PostgreSQL para avisos e eventos. | Traz `langchain-core` como dependência; os modelos continuam sendo chamados pelo Pydantic AI. Sem barramento de mensagens próprio na primeira entrega. O Google Cloud Pub/Sub aparece só como canal de entrega dos avisos do Gmail. |
| IA | [Pydantic AI](https://github.com/pydantic/pydantic-ai) · MIT com modelo Gemini, sob a chave do tenant. | Já usado no Core e no Agency. Começar pela chamada estruturada mais simples. O [Google ADK](https://github.com/google/adk-python) fica fora de P0. |
| Agentes externos | SDK oficial `mcp` em HTTP, com o servidor de autorização portado do Core. | Somente leitura em P0. |
| Arquivos | Drive como acervo do piloto. Azure Blob Storage privado para temporários autorizados. | Referências opacas nos eventos. Vida útil curta para intermediários e proibição de cópia se o contrato exigir. |
| Criptografia | Módulo `core/crypto` portado do Core: AES-256-GCM em envelope versionado, PyJWT, OpenSSL 3.5 ou posterior no interpretador e no driver psycopg 3. | Troca de chaves híbrida em TLS onde a outra ponta oferece. Nenhum uso de criptografia fora do módulo. |
| Operação | OpenTelemetry com Azure Monitor, Azure Key Vault e infraestrutura como código em OpenTofu, como nos módulos do Core. | Métricas e alertas por conexão e serviço. Informações sensíveis ficam fora de logs e atributos de traces. |

### O que a decisão resolve e o que deixa em aberto

A v1.0 listava três leituras da exigência de Google. A decisão de 21/12 fixa a primeira: a restrição vale para o modelo generativo, que será sempre Gemini, com a credencial do cliente.

**Consequência para os dados.** O conteúdo dos casos circula entre duas nuvens. O Andar 42 lê mensagens e anexos do Workspace do escritório, guarda no Azure os registros do caso e as referências, e envia ao Gemini os trechos necessários, sob a conta Google do próprio escritório. O contrato e o registro de tratamento de dados precisam descrever esse percurso.

**Em aberto.** Região do Azure (D-03). Tipo de credencial Gemini, modelos autorizados e região de processamento (D-04). Se a restrição também alcança serviços de leitura de documentos fora do Google, o que excluiria uma etapa de OCR no Azure (D-16).

<a id="byok-byoa"></a>

## Gemini com chave do cliente e agentes externos

Dois requisitos valem desde a primeira entrega e devem reusar código da Kirya. Nenhum dos dois está pronto para Gemini na Kirya hoje. Esta seção separa o que existe do que falta.

| Requisito | O que o Kirya Core já tem | O que falta para o Andar 42 |
| --- | --- | --- |
| BYOK | Protocolo de provedor, resolução por tenant com cache, cofre de segredos (arquivo cifrado local ou Azure Key Vault) e contagem de uso por tenant e recurso. Provedores: Azure OpenAI, OpenAI, Anthropic e compatível com OpenAI. | Provedor Gemini. Tela de cadastro e teste da chave. Regra de falha fechada sem chave do tenant. |
| BYOA | Servidor MCP em HTTP (*streamable HTTP*), servidor de autorização OAuth 2.1 próprio com PKCE, clientes pré-registrados, política de clientes por tenant e identidade resolvida no servidor a cada chamada. Clientes registrados: Claude, ChatGPT, Cursor e outros. | Registro do cliente Gemini do escritório. As quatro ferramentas de consulta do Andar 42. Filtro por carteira. |

### BYOK · chave do tenant

Cada tenant cadastra sua credencial Gemini. Todas as chamadas de modelo de seus projetos usam essa credencial. O custo de tokens vai para a conta Google do cliente, e o conteúdo é processado sob o contrato do cliente com o Google.

**Provedor Gemini.** Escrever o provedor sobre o modelo Google do Pydantic AI, que aceita saída estruturada e PDF como entrada. O atalho de apontar o provedor compatível com OpenAI do Core para o endpoint de compatibilidade do Google não foi testado no Core e serve, no máximo, para a prova técnica.

**Tipo de credencial.** Há dois caminhos, e a escolha é do cliente (D-04). Uma chave da Gemini API é mais simples de cadastrar. Uma conta de serviço no Vertex AI, em projeto Google Cloud do cliente, permite escolher a região e usar os termos empresariais. O cofre guarda as duas formas como segredo.

**Regras de operação.**
- Em produção, uma chamada sem chave do tenant falha e a tarefa segue pelo caminho manual. Não há chave da Kognita como reserva.
- Tenants sintéticos e de homologação usam uma chave de teste da Kognita, sem dados reais.
- A conexão é testada no cadastro. O painel de saúde mostra a última chamada bem-sucedida e distingue chave inválida, cota esgotada e modelo indisponível.
- A chave nunca aparece em logs nem em respostas da API. Trocar a chave não exige reiniciar o serviço.
- Tokens e custo estimado continuam medidos por chamada e por caso, mesmo com a conta paga pelo cliente, para a visão de custo do sócio.

### BYOA · agente do cliente

A pessoa pergunta ao assistente de IA que já usa, e ele consulta o Andar 42 por MCP sob a identidade dela. Em P0, o canal só lê.

**Ferramentas de P0.** `list_workflows`, `get_run_status`, `list_my_tasks` e `explain_execution`. As respostas trazem tarefa, etapa, vencimento, instante de atualização e link protegido. Não trazem corpo de mensagem, texto de minuta nem conteúdo de anexo, porque tudo o que a ferramenta devolve passa a ser processado pelo provedor do assistente.

**Cliente Gemini.** O Gemini Enterprise aceita servidores MCP personalizados com OAuth 2.0 configurado manualmente pelo administrador e somente no transporte *streamable HTTP*. As duas condições coincidem com o servidor do Core, que usa esse transporte e clientes pré-registrados. A documentação consultada cobre o Gemini Enterprise; o Gemini CLI também conecta servidores MCP. Confirmar qual cliente o escritório usa e se ele aceita servidores MCP personalizados (D-05), e incluir a conexão nas provas técnicas.

**Regras de operação.**
- As ferramentas chamam o mesmo serviço de autorização da interface web, com o mesmo filtro por carteira.
- Nenhuma ferramenta aprova, envia ou altera. Iniciar um fluxo por conversa fica para P1, como intenção sujeita a revisão.
- A política do tenant lista os clientes permitidos. No escritório, somente o cliente Gemini aprovado. O administrador pode desligar o canal.
- Cada chamada entra na trilha com pessoa, cliente, ferramenta e instante.

> **Independência.** O reuso é de código, com inventário de cópia como descrito em [Como duplicar sem perder o controle](#p12). O Andar 42 não chama um serviço Kirya em execução para resolver chave ou autorizar um agente. Se a intenção for depender do serviço da Kirya, a arquitetura de identidade e de implantação muda (D-01).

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
  n6["Motor e workers"]
  n7["Revisão e aprovações"]
  n8["Adaptadores de efeitos"]
  n9["Gemini do tenant e documentos"]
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
| Inteligência | Ler fontes liberadas, extrair campos e compor propostas verificáveis com a chave do tenant e custo registrado. | Fato sem evidência, conteúdo malicioso, modelo indisponível, chave inválida ou cota esgotada. |
| Integrações | Executar operações permitidas e anexar recibos. Cada conector expõe capacidades individuais. | Credencial expirada, limite do provedor ou resposta ambígua. |
| Projeções | Atualizar painel, escritório, auditoria e métricas a partir dos mesmos eventos. | Dados atrasados ou divergentes e vazamento entre projetos. |

<a id="p15"></a>

## Modelo de dados e autoridade

O banco transacional registra as decisões do negócio. O motor preserva o progresso da execução. Uma tarefa decidida no banco continua decidida mesmo quando o sinal de retomada ainda está na fila.

| Agregado | Dados principais | Invariante |
| --- | --- | --- |
| Tenant e vínculo | Organização, identidade externa, grupo, papel de acesso, validade e escopo por carteira. Referência à credencial de modelo e clientes de IA permitidos. | Combinar emissor e identificador do usuário. Não vincular por e-mail isolado. |
| Projeto e versão | Modelo instalado, ambiente, configuração, mapas de campos, política e versão publicada. | Toda execução aponta para versões fixas do grafo e da configuração. |
| Carteira e parte | Carteira com cliente do escritório, restrições de sigilo e de uso de IA. Parte com identificadores e nomes normalizados. | Todo caso pertence a uma carteira. O acesso a um caso exige acesso à carteira. |
| Caso e demanda | ID interno, referência externa, tipo, estado, partes, responsável e revisão. Demandas abertas e encerradas do caso. | Uma referência de cliente pode ser repetida em outro tenant. |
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

## Topologia de referência no Azure

A aplicação roda no Azure. O Google aparece em três lugares: no Workspace do escritório, onde estão a caixa, as planilhas e as pastas; no Gemini, chamado com a chave do tenant; e em um projeto Google Cloud pequeno, usado só para o tópico Pub/Sub que entrega os avisos do Gmail. Os ambientes de desenvolvimento, homologação e produção usam grupos de recursos, credenciais e dados separados.


```mermaid
flowchart TD
  n0["Web e OIDC Google"]
  n1["Agente do cliente • MCP"]
  n2["API • Azure App Service"]
  n3["Entrada de eventos • webhooks"]
  n10["Google Cloud Pub/Sub • avisos do Gmail"]
  n4["PostgreSQL • domínio"]
  n5["Caixa de saída e sinais"]
  n6["Motor e workers"]
  n7["Google Workspace do escritório"]
  n8["Gemini • chave do tenant"]
  n9["Azure Key Vault"]
  n0 --> n2
  n1 --> n2
  n2 --> n4
  n3 --> n4
  n7 -->|"aviso do Gmail"|n10
  n10 -->|"push autenticado"|n3
  n7 -->|"aviso do Drive"|n3
  n4 --> n5
  n5 --> n6
  n6 -->|"efeitos"|n7
  n6 --> n8
  n6 --> n9
  n6 -->|"dados"|n4
```

*O desenho indica dependências. A API permanece disponível sem uma sessão de navegador aberta.*

### Implantação de referência

**Borda e entrada.** Frontend e API rodam em um Web App do Azure App Service, com HTTPS e autenticação OIDC com Google. Decidido em 21/12. O Kirya Core já roda assim, o fluxo de implantação portado publica ali, e o serviço já recebe a troca de chaves pós-quântica. O servidor MCP é montado na mesma API.

**Entrada de eventos.** O Workspace avisa o Andar 42 quando algo muda, como descrito em [Eventos e avisos no Google Workspace](#eventos-workspace). A API expõe dois endereços HTTPS de recebimento: um para o Pub/Sub, que entrega os avisos do Gmail com token assinado pelo Google, e um para os canais do Drive. O recebedor valida a origem, grava o aviso e responde de imediato. O processamento acontece depois, em um worker. Uma conciliação periódica cobre avisos atrasados ou perdidos.

**Execução.** Os grafos LangGraph rodam em workers do produto, fora do processo que atende o navegador. O recebedor de avisos precisa responder ao Pub/Sub em segundos e ao Google Chat em até 30 segundos; leitura de PDF e chamadas ao Gemini não podem disputar esse processo. Se for preciso Temporal, comparar AKS com o Temporal Cloud no Azure antes de contratar. Em qualquer caso, evitar conteúdo de mensagens e anexos no estado das execuções e usar referências autorizadas para buscar o original sob demanda.

**Workers e temporizadores.** Decidido em 21/12.

- **Onde roda.** Um segundo Web App no mesmo plano do App Service, com a mesma imagem e o comando de worker. Não tem endereço público. Precisa da opção Always On ligada, senão o App Service o suspende por falta de requisições, e de um endereço de saúde simples, que a plataforma usa para reiniciá-lo. O plano é compartilhado, então a máquina é a mesma do Web App principal; o que se separa é reinício, log e número de cópias. Se a carga pedir, o worker muda para um plano próprio sem alterar código.
- **Onde fica o temporizador.** Em uma tabela do PostgreSQL, com vencimento, finalidade, execução e tenant, gravada na mesma transação do estado do fluxo. O worker consulta os vencidos a cada 30 segundos e reserva cada linha antes de agir, de modo que duas cópias não disparam o mesmo temporizador. Precisão de minuto basta para prazo, alerta e escalonamento.
- **Tarefas periódicas.** Renovar os canais do Gmail e do Drive e reconciliar a caixa usam a mesma tabela: ao concluir, a tarefa grava o próprio vencimento seguinte. Não há um segundo agendador.
- **O que vem da Kirya.** A fila durável do Core, com reserva de linha, prazo de reserva, batimento, limite de tentativas e recuperação de passos órfãos. Na Kirya ela roda dentro do contêiner da API. Falta a ela o horário de vencimento, que é o acréscimo.
- **Quem vigia.** Um temporizador que não dispara não gera erro; o prazo apenas passa. Por isso o Azure Monitor alerta a Kognita em três casos: batimento do worker parado, temporizador vencido há mais de alguns minutos e canal do Workspace perto de expirar sem renovação. O painel de saúde mostra os mesmos sinais ao escritório.

Serviços dedicados do Azure foram considerados para essa função:

| Serviço | O que faria | Posição |
| --- | --- | --- |
| Azure Monitor e Application Insights | Alertar quando o worker para ou um temporizador atrasa. | Usar desde o início. |
| Azure Service Bus, mensagens agendadas | Entregar o despertar na hora marcada. | Não em P0. A mensagem agendada não é consultável pelo painel, cancelar ou remarcar exige guardar um número por mensagem, e a gravação deixa de ser atômica com o estado do fluxo. Pode entrar depois só como entrega mais rápida, com a tabela como registro. |
| Azure Functions, gatilho de tempo | Rodar as tarefas periódicas. | Não. Seria um segundo ambiente de execução, com uma versão do OpenSSL que o produto não controla, o que contraria a regra pós-quântica. |
| Durable Task Scheduler | Temporizadores duráveis dentro de orquestrações. | Reserva. É um motor de orquestração, e ficaria ao lado do LangGraph. Volta à mesa se a prova da camada durável falhar, junto com o Temporal. |

**Persistência.** Azure Database for PostgreSQL para os dados transacionais, com acesso privado. O estado das execuções fica em esquema e credenciais separados dos dados de domínio.

**Segredos e operação.** Chaves Gemini, credenciais do Workspace e segredos da aplicação ficam no Azure Key Vault, com identidade gerenciada. O domínio armazena apenas a referência. Tarefas agendadas renovam conexões e executam a reconciliação. Definir região e retenção para cada serviço, inclusive logs e cópias de segurança.

> **Custo fixo.** No volume de um piloto, o custo fixo de infraestrutura pesa mais que o variável. Levantar o valor mensal de cada opção de motor e de hospedagem antes de fechar a mensalidade, como pede [Produtividade e preço do primeiro caso](#p40).

<a id="p18"></a>

## Isolamento, sigilo e ciclo de vida

O escritório é o tenant. Empresas atendidas pelo escritório são carteiras ou partes dentro dele. Uma barreira de acesso adicional protege casos restritos, inclusive entre colegas da mesma organização.

| Superfície | Controle de partida | Prova de isolamento |
| --- | --- | --- |
| Identidade | Resolver o vínculo no servidor. Troca de tenant gera novo contexto. Separar acesso administrativo e leitura jurídica. | Usuário com dois vínculos troca de tenant. Histórico e respostas antigas saem do cache. |
| PostgreSQL | Chaves compostas com tenant, políticas RLS, papel da aplicação sem propriedade nem BYPASSRLS. Definir contexto por transação. | Reutilizar conexão do pool de A em B. Consulta sem escopo falha fechada. Relação cruzada é rejeitada. |
| Filas e motor | Validar evento e projeto no consumo. Restringir console, histórico e filas a operadores autorizados. | Um evento com referência incompatível vai para quarentena sem consulta ao Drive. |
| Documentos | Verificar permissão no aplicativo e no provedor. Links de curta duração quando aplicável. Pastas com herança revisada. | Usuário removido não recupera o arquivo por URL antiga ou busca. |
| IA e busca | Chamar o modelo com a chave do tenant. Separar contexto, cache e índices por tenant e projeto. Checar carteira antes de compor entrada para o modelo. | A recuperação para B nunca inclui amostra de A, e uma chamada de B nunca usa a chave de A. Testar homônimos e pedidos injetados no PDF. |
| Agentes externos | Token emitido para uma pessoa, um tenant e um cliente permitido. Mesma autorização da interface web. Respostas sem conteúdo de documentos. | Pessoa sem acesso à carteira não vê tarefa, contagem nem existência do caso pelo assistente. |
| Suporte e métricas | Acesso temporário justificado e registrado. Logs técnicos sem partes, textos, tokens ou arquivos. | Busca em logs e exportações não revela conteúdo do caso nem contagens de terceiros. |

### Da contratação à saída

Mapear finalidade, base aplicável, responsabilidades de tratamento, suboperadores, retenção e eventual transferência de dados com o escritório. Descrever o percurso entre nuvens: registros no Azure, acervo no Workspace do escritório e processamento pelo Gemini na conta Google do próprio escritório. Com BYOK, o processamento pelo Gemini ocorre sob o contrato do cliente com o Google; confirmar com o jurídico o enquadramento de cada parte. Registrar restrições de sigilo e de uso de IA por carteira, inclusive carteiras em que nenhum documento pode ser enviado ao modelo. Validar os controles com responsáveis jurídico e de segurança antes de inserir casos reais.

Na saída, suspender ingestão e efeitos, concluir ou transferir pendências, exportar histórico autorizado, revogar chaves, apagar a credencial Gemini do cofre e documentar descarte. Tratar retenções obrigatórias e cópias de segurança em plano aprovado. O produto não deve apagar automaticamente o acervo do cliente no Drive.

<a id="pqc"></a>

## Criptografia pós-quântica desde o início

Um escritório de advocacia guarda documentos cujo sigilo precisa durar décadas. O tráfego gravado hoje pode ser decifrado quando existirem computadores quânticos capazes, o que se chama de colher agora e decifrar depois. Por isso o Andar 42 nasce com a postura pós-quântica que a Kirya concluiu em 14/12/2026, em vez de migrar para ela mais tarde. Um produto novo não tem formatos antigos a preservar, o que torna essa escolha barata agora e cara depois.

### O que muda e o que já é seguro

| Uso | Diante de um computador quântico | O que o Andar 42 faz |
| --- | --- | --- |
| Troca de chaves em TLS | Vulnerável, e o risco é de hoje: o tráfego pode ser gravado. | TLS 1.3 com troca de chaves híbrida `X25519MLKEM768` em todo enlace em que a outra ponta a oferece. Cada enlace é medido e registrado. |
| Cifra de dados guardados | AES-256 resiste. | Envelope versionado em AES-256-GCM para todo campo cifrado. Nada em AES-128. |
| Resumos e códigos de autenticação | SHA-256 e HMAC resistem. | Mantidos. |
| Senhas | bcrypt resiste. | Mantido, como a Kirya decidiu. |
| Assinaturas próprias | Falsificáveis no futuro, se forem de chave pública clássica. | O Andar 42 não emite assinatura de chave pública em P0: a sessão usa código simétrico e os tokens de agentes são opacos. Se surgir uma, como a exportação assinada de uma trilha, ela nasce híbrida, com Ed25519 e ML-DSA-65, e as duas precisam conferir. |
| Assinaturas de terceiros | Falsificáveis no futuro. Fora do nosso controle. | Tokens de identidade do Google, credencial da conta de serviço e certificados TLS continuam clássicos. A lista de algoritmos aceitos fica em um só lugar, para acolher os novos quando os provedores mudarem. |

### Regras desde o primeiro commit

Derivadas das regras que a Kirya adotou. O arquivo do guia de origem, `CRYPTOGRAPHY-PQC.md`, não foi localizado nas pastas consultadas; as regras abaixo foram lidas do roadmap concluído e do código do Core.

1. **Um módulo.** Só `core/crypto` chama bibliotecas de criptografia. Um teste falha quando outro módulo as importa.
2. **Algoritmos em um lugar.** Versões, algoritmos e tamanhos ficam em um único arquivo de configuração do módulo.
3. **Envelope versionado.** Todo valor cifrado guarda versão e identificador da chave. A leitura aceita todas as versões listadas e a escrita usa a atual, de modo que trocar de algoritmo nunca exige parada.
4. **Chave por finalidade e por tenant.** A chave de dados é derivada para uma finalidade, e os dados autenticados incluem sempre o tenant. Um valor copiado para outra linha, outra finalidade ou outro tenant não decifra. A Kirya adotou a forma restrita dessa regra por causa de registros antigos; o Andar 42 adota a forma completa.
5. **Chaves simétricas de 256 bits** e comprimento mínimo de segredos verificado na partida.
6. **Bibliotecas mantidas.** PyJWT com algoritmos sempre nomeados. Sem `python-jose`, sem Fernet, sem SHA-1.
7. **Tokens opacos guardados como resumo** e comparados em tempo constante.
8. **Nada secreto no armazenamento do navegador.**
9. **Pilha TLS verificada na construção da imagem.** A construção falha se o interpretador ou o driver do banco ligarem uma versão do OpenSSL anterior à 3.5.
10. **Inventário criptográfico** atualizado no mesmo commit de qualquer mudança que toque criptografia.

### Enlaces a medir

A troca híbrida depende das duas pontas. A tabela registra o que se sabe em 21/12/2026; a coluna de ação é o que as fases FC0 e FC1 fazem.

| Enlace | Quem atende | O que se sabe | Ação |
| --- | --- | --- | --- |
| Navegador e agente de IA para o Andar 42 | Azure | O App Service, onde a aplicação roda, está recebendo a troca híbrida desde novembro de 2026, sem ação do cliente. | Medir no Web App. |
| Andar 42 para o Google: Gmail, Drive, Sheets, Docs, Chat, Gemini, Pub/Sub | Google | Medido em 21/12/2026, de uma máquina de desenvolvimento: os nove endereços do Google que o produto chama negociaram `X25519MLKEM768`. | Repetir a medição a partir do Azure. |
| Google para o Andar 42: push do Pub/Sub, canais do Drive, cliques do Chat | Azure, com o Google como cliente | Desconhecido se o cliente do Google oferece a troca híbrida. | Medir nas provas de aviso. |
| Andar 42 para o PostgreSQL | Azure Database for PostgreSQL | O driver psycopg 3 traz OpenSSL 3.5. Não há confirmação pública de que o servidor negocie a troca híbrida. O enlace fica em rede privada. | Exigir verificação completa do certificado. Registrar a resposta da Microsoft. |
| Andar 42 para o Key Vault | Azure | Não medido. | Medir com a sonda. |

### O que vem pronto da Kirya

O módulo `core/crypto` do Core, com envelope, resolução de chaves pelo cofre, JWT, tokens, senhas e política de TLS do banco, tem cerca de 750 linhas e testes próprios. É portado como está, sem o arquivo que lê formatos antigos. Vêm junto o teste de fronteira, a verificação da pilha TLS e o relatório de modos de conexão ao banco. O ambiente de desenvolvimento da Kirya liga OpenSSL 3.0, sem ML-KEM; o ambiente `andar42` já nasce com OpenSSL 3.5 ou posterior, para que desenvolvimento e produção se comportem igual.

### Limites

- O produto não fica "à prova de quântico". Fica sem nenhuma criptografia clássica de chave pública sob seu controle e com a troca híbrida ligada onde a outra ponta permite. Os enlaces que continuarem clássicos são listados no inventário (D-21).
- O acervo continua no Google Workspace do escritório, sob a criptografia do Google.
- O Azure Key Vault não oferece chaves ML-KEM nem ML-DSA. O desenho não depende delas: as chaves mestras são segredos simétricos de 256 bits guardados no cofre.

> **Na proposta.** Declarar a postura com precisão: quais enlaces foram medidos com troca híbrida, quais dependem de terceiros e em que data foram medidos. Uma afirmação genérica de segurança quântica não se sustenta em uma diligência de segurança.

<a id="p19"></a>

## Operação, custos e recuperação

Um painel de saúde deve mostrar a última mensagem conciliada, a idade da pendência mais antiga, a validade das integrações e quem responde quando o fluxo para.

| Sinal | Condição inicial de teste | Ação e responsável |
| --- | --- | --- |
| Ingestão | Conciliação da caixa atrasada, canal de aviso próximo de expirar ou período sem avisos acima do normal. | TI renova a inscrição, compara o cursor e avisa a operação se houver lacuna. |
| Fila e prazos | Tarefa crítica sem responsável ou alerta sem confirmação no limite acordado. | Coordenação aciona substituto e registra ciência. Manter rotina manual de contingência. |
| Execução | Tentativas acima do limite ou ação sem recibo. | Engenharia separa falha transitória de resultado desconhecido. Conciliar antes de repetir. |
| Disponibilidade | Meta inicial de 99,5% no mês para consulta e decisão. Medir dependências separadamente. | Exibir estado degradado. Acionar plano de continuidade se consulta de prazo ficar indisponível. |
| Recuperação | Hipótese de RPO de 15 min e RTO de 4 h. Medir em restauração isolada. | Recuperar domínio e motor, comparar eventos e recibos antes de habilitar saída. Revisar metas com o cliente. |
| Custo | Tokens e páginas processadas, pagos pelo cliente em sua conta Google e medidos pelo produto. Armazenamento, minutos de worker e suporte por projeto, pagos pela Kognita. | Limitar concorrência e orçamento por tenant. Avisar o cliente antes de a cota Gemini acabar. Preservar entrada e controle manual se a chave falhar. |

### Ensaio obrigatório antes do primeiro envio

Simular indisponibilidade do modelo, chave Gemini revogada, expiração de OAuth e perda do worker após envio. O sistema precisa deixar o caso na fila, tornar o impedimento visível e permitir ao gestor registrar uma execução manual comprovada. Retomar por etapa, sem repetir efeitos já conciliados.

### Dimensionamento inicial

Estimar a taxa de pico em mensagens por minuto e multiplicar pela duração média em minutos de cada atividade para obter a concorrência média naquele pico. Exemplo sintético de 3 mensagens por minuto no pico da manhã e 20 segundos de extração dá uma extração simultânea em média. Um escritório cabe em um worker. O dimensionamento passa a importar no reprocessamento de uma caixa inteira e na soma de vários tenants. Testar com folga, filas por tenant e as cotas reais da chave Gemini de cada cliente. O volume do escritório é o item D-09.

> **Regra de implantação.** Migrar banco por expansão e posterior remoção dos campos antigos. Manter workers compatíveis com versões em andamento. Um retorno de versão suspende novas entradas afetadas e preserva os casos já iniciados.

<a id="p20"></a>

## Painel para organizar o dia

Uma coordenação deve conseguir responder em poucos segundos o que está em risco, quem precisa agir e onde está a evidência. O painel é a entrada padrão para gestão de volume e revisão em lote.

![Esboço do painel: quatro indicadores, a fila do dia e o detalhe do caso OF-042 com o trecho do ofício e a ação de abrir revisão](images/andar42-painel-esboco-v1.png)

*Esboço conceitual da v1.0, com dados fictícios.*

### Comportamento da tela

**Cabeçalho.** Organização e projeto, busca, intervalo, carteira, responsável, status e troca Painel / Escritório. Cada filtro afeta métricas, fila e mesas. Contagens de casos e de tarefas têm rótulos distintos. Exibir hora de atualização.

**Fila.** Ordenar por risco, prazo e tempo em espera. Destacar tarefas sem dono. Permitir lista, quadro por etapa e histórico. Ações em lote ficam restritas a operações reversíveis, como atribuir responsável. Cada aprovação externa abre revisão individual.

**Caso aberto.** Mostrar origem, documento na página relevante, trecho de evidência, proposta editável e diferenças entre versões. A linha do tempo separa sugestão, aprovação, envio e confirmação. O painel lateral é o mesmo acessado pelo escritório.

> **Exemplo ilustrado.** Em OF-042, a data vem sem ano e fuso. A ação oferecida é abrir a revisão. A plataforma só ativa um prazo após completar os dados e obter a validação prevista.

<a id="p21"></a>

## Escritório virtual para acompanhar o fluxo

Uma versão clara e amigável do escritório usa mesas e personagens para mostrar quem trabalha, onde há espera e qual intervenção destrava um caso. A cena ilustra funções da operação. O escritório virtual está em P0: é o que diferencia o produto em uma demonstração e dá nome a ele.

![Esboço do escritório virtual: seis mesas com o estado de cada função, a mesa da controladoria destacada e a barra com a tarefa de validar o prazo de OF-042](images/andar42-escritorio-esboco-v1.png)

*Esboço conceitual da v1.0, com dados fictícios.*

### Escopo em P0

| Em P0 | Em P1 |
| --- | --- |
| Cena fixa por modelo, em SVG e HTML, com as seis mesas do modelo de ofícios. | Editor de layout e mesas criadas pelo cliente. |
| Estado e contador de cada mesa lidos da mesma projeção do painel. | Cena em PixiJS, se o desempenho medido pedir. |
| Selecionar mesa e tarefa, abrir o mesmo painel de detalhe e agir. | Personagens e arte por tenant. |
| Animação curta de passagem entre duas mesas, com opção de reduzir movimento. | Histórico animado de um caso. |
| Lista de funções com os mesmos contadores em tela pequena e para leitor de tela. | |

O escritório não tem estado nem regras próprios. Tudo o que ele mostra vem da projeção compartilhada, e toda ação passa pelo mesmo componente de revisão do painel. Essa restrição mantém o custo de P0 em uma cena e seus estados visuais.

### O que o usuário faz

**Selecionar uma mesa** abre as tarefas daquela função. Selecionar uma tarefa abre o mesmo detalhe do painel. Em OF-042, a mesa destacada corresponde à única validação de prazo. O comando de revisão leva à fonte original.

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

O fluxo de ofícios já nasce como uma definição tipada, que um único compilador transforma em um grafo LangGraph. É essa escolha que permite generalizar depois sem reescrever o primeiro projeto. Para não encarecer a primeira entrega, P0 traz a definição, a validação, a simulação e a visualização. Arrastar blocos e ligar saídas na tela fica para P1. O sistema salva separadamente o layout e a definição executável. Mover uma mesa ou um nó não altera a regra do processo.


```mermaid
flowchart TD
  n0["Definição em arquivo • P0<br/>Editor visual • P1"]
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

### A primeira versão do mecanismo

| Peça | Em P0 | Em P1 |
| --- | --- | --- |
| Definição | Arquivo YAML por fluxo, com esquema publicado, versionado junto do modelo. | A mesma definição, gerada também pelo editor. |
| Catálogo | Somente os tipos de nó que o fluxo de ofícios usa. | Novos tipos quando um segundo modelo precisar. |
| Validação | No servidor, com as regras de publicação abaixo. | Igual. |
| Execução | Um compilador genérico da definição para um grafo LangGraph, um grafo por versão publicada. | Igual. |
| Simulação | Percurso, regras e chamadas previstas, sem efeitos. | Comparação entre versões. |
| Visualização | Grafo somente de leitura, com o percurso de um caso ou de uma simulação em destaque. | Edição por arrastar, painel de propriedades e diferenças lado a lado. |
| Quem altera | Equipe de implantação, com revisão e publicação controlada. | Analista do cliente deriva um modelo e solicita publicação. |

**Saída para o que o catálogo não expressa.** Um nó do tipo passo nativo chama uma função Python registrada e testada, com entradas e saídas tipadas. Ele evita inflar a linguagem para cobrir um caso único. Quando o mesmo passo nativo aparecer em um terceiro fluxo, ele vira tipo do catálogo.

### O que o editor de P1 precisa oferecer

**À esquerda**, catálogo filtrado por capacidade instalada. **No centro**, grafo com início, fim, caminhos de exceção e destaque do percurso simulado. **À direita**, entradas, saídas, formulário, função responsável, ferramenta, alçada, timeout e política de falha. **Na base**, resultados dos testes e diferenças para a versão publicada. A visualização de P0 já usa o centro e a base dessa tela.

### Validações de publicação

Rejeitar referência inexistente, saída incompatível com a entrada, nó inalcançável, condição sem alternativa, repetição sem limite e espera sem responsável ou escalonamento. Verificar se cada caminho até um efeito protegido exige a decisão correta. A autorização do servidor continua obrigatória em tempo de execução.

Alterações de política exigem alçada própria, em P0 e em P1.

> **Evolução.** Uma correção gera nova versão para novas entradas. Migrar casos em andamento exige mapa de estados, teste sobre uma cópia sintética, autorização e registro do ponto de retorno.

<a id="p24"></a>

## Catálogo mínimo de componentes

Cada bloco descreve entradas, saídas, tipo de executor, capacidade exigida, dados permitidos, tempo máximo e política de repetição. Uma função visível como mesa pode executar vários desses blocos. A tabela lista as famílias previstas; em P0 entram as que o fluxo de ofícios usa, mais o passo nativo.

| Família | Entrada | Saída | Se falhar |
| --- | --- | --- | --- |
| Gatilho | Mensagem, mudança de linha, formulário ou horário. | Evento normalizado com origem e chave única. | Quarentena ou nova leitura. |
| Busca e vínculo | Referência, carteira e dados de identificação. | Caso único, novo ou ambíguo. | Triagem humana. |
| Transformação | Dados tipados e mapa de campos. | Valores normalizados com erros por campo. | Correção na origem. |
| Decisão | Estado e regra versionada. | Uma rota permitida e motivo. | Rota de exceção. |
| Extração por IA | Documento autorizado, esquema e chave do tenant. | Candidatos com página e trecho, ou ausência. | Revisão manual. |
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

**Avaliação contínua.** Medir acerto de vínculo, omissão de prazos, falsos positivos, cobertura de evidência e correções humanas por tipo de documento. Revisar falsos negativos separadamente. Tornar o caminho manual disponível se a qualidade cair, a chave do tenant falhar ou a cota acabar.

<a id="p26"></a>

## Acoplamento gradual à Kirya

O cliente pode operar apenas com o Andar 42. A chave de modelo do tenant e a consulta por agentes externos já estão na fase local, com código vindo da Kirya, como descrito em [Gemini com chave do cliente e agentes externos](#byok-byoa). Quando a empresa também adotar a Kirya, a integração deve acrescentar identidade, governança e descoberta sem exigir migração imediata de casos. As fases 1 a 4 são direção de produto e não entram na estimativa do piloto.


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
| 0 · Local | Identidade Google, política, conectores, notificações e trilha locais. Chave Gemini do tenant e MCP de consulta. | Completar um fluxo com Kirya indisponível e integração desligada. |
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
| Função operacional | Controladoria valida prazos e recebe tarefas de um fluxo. | Pessoa atribuída, substituição, fila e desempenho por caso. |
| Capacidade | Enviar exige conexão, concessão e aprovação vigente. | Segredos, destinatários, minuta e comprovante. |
| Execução | Referência opaca, resumo autorizado e link com checagem de acesso. | Histórico granular, peças, anexos, documentos e mensagens. |

### BYOA · primeira versão somente para leitura

O canal está em P0 e seu desenho está em [Gemini com chave do cliente e agentes externos](#byok-byoa). Um advogado pergunta “Quais recomendações aguardam minha revisão hoje?”. O servidor identifica usuário, tenant e carteiras, limita os resultados e retorna tarefa, etapa, vencimento, instante de atualização e link protegido. Se o cliente de IA não estiver na lista permitida do tenant, o canal recusa a conexão.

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
| E-mail de saída gera uma providência. | Detectar envio confirmado, correlacionar ao caso e criar tarefa uma vez. | Nome da ferramenta anotada, aparentemente “Trix”, operação e destino (D-12). |
| Migração com padrão e timeline. Outros casos com memorando interno. | Subfluxos separados de transferência e abertura por formulário. | Destino exato, conteúdo, aceite do recebedor e casos elegíveis. |
| Revisão do fluxo de tarefas, faturamento e Legal One. | Oficina de processos, revisão de treinamento e levantamento de interfaces. | Plano contratado, fonte de tarefas e regra de cobrança. |

> **O que ainda não se sabe.** Não há transcrição integral de áudio entre os materiais recuperados. A grafia de alguns termos é incerta. Não usar as leituras prováveis como nomes de sistemas configurados nem assumir contratação de API.

<a id="p29"></a>

## Como criar o projeto no Andar 42

Uma pessoa de implantação cria o tenant do escritório e instala o modelo “Ofícios e controladoria”. O resultado é um projeto próprio, pronto para simulação antes de receber dados reais.

| Passo | Configuração no produto | Resultado verificável |
| --- | --- | --- |
| 1 · Organização | Cadastrar escritório, administrador, região, fuso e exigência de autenticação. Definir ambientes. | Tenant de homologação com acesso restrito e sem credenciais reais. |
| 2 · Projeto | Selecionar Novo projeto, Jurídico, Ofícios e controladoria v1. Definir carteira piloto e responsável. | Fluxo em rascunho, oito funções de P0, seis mesas, filas e painel de saúde. |
| 3 · Pessoas | Convidar controladoria, advogados e apoio. Atribuir papéis de acesso por carteira. Nomear titular e substituto por função. | Matriz de permissões testável com contas sintéticas. |
| 4 · Conexões | Vincular caixa, planilhas, pasta raiz, templates e canal de aviso. Cadastrar a chave Gemini do escritório e o cliente de IA permitido. Verificar leitura e escrita separadamente. | Capacidades essenciais disponíveis, chave testada com um documento sintético. Envio externo continua desligado. |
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
  model: gemini_do_escritorio
  ai_clients: [gemini_aprovado]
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
| Gemini | Referência à credencial do escritório no cofre, modelo autorizado e região. | O escritório é dono da chave e da conta de cobrança. O produto só guarda a referência. |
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
  classDef regra fill:#DFE9F7,stroke:#153951,color:#153951
  classDef ia fill:#EBE3FA,stroke:#513E76,color:#513E76
  classDef pessoa fill:#FFF1D9,stroke:#704821,color:#704821
  classDef feito fill:#E3F3EC,stroke:#146756,color:#146756
  classDef bloqueio fill:#FFDCD5,stroke:#8C302C,color:#8C302C
  class n0,n1,n4,n8 regra
  class n3 ia
  class n5,n6 pessoa
  class n2,n9 feito
  class n7 bloqueio
```

*Azul indica regra ou integração. Violeta indica IA. Âmbar indica decisão humana. Verde indica avanço confirmado. Vinho indica bloqueio.*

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

As funções abaixo traduzem o fluxo para a equipe. Oito estão em P0 e duas em P1. Seis têm mesa no escritório virtual, como no esboço. As duas funções automáticas de P0 não têm mesa: o trabalho delas aparece na linha do tempo do caso e nos contadores das outras mesas. Vários blocos podem compartilhar o mesmo worker, e uma mesma pessoa pode exercer funções diferentes conforme seu papel de acesso.

| Função | Fase · mesa | Executor | Responsabilidade | Entrega |
| --- | --- | --- | --- | --- |
| Recepção | P0 · mesa | IA e regras | Ler entrada, identificar possíveis referências e detectar repetição. | Entrada única ou triagem. |
| Cadastro | P0 · mesa | IA, regras e pessoa | Propor partes, buscar conflitos e confirmar liberação. | Caso aberto ou bloqueio. |
| Coordenação do fluxo | P0 · sem mesa | Motor | Cruzar evento com estado e versão. Aguardar respostas e encaminhar tarefas. | Próximo passo permitido. |
| Arquivo | P0 · mesa | Regras | Guardar mensagem, anexos, revisões e links. Reconciliar pasta e planilha. | Acervo e linha do tempo. |
| Controladoria | P0 · mesa | IA, regras e pessoa | Sugerir datas, validar tipo, registrar marcos e acompanhar alertas. | Três prazos rastreáveis. |
| Gestão de tarefas | P0 · sem mesa | Regras | Distribuir providências, detectar ausência e escalar atraso. | Responsável e substituto. |
| Assistência jurídica | P0 · mesa | IA e pessoa | Montar recomendação, carta, memorando ou minuta a partir de modelos e fontes. | Versão revisável. |
| Secretaria | P0 · mesa | IA, regras e pessoa | Preparar envio, conferir autorização e vincular o retorno. | Comprovante ou dúvida. |
| Transferência | P1 · mesa | IA e pessoa | Resumir história e conferir documentos, destino e autorização. | Pacote conferido e aceite. |
| Financeiro | P1 · mesa | Regra e pessoa | Relacionar providências com contrato e submeter exceções. | Item para conferência. |

### Alçadas propostas para a oficina

As alçadas são papéis de acesso, distintos das funções acima. O estagiário pode preparar e revisar campos conforme orientação. O advogado responsável valida estratégia e minuta. A controladoria confere o registro de prazos e encaminha questões jurídicas ao habilitado. O aprovador externo precisa de delegação explícita. O coordenador da equipe define substitutos. A administração técnica não recebe acesso automático aos documentos.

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

<a id="eventos-workspace"></a>

## Eventos e avisos no Google Workspace

O escritório trabalha dentro do Google Workspace: e-mail, planilhas, documentos, pastas e conversa. Para o piloto, o Andar 42 precisa reagir logo ao que acontece ali e avisar as pessoas onde elas já estão. Esta seção cobre os dois sentidos, ambos em P0.

### Do Workspace para o Andar 42

O Google não tem um mecanismo único de aviso. Cada serviço tem o seu, com validade e conteúdo próprios. Nenhum aviso traz o conteúdo alterado: ele só diz que algo mudou, e o produto busca a mudança pela API.

| Origem | Mecanismo | O que o aviso traz | Validade | Fase |
| --- | --- | --- | --- | --- |
| Gmail · caixa do projeto | `users.watch` publica em um tópico do Google Cloud Pub/Sub. É o único destino possível. | Endereço da caixa e marcador de histórico. | 7 dias. O Google recomenda renovar uma vez por dia. | P0 |
| Drive · pastas e documentos dos casos | `changes.watch` chama direto um endereço HTTPS do produto. | Cabeçalhos com canal, recurso e estado. Corpo vazio. | Até 1 semana. Não há renovação automática. | P0 |
| Sheets · planilhas de conflito e de ofícios | Não existe aviso por célula. `files.watch` avisa que o arquivo mudou. | O mesmo do Drive, sem dizer qual linha mudou. | Até 1 dia. Não há renovação automática. | P0 |
| Chat · clique em um cartão de aviso | O aplicativo do Chat chama um endereço HTTPS do produto. | Quem clicou e em qual cartão. Exige resposta em 30 segundos. | Não expira. | P0 para registrar ciência |
| Calendar · eventos | `events.watch` chama um endereço HTTPS. | Cabeçalhos, sem conteúdo. | Sem renovação automática. | P1 |
| Workspace Events API | Assinaturas de Chat, Meet e Drive entregues em Pub/Sub. | Evento, com ou sem dados do recurso. | Até 7 dias sem dados do recurso. | Não usar em P0 |

**Planilhas.** O aviso do Drive diz que a planilha mudou e mais nada. O produto lê as linhas e compara com o último estado conhecido, por ID de negócio. A alternativa é um gatilho de Apps Script instalado na planilha, que chama o produto a cada edição e informa o intervalo editado. Ela exige código dentro do Workspace do escritório e não dispara para todas as formas de alteração. Começar pelo aviso do Drive e medir.

**Limites declarados pelo Google.** Avisos do Gmail podem atrasar ou se perder, e acima de um evento por segundo por caixa os excedentes são descartados. Por isso o aviso é tratado como um chamado para sincronizar, nunca como o registro do que aconteceu.

### Como os avisos chegam ao Azure

- **Projeto Google Cloud.** O aviso do Gmail exige um tópico Pub/Sub, e o Gmail precisa de permissão para publicar nele. Um projeto pequeno, só com Pub/Sub, basta. A documentação consultada não diz se o tópico precisa estar no mesmo projeto da credencial que chama `users.watch`. Provar isso e decidir se o projeto é da Kognita ou de cada cliente (D-18).
- **Entrega.** O Pub/Sub entrega por push a um endereço HTTPS no Azure, com token assinado pelo Google. O recebedor valida assinatura, emissor e audiência. A entrega por pull, em que um worker busca as mensagens, dispensa o endereço público e fica como alternativa. Os canais do Drive já exigem um endereço HTTPS com certificado válido, então o produto terá um ponto de entrada público de qualquer forma.
- **Registro de canais.** Uma tabela guarda, por conexão, o canal, o recurso observado, o segredo do canal e a validade. Um trabalho agendado renova cada canal antes de expirar, criando o novo antes de encerrar o antigo. O painel de saúde mostra a validade e o último aviso recebido de cada canal.
- **Do aviso ao tenant.** O tenant e o projeto são resolvidos pelo registro de canais, nunca por um campo do aviso. Um aviso de canal desconhecido ou com segredo incorreto vai para quarentena sem nenhuma consulta ao Workspace.
- **Recebimento.** O recebedor grava o aviso e responde. Avisos repetidos ou fora de ordem são esperados: a sincronização parte sempre do último cursor confirmado, o que a torna segura para repetir.
- **Rede de segurança.** A conciliação periódica de cada caixa e de cada pasta continua existindo. Sem ela, um aviso perdido vira um ofício não visto.

### Do Andar 42 para as pessoas

| Canal | Uso proposto | Limite |
| --- | --- | --- |
| Aplicativo do Google Chat | Avisar tarefa nova, prazo em risco e escalonamento, com cartão e botões para abrir o caso e registrar ciência. | O aplicativo precisa ser membro do espaço ou da conversa. Publicação e instalação dependem do administrador do Workspace. |
| Webhook de entrada do Chat | Aviso simples em um espaço da equipe. Serve para a prova técnica. | Um sentido só, preso a um espaço, sem botões. |
| E-mail | Resumo diário e aviso a quem não usa o Chat. | Sem partes nem assunto do caso no texto. |
| Calendar | Marcar no calendário um prazo já validado. | Opcional. Nunca criar evento para prazo ainda em revisão. |

**O que um aviso pode fazer.** Um botão no Chat abre o caso no Andar 42 ou registra ciência de um alerta. Aprovar uma minuta, validar um prazo e autorizar um envio continuam exigindo a tela de revisão, com a evidência à vista. A regra é a mesma do canal de agentes externos.

**O que um aviso pode conter.** Código do caso, tipo de tarefa, vencimento e link protegido. Nomes de partes, trechos de documentos e assunto ficam fora, porque o aviso aparece em telas de bloqueio e em espaços compartilhados.

> **Alcance em P0.** Avisos do Gmail e do Drive chegando por push, registro e renovação de canais, conciliação periódica, e avisos à equipe pelo aplicativo do Chat com registro de entrega e ciência. Um painel lateral do Andar 42 dentro do Gmail, como complemento do Workspace, é uma boa evolução de venda e fica para P1.

<a id="p35"></a>

## Gmail, documentos e sistemas externos

Usar as APIs dos provedores para os efeitos previsíveis. Deixar o MCP como interface de consulta e ação governada sobre capacidades de negócio.

### Recebimento e saída no Gmail

**Caixas no escopo.** As notas falam em recomendação "na caixa do advogado", o que sugere mais de uma caixa. A proposta para o piloto é ler e enviar por uma única caixa compartilhada da controladoria, com o advogado em cópia. Ler e enviar pela caixa pessoal de cada advogado multiplica as autorizações e o risco de ler correspondência alheia ao projeto. A escolha é do escritório (D-06).

**Forma de acesso.** Há dois caminhos. No primeiro, o administrador do Workspace do escritório autoriza uma conta de serviço com delegação em todo o domínio, restrita aos escopos e às caixas do projeto. É o modelo que o Kirya Core já usa para leitura. No segundo, cada titular de caixa autoriza por OAuth. Os escopos de leitura e envio do Gmail são classificados pelo Google como restritos. A documentação do Google lista uso interno e instalação em todo o domínio entre as exceções à verificação, e exige avaliação de segurança anual de aplicativos que guardam ou transmitem esses dados em servidores. Não ficou confirmado se a exceção dispensa também a avaliação. Obter a resposta do Google por escrito antes de fixar o prazo do segundo cliente (D-07).

**Consumo.** O aviso por push do Gmail informa apenas a caixa e um marcador de histórico, sem conteúdo. Ao receber o aviso, um worker lê `history.list` a partir do último cursor confirmado. Percorrer páginas, buscar mensagens e anexos necessários e deduplicar por conta e ID. Avançar o cursor só após persistir as entradas. Serializar consumidores da mesma caixa. A inscrição, a renovação e a entrega estão em [Eventos e avisos no Google Workspace](#eventos-workspace).

**Recuperação.** Executar a mesma leitura em intervalo fixo, mesmo sem aviso, porque o Google admite avisos atrasados ou perdidos. Com histórico fora da janela e HTTP 404, refazer a sincronização completa do escopo monitorado. Na carga inicial, separar histórico de casos novos e proibir disparos retroativos. Conciliar também a pasta de enviados.

| Sistema | Integração sugerida | Validação necessária |
| --- | --- | --- |
| Sheets | Receber o aviso de alteração do arquivo pelo Drive e então ler e comparar as linhas por ID de negócio. Escrever por ID de negócio e mapa de colunas. | Testar edição simultânea e reordenação. Não sobrescrever divergências silenciosamente. |
| Drive e Docs | Criar pasta, copiar modelo, preencher campos, guardar versão e conferir permissões. | Verificar acesso herdado, alteração de arquivo depois da revisão e comportamento em Drive compartilhado. |
| Chat e Calendar | Avisar pelo aplicativo do Google Chat com link protegido e agenda opcional. Registrar tentativa, entrega e ciência. | Definir canal para urgência (D-19). Evitar assunto e dados sensíveis em notificações. |
| Legal One Firms · P1 | Provar consulta em homologação, depois escrita de uma providência e conciliação do ID. | Há portal REST. Pacote, custo, campos obrigatórios e endpoints úteis dependem de confirmação (D-13). |
| Sistema manuscrito | Manter uma tarefa local até identificar produto e mecanismo de integração. | Pedir demonstração de um e-mail real anonimizado gerando a providência esperada. |

> **Antes de conectar.** Login no produto e acesso a uma caixa de e-mail são permissões distintas, concedidas por pessoas diferentes. Pedir ao administrador do Workspace somente os escopos que o fluxo usa e registrar quem autorizou, quando e para quais caixas.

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

| Cenário | Histórias | Resultado que precisa ser demonstrado | Comprovação |
| --- | --- | --- | --- |
| E-mail e planilha simultâneos | 01, 02 | Uma abertura, uma linha final e pasta correta. | IDs, histórico e links. |
| Duas partes homônimas | 02 | Entrada restrita até validação do caso. | Ausência de arquivo na pasta indevida. |
| Conflito bloqueado | 03 | Nenhum registro definitivo nem comunicação externa. | Decisão e ausência de efeitos. |
| Leitura do documento falha ou data ambígua | 04 | Tarefa visível com responsável e acesso ao original. | Sem prazo definitivo inventado. |
| Caso já no limite | 04, 08 | Escalonamento por canal aprovado e alternativa sem confirmação. | Tempos de entrega e ciência. |
| Anexo alterado ou permissão retirada | 06 | Envio recusado, com opção de revisão por habilitado. | Registro do bloqueio. |
| Timeout seguido de evento de saída | 07 | Sem novo envio automático e uma providência por regra. | Recibo e chave lógica. |
| Aviso do Workspace perdido ou canal expirado | 01, 14 | A conciliação periódica encontra a mensagem. O painel de saúde mostra o canal vencido. Nenhuma entrada duplicada quando o aviso chega depois. | Cursor, horário da conciliação e uma única entrada. |
| Aviso de origem desconhecida | 10 | Aviso com canal ou segredo incorreto fica em quarentena, sem consulta ao Workspace. | Registro da recusa. |
| Falha de OAuth ou do modelo | 05, 14 | Entrada conservada, modo manual e reprocessamento delimitado. | Histórico da recuperação. |
| Chave Gemini revogada ou sem cota | 05, 14 | Nenhuma chamada com outra chave. Tarefas seguem pelo caminho manual e o impedimento aparece no painel de saúde. | Registro das chamadas recusadas. |
| Usuário de outra carteira | 10, 16 | Nenhum dado em busca, API, exportação, mesa ou conversa. | Teste de acesso negativo. |
| Assistente de IA do cliente via MCP | 16 | Lista as tarefas da pessoa com link protegido. Não aprova, não envia e não devolve conteúdo de documento. | Trilha das chamadas e tentativa de ação recusada. |
| Atualização com caso em espera | 11 | Caso antigo conclui com sua versão, novo caso usa a seguinte. | Duas execuções verificadas. |
| Painel e escritório lado a lado | 12 | Mesmas contagens, mesmo detalhe e mesmo contexto ao alternar. | Comparação sob a mesma revisão. |
| Reconstrução de um envio | 13 | Regra, autor, versão, aprovação e recibo localizados sem abrir o corpo da mensagem. | Relatório de auditoria. |
| Instalação com dependência ausente | 09 | O assistente aponta o campo sem mapeamento e bloqueia a publicação. | Manifesto de publicação recusado. |

Esta tabela é a base do anexo de aceite da proposta comercial. A história 15 é verificada pelo relatório do piloto paralelo.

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

Setup de **R$ 45 mil** e mensalidade de **R$ 4.900** totalizam **R$ 103.800 em doze meses**. A faixa inicial discutida foi R$ 35–45 mil e R$ 3.900–4.900/mês. Esses valores vêm das conversas e ainda não foram confrontados com custo. Vincular o setup à fatia do cliente fundador e ao pacote de homologação. O mínimo da plataforma é investimento da Kognita e não cabe nesse setup.

### O lado do custo

A v1.0 calculava o valor para o cliente e não o custo de entregar. Preencher a tabela abaixo antes de fechar a proposta (D-17).

| Item | Quem paga | Como estimar | Situação |
| --- | --- | --- | --- |
| Construção do mínimo da plataforma | Kognita | Pessoas e semanas das fases 1 a 3 do [Plano de entrega](#p41), menos a parte específica do escritório. | A estimar ao derivar o roadmap. |
| Implantação do cliente fundador | Cliente, no setup | Descoberta, modelo de ofícios, conexões, homologação, treinamento e piloto paralelo. | A estimar ao derivar o roadmap. |
| Infraestrutura fixa no Azure | Kognita, na mensalidade | Hospedagem, banco, cofre, observação e, se for o caso, o motor. Cotar por região (D-03); a camada durável não acrescenta serviço. Somar o tópico Pub/Sub no Google Cloud, de valor pequeno. | A levantar. |
| Tokens e páginas no Gemini | Cliente, direto ao Google | Volume mensal de ofícios, páginas por ofício e chamadas por caso, medidos na amostra. | Depende de D-04 e D-09. |
| Suporte e operação | Kognita, na mensalidade | Horas mensais de acompanhamento, plantão e correções. | A definir com o nível de serviço. |
| Verificação e avaliação de segurança do Google | Kognita | Só se D-07 confirmar a exigência. | A confirmar. |

**Efeito do BYOK no preço.** O custo variável de IA sai da mensalidade e vai para a conta Google do cliente. A proposta não precisa de franquia de tokens. Em troca, precisa informar ao cliente uma estimativa do gasto mensal dele com o Gemini e declarar que a chave e a conta de cobrança são pré-requisitos da implantação.

> **Leitura responsável.** Horas liberadas podem absorver volume e melhorar qualidade. Só há economia de caixa se houver redução de despesa ou contratação evitada. Deduzir custos variáveis, suporte e adoção antes de calcular retorno.

<a id="condicoes-fundador"></a>

## Condições do cliente fundador

O primeiro cliente paga menos do que o produto custa para ser construído e, em troca, ajuda a construí-lo. A proposta comercial precisa dizer isso de forma explícita, com o que cada lado entrega.

| Tema | Proposta de partida | Ponto a acordar |
| --- | --- | --- |
| O que o escritório recebe | Preço de fundador mantido por um período definido, implantação assistida e prioridade na ordem das evoluções do modelo de ofícios. | Duração do preço e regra de reajuste. |
| O que o escritório entrega | Uma pessoa da controladoria com horas semanais reservadas, amostra anonimizada e rotulada, participação nas oficinas e na homologação, e autorização para citar o caso. | Horas por semana e quem anonimiza a amostra. |
| Pré-requisitos técnicos | Administrador do Workspace autoriza as caixas e os escopos e instala o aplicativo de avisos no Google Chat. O escritório fornece a chave Gemini com cobrança ativa e define o assistente de IA permitido. | Responsável de TI e prazo. |
| Modelo como ativo do produto | O modelo "Ofícios e controladoria" pertence à Kognita e pode ser instalado em outros escritórios. Textos, modelos de documento, regras de contagem, calendários e dados do escritório ficam com o escritório e não são distribuídos. | Cláusula expressa. O escritório pode não aceitar que seu processo vire produto vendido a concorrentes (D-14). |
| Sistema oficial | Durante o piloto, o Andar 42 não é o registro oficial dos prazos de protocolo. O controle vigente do escritório continua valendo e o produto é comparado a ele. | Qual sistema é oficial para cada informação (D-08) e em que condições isso muda. |
| Responsabilidade | O produto propõe e registra. Pessoas habilitadas decidem prazos, estratégia e envio. Nenhum prazo é ativado nem prorrogado sem validação. | Cláusula de limitação de responsabilidade, redigida com o jurídico. |
| Aceite | O pacote de [Homologação e critérios de ativação](#p38) é o anexo de aceite. A ativação segue as quatro etapas de liberação. | Quem assina cada etapa. |
| Descoberta | Fase curta e remunerada, anterior ao preço fechado. Seu resultado é a especificação de ofícios e a resposta às decisões que bloqueiam o desenho. | Valor e abatimento no setup. |

<a id="p41"></a>

## Plano de entrega

Planejamento indicativo para uma equipe pequena com liderança de produto, engenharia backend e frontend, apoio de infraestrutura e uma pessoa de controladoria disponível. A v1.0 previa oito semanas até o piloto paralelo. Com chave do cliente, consulta por MCP, mecanismo de fluxos e escritório virtual em P0, esse prazo não se sustenta. As janelas abaixo são uma reestimativa inicial. O detalhe por fase, com passos, verificações e origem de cada porte, está no [roadmap do cliente fundador](ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md), que divide o trabalho nas fases FC0 a FC8.

| Fase | Janela indicativa | Entrega e responsável principal | Critério de saída |
| --- | --- | --- | --- |
| 0 · Descoberta | 1 a 2 semanas | Produto e escritório mapeiam uma jornada real e medem a linha de base de volume e minutos por atividade. TI do escritório responde sobre caixas, chave Gemini, assistente de IA e Legal One. | Exemplo rotulado, matriz de alçadas, fonte oficial por campo e decisões D-04 a D-12 respondidas. Preço e prazo fechados. |
| 1 · Provas técnicas | 2 semanas | Engenharia prova LangGraph com estado em PostgreSQL, avisos por push do Gmail e do Drive chegando ao Azure, aviso no Google Chat, isolamento entre dois tenants, Gemini com chave do tenant e conexão MCP com o cliente Gemini. | Critérios eliminatórios atendidos. D-02, D-03 e D-18 decididas. |
| 2 · Núcleo e abertura do caso | 4 a 5 semanas | Backend e frontend entregam tenant, projeto, carteira e papéis de acesso, definição de fluxo e sua execução em LangGraph, fila, entrada, vínculo, conflito, pasta, histórico e primeiro painel. | Casos sintéticos percorrem a abertura sem vazamento. Projeto B usa o mesmo pacote. |
| 3 · Prazos, revisão e escritório | 4 a 5 semanas | Controladoria configura prazos. Produto entrega minuta, revisão, envio aprovado em simulação, providência, escritório virtual, visualização do grafo e MCP de consulta. | Pacote de homologação completo em simulação, nos dois modos de tela. Envio real continua desligado. |
| 4 · Piloto paralelo | 2 a 4 semanas | Operações conduz piloto paralelo, métricas e treinamento. | Relatório de divergências e correções. Aprovação das primeiras escritas internas. |
| Após aceite | | Ativação por carteira, suporte e medição. Reavaliar envio, Legal One e segundo cliente. | Ensaio de rollback, monitoramento e responsável de plantão definidos. |

A soma vai de 13 a 18 semanas até o aceite do piloto. Se o prazo precisar encurtar, o caminho é cortar escopo de P0.

**Calendário.** Os prazos processuais ficam suspensos de 20 de dezembro a 20 de janeiro. Confirmar com o escritório se o volume de ofícios cai nesse período. Se cair, essas semanas servem para a descoberta e as provas técnicas, e não para medir a linha de base nem para o piloto paralelo.

### O que pedir na primeira oficina

**Ao escritório.** Uma linha de conflito e de ofício anonimizadas, um exemplo completo de pasta, prazo ambíguo, caso urgente, retorno com ressalva e e-mail que dispara providência. Volume mensal de ofícios e pessoas envolvidas. Confirmar assinaturas, substituições, migração e faturamento.

**À TI do escritório.** Caixas no escopo e quem as autoriza. Se a equipe usa o Google Chat e se o administrador pode instalar um aplicativo nele. Tipo de credencial Gemini, modelos autorizados e conta de cobrança. Assistente de IA usado pela equipe. Circulação de anexos e restrições por carteira. Plano e API do Legal One. Registrar o dono de cada integração.

**À equipe do produto.** Definir motor após prova, modelo mínimo, campos obrigatórios e indicadores de base. Demonstrar um fluxo com o modelo indisponível.

> **Próximo marco.** Aprovar uma especificação executável de ofícios com casos de teste e duas instalações isoladas. O plano acima descreve um piloto assistido. Não inclui produto completo, edição visual de fluxos pelo cliente nem migração histórica.

<a id="decisoes"></a>

## Registro de decisões

Este registro substitui as dúvidas que a v1.0 espalhava pelo texto. Cada item em aberto traz o padrão que o documento assume enquanto não há resposta, para que o trabalho não pare.

### Decididas em 21/12/2026

| Decisão | Efeito no documento |
| --- | --- |
| O produto é hospedado no Azure. | Stack e topologia reescritas. |
| O modelo generativo é sempre Gemini, com a chave do cliente. | BYOK em P0, com provedor Gemini a escrever sobre o código da Kirya. |
| A consulta por agentes externos existe desde o início. | Servidor MCP de leitura em P0, portado do Kirya Core. |
| O mecanismo de fluxos tem uma primeira versão desde o início. | Definição tipada, execução, simulação e visualização em P0. Edição visual em P1. |
| A camada de fluxo usa uma biblioteca de mercado, o LangGraph. | Sem interpretador próprio. A prova técnica decide só a camada durável. |
| O código inicial é portado da Kirya, capacidade por capacidade. | Plano de porte na seção de reuso, com os modelos da plataforma extraídos primeiro. |
| Frontend e backend rodam em um Web App do Azure App Service. | O fluxo de implantação do Core é portado como está. |
| Os workers rodam em um segundo Web App no mesmo plano, com a mesma imagem. Temporizadores em tabela do PostgreSQL, vigiados pelo Azure Monitor. | Ver [Topologia de referência no Azure](#p17). |
| A camada durável é o LangGraph com estado em PostgreSQL e tabelas próprias de tarefas, temporizadores e efeitos, sem servidor de fluxo. | A prova PR1 passou em 21/12: retomada após queda do worker, versão antiga terminando no próprio grafo, efeito único e decisão antecipada preservada. |
| A criptografia pós-quântica vale desde o início. | Módulo de criptografia da Kirya portado em FC0, regras e enlaces a medir na seção própria. |
| Avisos por push do Google Workspace entram na primeira entrega. | Seção de eventos e avisos, entrada de eventos na topologia e avisos à equipe pelo Google Chat. |
| O escritório virtual está na primeira entrega. | Escopo fechado de P0 na seção do escritório virtual. |

### Em aberto

| ID | Decisão | Padrão assumido | Quem decide | O que bloqueia |
| --- | --- | --- | --- | --- |
| D-01 | Reuso da Kirya por cópia de código ou por dependência de um serviço Kirya em execução. | Cópia de código com inventário. | Produto | Arquitetura de identidade e implantação. |
| D-03 | Região do Azure. | A definir entre Brazil South e a região atual da Kirya. | Engenharia e produto | Infraestrutura como código e contrato de dados. |
| D-04 | Credencial Gemini: chave da Gemini API ou Vertex AI em projeto do cliente. Modelos e região. | Suportar chave da Gemini API primeiro. | TI do escritório | Provedor Gemini e estimativa de gasto do cliente. |
| D-05 | Assistente de IA usado pelo escritório e se ele aceita servidor MCP personalizado. | Gemini Enterprise. | TI do escritório | Registro do cliente e prova de MCP. |
| D-06 | Caixas no escopo e quem envia. | Uma caixa compartilhada da controladoria. | Sócios e TI do escritório | Conector Gmail, canais de aviso e fluxo de envio. |
| D-07 | Exigência de verificação e de avaliação de segurança do Google para os escopos restritos do Gmail. | Piloto por delegação concedida pelo administrador do escritório. | Engenharia, com resposta do Google | Prazo e custo do segundo cliente. |
| D-08 | Sistema oficial de cada informação, em especial prazos de protocolo e tarefas. | O controle vigente do escritório continua oficial no piloto. | Sócios e controladoria | Cláusulas da proposta e desenho da conciliação. |
| D-09 | Natureza dos ofícios, origem, volume mensal e pessoas envolvidas. | Nenhum. | Controladoria | Linha de base, dimensionamento e preço. |
| D-10 | Divisão em carteiras e restrições de sigilo e de uso de IA por carteira. | Uma carteira piloto. | Sócios | Papéis de acesso e chamadas ao modelo. |
| D-11 | Regras dos três prazos, calendário, alçadas e substitutos. | Nenhum. Prazos sempre validados por pessoa. | Controladoria e advogado responsável | Subfluxo de prazo e testes de borda. |
| D-12 | Ferramenta anotada como "Trix" e destino da providência. | Providência como tarefa local do Andar 42. | Controladoria | Regra de providência. |
| D-13 | Legal One: plano contratado, API e o que já está cadastrado nele. | Fora de P0. | TI do escritório | Escopo de P1. |
| D-14 | Uso do processo do escritório como modelo do produto. | Modelo genérico da Kognita; conteúdo do escritório não distribuído. | Sócios e Kognita | Assinatura da proposta. |
| D-15 | Regra de cobrança do escritório a seus clientes. | Faturamento desligado. | Sócios | Escopo de P1. |
| D-16 | Leitura de documentos digitalizados: Gemini direto ou etapa de OCR. Alcance da restrição a serviços fora do Google. | Gemini direto. | Engenharia, após a amostra | Qualidade da extração de prazos. |
| D-17 | Preço, nível de serviço e custos externos. | Faixas discutidas, sem validação de custo. | Comercial | Proposta. |
| D-18 | Projeto Google Cloud do tópico Pub/Sub: da Kognita ou de cada cliente. Entrega por push ou por pull. | Projeto da Kognita, um tópico por ambiente, entrega por push. | Engenharia, após a prova | Aviso do Gmail e desenho de vários tenants. |
| D-19 | Canal de aviso à equipe e autorização para instalar o aplicativo do Chat. | Aplicativo do Google Chat, com e-mail como reserva. | Sócios e TI do escritório | Alertas de prazo e escalonamento. |
| D-20 | Formas de login a portar da Kirya. | Login Google para as pessoas do escritório. Senha local com segundo fator só para administradores da Kognita. | Produto | Porte do login em FC2. |
| D-21 | Enlaces que continuarem sem troca de chaves pós-quântica após a medição. | Aceitar, registrar no inventário e medir de novo a cada trimestre. | Engenharia e produto | Texto da proposta e respostas a diligências de segurança. |
| D-22 | Quem tem o papel de gestor de configuração no escritório, que configura sem ver os casos. (Decidido em 21/12/2026: o administrador do escritório continua vendo todos os casos.) | A TI do escritório é gestora de configuração. | Sócios do escritório | Telas de configuração da FC6b e instalação da FC7. |

<a id="p42"></a>

## Fontes e rastreabilidade

Versão 1.0 preparada em 20 de dezembro de 2026 e revisada como 2.0 em 21 de dezembro de 2026. As referências técnicas estão ligadas diretamente aos respectivos tópicos. Este índice distingue observação de código, documentação pública e proposta de arquitetura.

### Materiais do projeto

**17/12.** Duas fotografias das notas manuscritas sobre controladoria, ofícios, documentos, equipe e Legal One. **19/12.** SIGO2-fluxo-automacao-v0.md e SIGO2-visao-agentes-v0.md, lidos integralmente. **17 a 20/12.** Discussões sobre stack, escritório virtual, integração, produtividade, preço e nome do produto. SIGO2 foi mantido como referência histórica.

### Repositórios privados consultados

A v1.0 consultou as revisões abaixo via MyKirya. A revisão de 21/12 leu cópias locais: Kirya Core na revisão e0b3e487, Agency na mesma revisão aba21304 e Metamorph em uma cópia 162 revisões atrás da citada, além do kirya_gateway.

| Revisão e acesso | Amostra de código examinada | O que a leitura sustenta |
| --- | --- | --- |
| Core · e0b3e487 · leituras de 21/12 | `common/llm_provider.py`, `mcp_adapter/`, `services/oauth_server.py`, `core/crypto/`, login, autorização, trilha, conectores, frontend, testes e implantação. | Ausência de provedor Gemini e de cliente Gemini registrado. Servidor MCP com OAuth 2.1 e clientes pré-registrados. Hospedagem atual em App Service. Plano de porte e módulo de criptografia pós-quântica. |
| [Core · 5f919224](https://github.com/kognitalab/kirya_core/tree/5f919224c2c08c68d2cc01f990d98a5d9e110361/backend/app) | [Workspace](https://github.com/kognitalab/kirya_core/blob/5f919224c2c08c68d2cc01f990d98a5d9e110361/backend/app/connectors/google_workspace_runtime.py), [trilha de aplicações](https://github.com/kognitalab/kirya_core/blob/5f919224c2c08c68d2cc01f990d98a5d9e110361/backend/app/services/app_trail.py), serviços e registro de conectores. | Escopo do adaptador e contrato fechado da trilha. |
| [Agency · aba21304](https://github.com/kognitalab/kirya_agency/tree/aba21304e34038bec455b9ac13d1a2b86bbe277e/backend/app) | [Workflow de compras](https://github.com/kognitalab/kirya_agency/blob/aba21304e34038bec455b9ac13d1a2b86bbe277e/backend/app/workflows/procurement.py) e [aprovações](https://github.com/kognitalab/kirya_agency/blob/aba21304e34038bec455b9ac13d1a2b86bbe277e/backend/app/approvals/service.py). | Padrão da prova de conceito para aprovação e retomada. |
| [Metamorph · 23e139aa](https://github.com/kognitalab/kirya_metamorph/tree/23e139aa78a40fd2807d2a482f1336104ca6c092/backend/app) | [Identidade](https://github.com/kognitalab/kirya_metamorph/blob/23e139aa78a40fd2807d2a482f1336104ca6c092/backend/app/identity/port.py), [outbox](https://github.com/kognitalab/kirya_metamorph/blob/23e139aa78a40fd2807d2a482f1336104ca6c092/backend/app/audit/outbox.py) e diretório de composição. | Sessão local e entrega posterior de atividade. |

### Documentação primária para implementação

**Integrações.** Gmail [push](https://developers.google.com/workspace/gmail/api/guides/push), [sincronização](https://developers.google.com/workspace/gmail/api/guides/sync) e [escopos OAuth](https://developers.google.com/workspace/gmail/api/auth/scopes). Thomson Reuters [Legal One Firms Brasil](https://developerportal.thomsonreuters.com/legal-one-firms-brazil), inclusive a ressalva do portal sobre campos obrigatórios.

**Execução.** Temporal [workflows](https://docs.temporal.io/workflows), [atividades](https://docs.temporal.io/activities), [sinais no Python](https://docs.temporal.io/develop/python/message-passing), [regiões do Temporal Cloud](https://docs.temporal.io/cloud/regions) e o [anúncio da prévia no Azure](https://temporal.io/changelog/temporal-cloud-on-azure-is-in-public-preview). Azure [Durable Task Scheduler](https://learn.microsoft.com/azure/durable-task/scheduler/durable-task-scheduler). [Saída estruturada do Gemini](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/control-generated-output).

**Fluxos.** LangGraph [execução durável](https://docs.langchain.com/oss/python/langgraph/durable-execution), [persistência](https://docs.langchain.com/oss/python/langgraph/persistence) e [compatibilidade entre versões do grafo](https://docs.langchain.com/oss/python/langgraph/backward-compatibility). Temporal, [extensão para LangGraph](https://temporal.io/blog/temporal-langgraph-plugin-durable-execution).

**Eventos do Workspace.** Avisos do [Drive](https://developers.google.com/workspace/drive/api/guides/push) e do [Calendar](https://developers.google.com/workspace/calendar/api/guides/push), [Workspace Events API](https://developers.google.com/workspace/events), [interações](https://developers.google.com/workspace/chat/receive-respond-interactions) e [mensagens](https://developers.google.com/workspace/chat/api/guides/v1/messages/create) do Google Chat, e [autenticação de push do Pub/Sub](https://docs.cloud.google.com/pubsub/docs/authenticate-push-subscriptions).

**Criptografia pós-quântica.** Kirya Core, roadmaps de criptografia pós-quântica de 03/12 e 14/12/2026 e o módulo `core/crypto`. Microsoft, [troca de chaves pós-quântica no App Service](https://azure.github.io/AppService/2026/11/09/post-quantum-tls-app-service-azure-functions.html). NIST, [transição para os padrões pós-quânticos](https://csrc.nist.gov/news/2026/transition-to-pqc-standards-nist-ir-8547).

**Workers e temporizadores.** Kirya Core, `services/run_control.py`, `workers/operation_worker.py` e `startup.sh`. Microsoft, [sequenciamento e mensagens agendadas no Service Bus](https://learn.microsoft.com/azure/service-bus-messaging/message-sequencing) e [Durable Task Scheduler](https://learn.microsoft.com/en-us/azure/durable-task/scheduler/).

**Chave do cliente e agentes externos.** Google, [servidor MCP personalizado no Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/set-up-custom-mcp-server) e [verificação de escopos restritos](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification).

**Acesso e experiência.** [PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [autorização MCP](https://modelcontextprotocol.io/specification/latest/basic/authorization), [WCAG 2.2](https://www.w3.org/TR/WCAG22/) e [LGPD, texto oficial](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm). Referências para desenho e validação com os responsáveis.

### Conferências de 21/12/2026

**Licenças e atividade.** Consultadas na API do GitHub para LangGraph, Temporal, Flowable, Conductor, xyflow, Workflow Builder, JSON Forms, react-jsonschema-form, PixiJS, Claw Empire, Pixel Agents, Langflow, Activepieces, Docling, Pydantic AI, Google ADK e DBOS Transact. O repositório do Pixel Agents mudou para a organização pixel-agents-hq.

**Pesquisa na web.** Disponibilidade do Temporal Cloud no Azure, situação do Durable Task Scheduler, conector MCP do Gemini Enterprise, regras do Google para escopos restritos, limites do LangGraph aberto e mecanismos de aviso do Gmail, do Drive, do Calendar e do Chat. São leituras de páginas públicas em uma data; confirmar antes de contratar ou de assumir prazo.

> **Limites da revisão.** A inspeção foi estática e amostral. A presença de um módulo no repositório não garante compatibilidade ou operação em produção. Nenhuma das propostas novas da v2.0 foi provada em código: provedor Gemini, conexão MCP com um cliente Gemini, LangGraph com agendador próprio, avisos do Workspace chegando ao Azure, aplicativo do Chat, leitura de PDF direta pelo modelo, nenhum porte da Kirya e nenhuma medição de troca de chaves híbrida. Os conectores, os tempos, a matriz de acesso e o ganho de produtividade ainda precisam de validação no piloto.
