# Projeto ARCO

**Automação de Rotinas de Controladoria e Ofícios**

Proposta comercial • v4.0 • 21 de dezembro de 2026

Um escritório virtual para organizar cada ofício, da chegada por e-mail à próxima providência, com os prazos e as comunicações sob supervisão da equipe jurídica.

## Conceito

### Por que um escritório virtual para os ofícios?

Cada ofício exige uma série de conferências antes de qualquer resposta. A equipe precisa organizar o material recebido, confirmar a qual caso ele pertence, se há conflito de interesses, quem pode acessar os autos e qual prazo vale: o de protocolo, o do cliente ou o interno. Nessa área, um prazo mal lido ou um documento sigiloso aberto à pessoa errada tem consequências para o cliente e para o escritório. Por isso, além de agilidade, a rotina de ofícios exige **segurança operacional**: nenhum ofício pode ficar sem responsável e cada prazo precisa ser conferido na fonte.

#### O trabalho que se repete a cada entrada

Hoje, a equipe reúne essas respostas ao alternar entre a caixa de entrada, planilhas e a pasta do caso no Drive. Se o cliente envia um novo anexo, parte da conferência começa outra vez. Quando outra pessoa assume a tarefa, ela precisa reconstruir o contexto para saber o que fazer.

O Projeto ARCO propõe reunir o material e as decisões em um único histórico. A cada nova mensagem, a plataforma verifica o que já foi feito e avança de forma autônoma à próxima tarefa, respeitando os pontos de validação humana definidos pelo escritório.

#### Como a IA agêntica ajuda na rotina

Neste projeto, IA agêntica significa que o sistema acompanha uma sequência de tarefas. Ele pode buscar o documento autorizado, destacar uma passagem, pedir uma decisão e retomar o trabalho depois da resposta. O escritório define até onde essa sequência pode avançar.

| Situação | Como o trabalho avança |
| --- | --- |
| A mensagem chega duas vezes | O sistema compara as referências do e-mail e da planilha. Se houver dúvida sobre a identidade das partes, pede confirmação antes de abrir a pasta. |
| O texto indica uma data incompleta | O Gemini destaca a passagem e indica a página. A controladoria recebe o documento já aberto no ponto a conferir e decide qual prazo registrar. |
| O cliente troca um anexo | O sistema registra a alteração e pede nova aprovação. O advogado confere a versão atual e decide se autoriza o envio. |

> **O que permanece com o escritório.** Pessoas habilitadas decidem se há conflito, validam os prazos, definem a estratégia jurídica e autorizam a comunicação ao cliente.

## Objetivos centrais

### Cinco objetivos e seus indicadores

| Objetivo | Mudança na rotina | O que vamos conferir |
| --- | --- | --- |
| Dar visibilidade a prazos e urgências | Separar os prazos interno, do cliente e de protocolo. Mostrar o documento de origem e quem deve conferir cada data. | Prazos sem validação, tarefas sem responsável e tempo até a confirmação de uma urgência. |
| Evitar duplicidades e retrabalho | Vincular e-mail e planilha ao mesmo caso e verificar se uma mensagem saiu antes de permitir nova tentativa. | Aberturas em duplicidade, reenvios indevidos e providências repetidas. |
| Preservar a autoria das decisões | Associar cada autorização à versão exata da mensagem, aos anexos e aos destinatários. | Possibilidade de recuperar o responsável, a versão aprovada e o comprovante de envio. |
| Restringir o acesso a cada carteira | Aplicar as mesmas permissões no painel, nas pastas, nas buscas e na consulta pelo assistente. | Testes com pessoas sem permissão e revisão dos registros de acesso. |
| Reduzir o tempo de preparação | Reunir os dados da entrada, organizar a pasta e preparar a primeira versão da recomendação. | Minutos de trabalho por ofício e por função, incluindo revisões e correções. |


## Visão da plataforma

### Quem faz o quê em cada ofício?

No escritório virtual, cada mesa reúne as tarefas de uma função. Os agentes do ARCO executam as regras do escritório. Os agentes de IA usam o Gemini para interpretar documentos e propor textos. A equipe decide como seguir. A tabela abaixo mostra um fluxo de exemplo, que poderá ser adaptado durante a implantação.

#### Da entrada à próxima providência

| Etapa | Agente do ARCO | Agente de IA (Gemini) | Validação humana |
| --- | --- | --- | --- |
| Entrada | A Recepção cruza o e-mail com a planilha de conflitos e sinaliza pontos de atenção. | Sugere as partes e a referência do caso a partir da mensagem. | A equipe confere as partes e confirma a qual caso o ofício pertence. |
| Abertura | Após a liberação, o Cadastro atualiza a planilha e o Arquivo guarda o original no Drive. | A IA não decide se o escritório pode abrir o caso. | O responsável avalia o conflito de interesses, decide sobre a abertura e define os acessos. |
| Prazos | O agente encaminha a revisão, registra datas validadas e envia alertas. | Destaca trechos do ofício, indica a página e sugere datas. Sinaliza informações ausentes. | A controladoria confere as fontes e valida ou corrige cada prazo. |
| Minuta | A Assistência seleciona o modelo do escritório e registra cada versão. | Redige uma proposta de recomendação com os dados autorizados e aponta lacunas. | O advogado revê texto, anexos e destinatários. Aprova ou pede ajustes. |
| Envio | A Secretaria confere a autorização, envia a versão aprovada e registra o comprovante. | O Gemini não tem autorização para enviar mensagens. | O advogado autoriza a versão exata. A equipe acompanha a providência. |



#### Como acompanhar o trabalho

O painel e o escritório virtual mostram a mesma fila. Avisos pelo Google Chat, por e-mail ou pela própria plataforma indicam quem precisa agir. Pelo Gemini, a equipe pode consultar tarefas e o gestor pode pedir um resumo das carteiras autorizadas.


### O caminho de um novo ofício

Em geral, o ofício chega pelo Gmail. A equipe decide se o caso pode ser aberto, quais prazos valem e qual versão da resposta pode seguir para o cliente.

```mermaid
flowchart TD
  A["ARCO • Recepção confere a entrada"] --> L["Gemini • Sugere as partes e a referência"]
  L --> B{"Responsável libera a abertura?"}
  B -->|Não| C["Caso bloqueado"]
  B -->|Sim| D["ARCO • Cadastro e Arquivo abrem o caso"]
  D --> E["Gemini • Sugere prazos com as fontes"]
  E --> F{"Controladoria valida os prazos?"}
  F -->|Não| G["Equipe confere outra fonte"]
  G --> F
  F -->|Sim| H["Gemini • Prepara a minuta"]
  H --> I{"Advogado aprova a versão?"}
  I -->|Ajustes| H
  I -->|Sim| J["ARCO • Secretaria confere e envia"]
  J --> K["Envio confirmado • Registrar recibo e providência"]
  classDef regras fill:#E1F2EB,stroke:#146756,color:#146756
  classDef ia fill:#EEE9FC,stroke:#604291,color:#604291
  classDef equipe fill:#FFF0D5,stroke:#854B10,color:#854B10
  class A,D,J,K regras
  class E,H,L ia
  class B,C,F,G,I equipe
```

**Durante a fase de testes, o envio e ações que impactam o cliente real são simulados.** Para enviar pelo Gmail, o escritório precisa liberar o envio assistido e o advogado deve aprovar cada mensagem.


### Consultas e relatórios sempre que quiser

O gestor escolhe o período e a carteira, faz perguntas ao Gemini e pede um relatório sob demanda. Na mesma conversa, pode mudar o período ou detalhar uma pendência.

*Exemplo fictício • Carteira Google • 15 de junho de 2027, às 9h30 • Somente leitura*

**Gestor**  Quantos ofícios e casos de 8 a 14 de junho? Compare com a semana anterior.

**Gemini**  De 8 a 14 de junho, recebemos **25 ofícios** referentes a **22 casos distintos**. Cada caso conta uma única vez por período, mesmo que receba vários ofícios.

| Indicador | 01 a 07/06 | 08 a 14/06 | Variação |
| --- | --- | --- | --- |
| Ofícios recebidos | 20 | 25 | +25,0% |
| Casos distintos | 18 | 22 | +22,2% |

**Gestor**  Desses ofícios, quantos ainda estão em aberto hoje?

**Gemini**  **5 ofícios** seguem em aberto. Dois aguardam retorno do cliente, dois estão em revisão jurídica e um aguarda validação de prazo.

**Gestor**  Prepare um resumo para a reunião de sócios de hoje. O que merece atenção?

**Gemini  /  Resumo para os sócios, 15 de junho, 9h30**  Dos 25 ofícios recebidos de 8 a 14 de junho, **20 foram concluídos (80%)**. A prioridade de hoje é validar o prazo pendente e acompanhar os dois pedidos que aguardam resposta do cliente.

*Fonte  /  Registros do ARCO na Carteira Google. O gestor pode conferir os 5 ofícios em aberto.*

Exemplo com dados fictícios. O ARCO restringe a consulta às carteiras autorizadas. O gestor pode conferir os registros de origem antes de compartilhar o resumo.



### Como os dados serão protegidos

O escritório definirá quem pode abrir cada caso e quais documentos a IA pode ler. A equipe testará as permissões antes de usar dados reais.

> **IA restrita à conta Google do escritório.** Só serão usados modelos Gemini autorizados pelo escritório em sua conta corporativa. Se o acesso falhar, o trabalho seguirá manualmente, sem trocar de conta ou de provedor.

#### Onde ficam as informações

| Ambiente | O que será tratado | Quem controla o acesso |
| --- | --- | --- |
| Google Workspace | Os e-mails permanecerão no Gmail e os originais nas pastas do Google Drive do escritório. | O administrador autorizará caixas e pastas. O ARCO verificará a permissão de cada pessoa. |
| Plataforma ARCO no Microsoft Azure | A plataforma registrará tarefas, prazos, responsáveis, versões e decisões. | Haverá isolamento lógico entre escritórios e restrição de acesso por carteira, função e caso. |
| Gemini do escritório | Só o conteúdo necessário e autorizado seguirá para o modelo. Uma carteira poderá operar sem IA. | A TI definirá os modelos e as credenciais. Consultas e relatórios não revelarão o teor dos documentos. |

#### Criptografia e proteção de longo prazo

**Dados armazenados.** A aplicação usará AES-256-GCM para proteger os campos que exigirem criptografia, como as credenciais. As chaves ficarão em um cofre separado, com controles de acesso.

**Dados em trânsito.** Para proteger o sigilo de longo prazo, nas conexões compatíveis o ARCO usará TLS 1.3 com troca de chaves híbrida. Essa combinação reúne a técnica convencional X25519 e o mecanismo pós-quântico ML-KEM-768, definido pelo NIST no padrão FIPS 203.

[Referência técnica   /   NIST FIPS 203, padrão ML-KEM](https://csrc.nist.gov/pubs/fips/203/final)


#### Como o escritório poderá verificar os controles

Uma pessoa sem acesso à carteira não deverá localizar o caso no painel, na busca ou no assistente. Os testes incluirão a revogação do acesso ao Gemini e a retomada manual.

O acesso de suporte será temporário, justificado e registrado. As partes definirão os prazos de guarda, a exportação do histórico e o descarte dos dados ao término do serviço.




## Roadmap de implantação

### Da primeira reunião à operação

Com início em 11/01/2027, o plano prevê 18 semanas de implantação. A operação começa em 10/05 e a mensalidade e o suporte, em 17/05.

#### Calendário de implantação em 2027

| Etapa | Semana e período | O que a equipe fará |
| --- | --- | --- |
| 1. Alinhamento inicial | Semana 1<br/>11/01 a 17/01 | Reunir a controladoria e a TI, definir responsáveis e solicitar os acessos necessários. |
| 2. Discussão do fluxo | Semanas 1 e 2<br/>11/01 a 24/01 | Mapear e documentar decisões, prazos e exceções a partir de ofícios anonimizados. |
| 3. Documentação e validação | Semana 3<br/>25/01 a 31/01 | Revisar o fluxo, as regras e os testes com o escritório. Obter a aprovação do plano. |
| 4. Implementação inicial | Semanas 4 a 9<br/>01/02 a 14/03 | Configurar pastas, planilhas, avisos e telas. Simular o fluxo completo, inclusive o envio. |
| 5. Treinamento | Semana 9<br/>08/03 a 14/03 | Na última semana de implementação, praticar a revisão de prazos e minutas e a retomada manual. |
| 6. Piloto (testes e homologação) | Semanas 10 a 13<br/>15/03 a 11/04 | Executar os testes em paralelo ao fluxo manual oficial e corrigir as falhas identificadas. |
| 7. Refinamentos | Semanas 14 e 15<br/>12/04 a 25/04 | Concluir os ajustes e repetir os testes afetados com a equipe do escritório. |
| Margem do cronograma | Semanas 16 e 17<br/>26/04 a 09/05 | Reservar duas semanas para eventuais pendências de acesso, correções ou validação final. |
| 8. Entrada em operação | Semana 18<br/>10/05 a 16/05 | Após o aceite, acompanhar a primeira carteira. O envio assistido exige autorização separada. |
| 9. Recorrência e suporte | Semana 19<br/>A partir de 17/05 | Iniciar a mensalidade, o suporte e a manutenção. Avaliar os resultados após o primeiro mês de uso. |

> **Entregas parciais.** Ao longo do projeto, a equipe do ARCO liberará automações por etapas. O escritório e a equipe do projeto avaliarão cada automação em conjunto e definirão as prioridades e as datas de liberação.

#### O que solicitar à TI na primeira semana

A TI orientará a ativação das APIs no Google Cloud, as permissões no Google Workspace e o acesso ao Gemini pelo Google AI Studio ou pelo Vertex AI, conforme a política do escritório.

A equipe confirmará o escopo e os acessos antes de implementar o fluxo.


#### Compromissos para iniciar

O escritório indicará uma pessoa da controladoria com disponibilidade semanal, um responsável de TI e quem assinará o aceite. Fornecerá exemplos anonimizados, autorizações do Google Workspace e acesso ao Gemini da conta do escritório.

O escritório receberá implantação assistida e prioridade na avaliação de melhorias. A equipe do projeto poderá reutilizar o modelo geral do fluxo. Dados, textos, regras e calendários do escritório permanecerão exclusivos. Qualquer divulgação do caso dependerá de autorização expressa.



## Valor para o escritório e investimento

### O que o ARCO entrega ao escritório?

No início desta proposta, vimos que a rotina de ofícios exige segurança operacional: nenhum ofício pode ficar sem responsável e cada prazo precisa ser conferido na fonte. As seções anteriores mostraram como o ARCO organiza essas conferências.

O tempo poupado é o ganho mais fácil de medir, mas não é o principal. O maior valor está nessa segurança operacional e no que vem com ela: menor exposição a riscos financeiros e uma visão gerencial do que está pendente antes que vire problema.

#### Segurança operacional: uma segunda camada de controle

O ARCO acompanha cada ofício do início ao fim e avisa quando algo sai do roteiro.

| Momento | O que o ARCO faz |
| --- | --- |
| Na entrada | Monitora a caixa de e-mail e aponta os documentos ainda sem tratamento. |
| Nos prazos | Indica a fonte de cada data para a conferência da controladoria e envia alertas progressivos até o vencimento. |
| Nas urgências | Avisa o substituto quando o responsável não confirma a urgência no intervalo combinado. |
| Com o cliente | Mostra as providências que ainda aguardam retorno do cliente. |
| No envio | Registra a aprovação, a versão enviada e o comprovante. |

> **A responsabilidade continua com a equipe jurídica.** O ARCO alerta e registra. A validação dos prazos e o protocolo seguem com as pessoas habilitadas.

#### Riscos financeiros: menor exposição a multas e penalidades

Um prazo perdido pode gerar multa, penalidade contratual ou desgaste na relação com o cliente. Com alertas antecipados e escalonamento, o escritório reduz a chance de que uma falha operacional chegue a esse ponto.

Durante o piloto, a equipe contará as urgências sem confirmação, os alertas que exigiram intervenção e os prazos corrigidos antes do vencimento. Esses números mostrarão quantas situações de risco o ARCO ajudou a identificar a tempo.

#### Inteligência gerencial: visão sobre as carteiras

Os sócios passam a acompanhar a operação com dados, sem depender de levantamentos manuais.

| Uso | Como o escritório pode aplicá-lo |
| --- | --- |
| Gestão da carga de trabalho | Comparar pendências por responsável e tempo de espera em cada etapa. Redistribuir o trabalho antes que os atrasos se acumulem. |
| Prestação de contas | Mostrar ao cliente quantos ofícios chegaram, quantos foram concluídos e quais dependem de informações dele. |
| Crescimento da carteira | Usar o histórico de volume, urgências e tempo por ofício para estimar a capacidade da equipe e embasar a negociação de honorários. |


#### Outros benefícios

| Benefício | O que muda para o escritório |
| --- | --- |
| Rastreabilidade | Decisões, aprovações, documentos e comunicações ficam registrados com o responsável. É possível conferir quem aprovou cada envio, quais arquivos foram anexados e quem eram os destinatários. |
| Continuidade da equipe | Férias, afastamentos e trocas na equipe não interrompem o trabalho. Quem assume encontra o histórico das decisões e segue o mesmo roteiro de conferência. |
| Padronização | Os procedimentos internos do escritório são aplicados da mesma forma em todos os ofícios. |
| Escalabilidade | A equipe pode absorver novos clientes e volumes maiores sem crescer na mesma proporção. |
| Qualidade percebida pelo cliente | Respostas mais rápidas, relatórios organizados e prestação de contas a qualquer momento. |
| Segurança da informação | Acesso restrito por carteira e tratamento controlado dos documentos sigilosos, como descrito em "Como os dados serão protegidos". |
| Atualização tecnológica | Melhorias de IA incorporadas ao fluxo sem uma equipe própria de desenvolvimento, como descrito em "Por que o serviço é mensal?". |

### Quanto tempo o ARCO libera?

A equipe faz a triagem de cerca de **200 e-mails por mês**, dos quais resultam cerca de **100 ofícios**. Com o ARCO, cada ofício passa a exigir 26 minutos de trabalho, em vez de 56. Os tempos são estimativas, incluem a revisão humana e excluem a espera por respostas externas.

| Atividade | Quem executa | Hoje | Com o fluxo | Ganho |
| --- | --- | --- | --- | --- |
| Conferir a entrada e localizar o caso | Apoio | 8 min | 4 min | 4 min |
| Atualizar a planilha e organizar a pasta | Apoio | 10 min | 3 min | 7 min |
| Revisar os prazos e suas fontes | Advogado | 12 min | 7 min | 5 min |
| Preparar e revisar a recomendação | Advogado | 20 min | 10 min | 10 min |
| Registrar o envio e a providência | Apoio | 6 min | 2 min | 4 min |
| Total por ofício | **Equipe** | **56 min** | **26 min** | **30 min** |

**50 h** liberadas por mês | **25 h** de trabalho jurídico | **25 h** de apoio



### Investimento e condições comerciais

**R$ 28.000** implantação completa | **R$ 4.000** por mês de operação (após o fim da implantação)

Se o escritório decidir encerrar após a definição do fluxo, fica com o plano e paga apenas os R$ 5.000.

#### Pagamento por etapa

| Marco | Valor | Quando pagar |
| --- | --- | --- |
| Definição do fluxo | R$ 5.000 | Na contratação das etapas 1 a 3. |
| Aprovação do plano | R$ 8.000 | Quando o escritório autorizar a implementação. |
| Simulação completa | R$ 8.000 | Na entrega do fluxo para testes com a equipe. |
| Aceite do piloto | R$ 7.000 | Na aprovação do piloto pelo escritório. |
| Assinatura mensal | R$ 4.000/mês | A partir da etapa 9, prevista para 17/05/2027. |

A implantação cobre as etapas 1 a 8. As 12 mensalidades somam **R$ 48.000**. O preço mensal proposto vale por 12 meses a partir do início da assinatura.

#### Por que o serviço é mensal?

A assinatura cobre hospedagem, suporte, correções e acompanhamento das conexões com o Google. Sem esse serviço, o escritório precisaria assumir ou contratar a manutenção após a entrega.

**Os sistemas de IA evoluem quase toda semana.** O ARCO incorpora continuamente as novidades do Gemini e dos frameworks agênticos. O escritório autoriza as atualizações, que entram no fluxo contratado sem exigir um novo projeto.

Novos fluxos e integrações terão orçamento separado. Antes da contratação, as partes definirão os prazos de suporte, os critérios de reajuste e as condições de encerramento.

> Por um investimento mensal comparável ao custo de incorporar um profissional de apoio à equipe, o escritório passa a contar com uma **estrutura permanente de segurança operacional, controle de prazos, rastreabilidade e inteligência gerencial**, disponível para toda a equipe e continuamente atualizada para acompanhar a evolução da inteligência artificial.

**Próximo passo.** Contratar as etapas 1 a 3 e agendar a reunião inicial com a controladoria e a TI.
