# Andar 42 · Ontologia e arquitetura de workflows

**Recomendação técnica · 22 de dezembro de 2026**

O Andar 42 deve definir o que existe na empresa, quem pode agir e quais decisões exigem aprovação. Para executar os processos, a recomendação é reaproveitar um motor open source e testar primeiro **Workflow Builder com Temporal**.

## 1. A ontologia do trabalho

Um ofício recebido pelo Gmail, arquivado no Drive e registrado no Sheets continua sendo um único ofício. Ele tem identidade própria e pode participar, ao mesmo tempo, de um fluxo de resposta e de outro de monitoramento de prazo. Cada execução mantém seu próprio estado.

A **ontologia** descreve as entidades e suas relações. O **catálogo de capacidades** define as ações disponíveis. O **workflow** encadeia essas ações ao longo do tempo. A organização delimita os dados, as conexões e as permissões de cada cliente.

| Conceito | Função | Exemplo no escritório |
|---|---|---|
| Sistema | Armazena dados ou executa operações | Gmail, Drive, Sheets |
| Objeto | Representa algo com identidade própria | Ofício, caso, prazo, minuta |
| Relação | Conecta objetos | Ofício pertence a um caso |
| Ator | Executa uma ação conforme seu papel | Advogado, agente de IA, serviço |
| Ação | Declara entradas, saídas e efeitos | Extrair dados, redigir, enviar |
| Evento | Registra um fato que pode iniciar ou retomar um fluxo | Minuta aprovada |
| Política | Define condições e limites de atuação | Só o responsável pode autorizar o envio |
| Workflow | Organiza etapas, decisões e esperas | Preparar, revisar e enviar a resposta |

**Como o modelo se generaliza.** A ação de extração recebe um documento e um esquema de campos. Para um ofício, procura partes e prazos. Para uma nota fiscal, procura fornecedor e valor. Em ambos os casos, devolve os dados propostos e os trechos que os sustentam. O motor executa a mesma ação com configurações diferentes.

## 2. O que reaproveitar e o que construir

| Componente | Responsabilidade |
|---|---|
| [Workflow Builder](https://github.com/synergycodes/workflowbuilder) · Apache 2.0 | Interpretar o grafo, acompanhar execuções e pausar para revisão humana. Incorporar o editor visual na segunda fase. |
| [Temporal](https://github.com/temporalio/temporal) · MIT | Preservar o progresso durante esperas, falhas e reinícios. |
| Andar 42 | Manter objetos, casos, permissões, isolamento entre clientes, integrações, aprovações e recibos. Alimentar o painel e o escritório virtual com os mesmos dados. |

O produto deve funcionar de forma independente. Uma integração futura com a Kirya poderá fornecer identidades, conectores e políticas pelo mesmo catálogo de capacidades.

## 3. Critério para escolher o motor

A v2.0 do projeto prevê [LangGraph](https://github.com/langchain-ai/langgraph). A proposta é comparar essa base com Workflow Builder e Temporal antes de substituí-la. A principal dúvida é o ciclo de correção. O interpretador do Workflow Builder exige um grafo sem ciclos, e o advogado pode devolver a mesma minuta várias vezes.

**Prova com um ofício sintético**

1. Devolver a minuta duas vezes, mantendo os alertas de prazo ativos durante a revisão.
2. Reiniciar o serviço e publicar outra versão do fluxo durante a espera. O caso deve retomar na versão original.
3. Recusar uma aprovação de outro cliente. Aceitar a aprovação válida apenas para o conteúdo, os destinatários e os anexos revisados.
4. Repetir a confirmação e simular perda do recibo. Conferir o envio com o provedor antes de tentar novamente. A trilha deve demonstrar uma única entrega ao provedor e identificar quem a autorizou.

**Regra de decisão.** Adotar Workflow Builder com Temporal se passar nos testes e reduzir o trabalho de implementação e operação em comparação com a solução prevista na v2.0. Se os ciclos e a gestão de casos exigirem desenvolver outro interpretador, avaliar o [Flowable](https://github.com/flowable/flowable-engine) como alternativa. Manter um único motor responsável por cada processo.

A recomendação se baseia na documentação dos projetos. A prova de execução está pendente.
