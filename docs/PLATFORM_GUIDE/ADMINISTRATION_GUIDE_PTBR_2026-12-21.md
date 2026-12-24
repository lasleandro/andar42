# Configuração do escritório

Para o administrador e o gestor de configuração do escritório no Andar 42. Aqui você convida pessoas, decide o que
cada uma pode fazer, cria as carteiras em que o trabalho acontece e ajusta as palavras que o escritório usa.

Para abrir, clique no nome do escritório, no topo, e escolha **Configuração do escritório**. O item só aparece para
o administrador do escritório e para o gestor de configuração. Ao entrar no Andar 42, o administrador escolhe entre
**Configuração do escritório** e **Escritório**; o gestor de configuração vai direto para a configuração.

A configuração abre com cartões agrupados em **Pessoas**, **Escritório**, **Conexões e IA** e **Acompanhamento**. Cada cartão abre a sua
seção, e o menu ao lado leva às outras.

## Os papéis

Os papéis desta configuração são **papéis no escritório**: valem só neste escritório. Eles não se confundem com o
papel na plataforma (o operador da Kognita, que cria e suspende escritórios), que nenhum escritório vê nem dá.

Cada pessoa recebe um ou mais papéis. O administrador do escritório e o gestor de configuração valem para o
escritório inteiro; os outros papéis valem para um projeto, ou só para uma carteira dele.

| Papel | Vale para | O que faz |
| --- | --- | --- |
| Administrador do escritório | O escritório inteiro | Convida pessoas, dá e tira papéis, cria projetos e carteiras, e vê todos os casos. |
| Gestor de configuração | O escritório inteiro | Configura o escritório sem ver o trabalho: pessoas, conexões, chaves, carteiras, nomes e rótulos, mesas. |
| Administrador do projeto | Um projeto | Cuida de um projeto e das suas carteiras. |
| Operador | Um projeto ou uma carteira, e uma função | Faz o trabalho de uma função, por exemplo a controladoria. |
| Aprovador externo | Um projeto ou uma carteira | Aprova o que lhe for pedido, sem ver o resto. |
| Auditor | Um projeto | Acompanha o que acontece no projeto. |

Quem não tem papel nenhum entra no Andar 42, mas não vê dados de nenhum projeto.

Quem participa de mais de um escritório cai, depois de entrar, na tela **Escritórios**, que lista cada um com os
papéis da pessoa nele; **Abrir** leva à página inicial do escritório escolhido. A mesma tela abre pelo nome do
escritório, no topo da página, em **Ver todos os escritórios**. Como os papéis valem só no seu escritório, a página
inicial pode mostrar cartões diferentes em cada um: por exemplo, **Configuração do escritório** só aparece onde a
pessoa é administradora do escritório ou gestora de configuração. Quando um escritório ainda não tem projeto para a
pessoa, o Painel, o Escritório e os Eventos mostram o link **Ver todos os escritórios**, que leva à mesma tela.

**O gestor de configuração** é para quem cuida da instalação, em geral a TI do escritório. Ele não vê casos, tarefas,
minutas, prazos nem o escritório. Na saúde do projeto, vê os problemas sem o código dos casos, e na trilha, só o que
diz respeito à configuração. Ele dá aos colegas os papéis dos projetos, mas não pode dar o papel de administrador,
mudar o próprio acesso nem mexer no acesso de um administrador: isso fica com o administrador do escritório.

As pessoas fazem o seu trabalho no [painel](PANEL_GUIDE_PTBR_2026-12-21.md). No modelo de ofícios:

| Papel no projeto | Recebe |
| --- | --- |
| Operador da função `controladoria` | Triagens, confirmação de prazos, avisos de prazo e conciliação de envios. |
| Operador da função `conflitos` | Verificações de conflito. |
| Operador da função `redacao` | As minutas a redigir. |
| Aprovador externo | A revisão e a aprovação de cada envio. |
| Administrador do projeto | Os avisos que ninguém da controladoria registrou a tempo. |
| Auditor | A consulta aos casos, com a reconstrução de cada envio. |

Quem redige uma minuta não pode aprovar o envio dela: dê esses dois papéis a pessoas diferentes.

### A página Papéis

**Papéis**, no grupo Pessoas da configuração, explica o que cada papel permite antes de você dá-lo a alguém. Ela só
explica: os papéis no escritório vêm do Andar 42 e não se criam nem se mudam ali.

- **Papéis no escritório.** Clique num papel para ver um diagrama com o que ele vê e faz em cada área (pessoas,
  projetos e fluxos, conexões, acompanhamento, trabalho do escritório), cada ação marcada como **Vê**, **Altera**
  ou **Decide**, e quem tem o papel.
- **Funções de cada projeto.** Clique numa função (controladoria, conflitos, redação, aprovador externo) para ver as
  tarefas que ela decide, em que mesa, e o que o fluxo faz depois de cada decisão e em que ferramenta: Drive,
  Planilhas, Docs, Gmail, o modelo de IA do escritório ou o próprio Andar 42. O envio por Gmail aparece como **só com
  aprovação**. Em **Quem tem**, ao lado das pessoas, aparecem os agentes que sentam na mesma estação da sala,
  marcados como agentes.

Abaixo de cada diagrama, a mesma informação vem em texto. Na página **Membros**, clique num papel de uma pessoa para
abrir a página dele.

## Convidar uma pessoa

1. Abra **Convites**.
2. Escreva o e-mail da conta Google da pessoa.
3. Escolha o papel que ela recebe ao entrar. Desmarque **Dar um papel no convite** para convidá-la sem papel e dar os
   papéis depois.
4. Clique em **Convidar**.

O Andar 42 ainda não envia e-mail de convite: avise a pessoa de que ela já pode entrar com a conta Google. O convite
vale por 14 dias e deixa de valer quando ela entra pela primeira vez. Enquanto estiver pendente, você pode clicar em
**Revogar** para cancelá-lo.

Se o clique em **Convidar** falhar por falta de conexão, clique de novo: o Andar 42 reconhece a repetição e não cria
dois convites.

## Membros e papéis

**Membros** lista quem já entrou no escritório, com os seus papéis.

- **Adicionar papel** dá mais um papel à pessoa.
- O **x** ao lado de um papel o remove. O último papel de administrador do escritório não pode ser removido, para que
  o escritório nunca fique sem administrador.
- O botão **Ativo / Inativo** desativa ou reativa o acesso da pessoa. A desativação vale na hora, em todas as sessões
  dela. Você não pode desativar o seu próprio acesso.

### Profissão e senioridade

Abaixo dos papéis de cada pessoa, escolha a **profissão** e a **senioridade** dela nas listas do escritório. A escolha
é salva na hora. Esse perfil só descreve a pessoa, na sala e na equipe: não dá nem tira nenhum acesso, e não muda
quem decide as tarefas. Cada escritório tem o seu: a mesma pessoa pode ser advogada num escritório e consultora em
outro.

### Mudar uma pessoa de estação na sala

Na sala do escritório, cada pessoa senta na estação da sua função. Como administrador do escritório, você muda a
função de alguém pela própria sala:

1. Arraste o personagem da pessoa até outra estação; o título da estação de destino se destaca. Ou clique na mesa
   dela e use **Mover para…**, que lista as estações em que ela ainda não está.
2. Uma confirmação diz a mudança em palavras, por exemplo "Ana Lima deixa a função Controladoria e passa para
   Redação, no projeto Ofícios", e o que acontece com as tarefas. Ela avisa quando a pessoa ficaria em duas estações
   que devem ficar separadas (quem redige a resposta e quem aprova o envio) ou quando a estação de origem ficaria sem
   ninguém. São avisos: a decisão é sua. Mesmo assim, o fluxo continua recusando, caso a caso, que alguém aprove a
   própria minuta.
3. Clique em **Mover**. Nada muda antes disso; **Cancelar** desiste.

A mudança troca o papel da pessoa de uma vez, no mesmo projeto e na mesma carteira, e fica na trilha. As tarefas
que estavam com ela e que ela não pode mais decidir voltam para a fila do departamento, e cada uma ganha um evento
dizendo por quê. Só o
administrador do escritório muda pessoas de estação; o gestor de configuração e os demais não veem como arrastar. Os
agentes não mudam de estação assim: o lugar deles segue as etapas que executam, e só uma nova versão do fluxo o muda.

### Atribuir e reatribuir tarefas

Cada tarefa tem um departamento (a função que a decide) e uma pessoa. O Andar 42 escolhe a pessoa sozinho: quem já
acompanha o caso na mesma função, ou, se ninguém acompanha, a tarefa espera na fila do departamento até alguém
clicar em **Assumir** (veja o [guia do painel](PANEL_GUIDE_PTBR_2026-12-21.md#com-quem-está-cada-tarefa)).

Como administrador do escritório, ou do projeto, você pode passar uma tarefa para outra pessoa, por exemplo nas
férias ou numa licença de alguém:

1. Abra a página do caso.
2. No **próximo passo**, escolha a pessoa em **Atribuir a**. A lista traz só quem pode decidir a tarefa: quem tem a
   função no projeto e na carteira do caso, sem quem redigiu a minuta, quando a tarefa é a aprovação do envio.
3. A tarefa passa na hora para a pessoa escolhida.

Cada atribuição fica registrada: na trilha de atividades, com quem atribuiu, e na vista **Eventos**, em palavras
("Bia Souza passou “Revisar e aprovar o envio” para Ana Lima"). Quem não administra o escritório nem o projeto não
atribui tarefas a outras pessoas; pode só assumir as que esperam na fila de uma função sua. Remover um papel ou
desativar uma pessoa também devolve as tarefas dela à fila.

## Projetos e carteiras

Os projetos são instalados pela **equipe Andar 42**: ela monta o modelo do trabalho do escritório, instala no
escritório, atualiza quando há uma versão nova e, se preciso, desfaz uma atualização. O escritório não precisa fazer
nada técnico. Em **Projetos**, cada projeto mostra o modelo e a versão instalada, a situação (por exemplo **Aguardando
conexão**, quando a versão precisa de uma conexão que o escritório ainda não fez, com o que falta) e o **Histórico da
instalação**: cada instalação, atualização ou atualização desfeita, com a data e a observação da equipe. Cada passo
também fica na trilha de auditoria, como "Equipe Andar 42 · e-mail de quem fez", e os administradores recebem um aviso.

Dentro de cada projeto, **Nova carteira** cria uma carteira. Um papel dado numa carteira só vale para ela; dado no
projeto, vale para todas as carteiras dele.

**Quanto uma pessoa confere.** Quando o modelo do projeto permite que uma regra decida uma tarefa (por exemplo,
aceitar os valores de uma nota fiscal lidos sem dúvida pelo modelo de IA), o projeto mostra essa tarefa com a lista
**Uma pessoa confere**: **Sempre**, **Só quando houver dúvida** ou **Nunca**, entre as opções que o modelo permite.
Ao lado, os números: quantas foram decididas pela regra, quantas por uma pessoa, e quantas a regra aceitou e uma
pessoa corrigiu depois. Se as correções aumentarem, volte para **Sempre**. A mudança vale para as tarefas abertas
depois dela e fica na trilha de auditoria. Uma aprovação de pagamento ou de envio só é dada por regra abaixo de um
limite que o escritório define nas regras do projeto, e nunca é recusada por regra.

**Qual modelo cada etapa usa.** Quando o modelo do projeto pede perfis de IA (por exemplo, um rápido para classificar
mensagens e um preciso para ler notas), escolha, para cada perfil, um dos modelos cadastrados na aba **Modelo de IA**,
ou deixe o padrão do escritório. Abaixo aparece o gasto de cada etapa nos últimos 30 dias: chamadas e tokens, por
modelo, para saber se o modelo escolhido vale o que custa. A escolha fica na trilha de auditoria.

## Nomes e rótulos

Em **Nomes e rótulos**, o escritório troca as palavras que o modelo usa pelas suas: "a notificação" em vez de "o
ofício", "Financeiro" em vez de "Controladoria", um nome de mesa, o texto de um botão de decisão. Estão agrupadas em
**Projeto** (o nome do projeto), **Termos**, **Funções**, **Mesas**, **Decisões**, **Situações** e **Marcos**. Cada
campo mostra a palavra do modelo; para voltar a ela, use o botão **Voltar a** ao lado do campo. O quadro
**Como fica** mostra duas frases reais com as palavras novas antes de salvar. **Salvar** grava só o que mudou.

Só as palavras mudam: as tarefas, os papéis e os fluxos continuam os mesmos, e os nomes da plataforma (Painel,
Escritório) não mudam. A troca vale para o idioma da tela em que foi feita, exceto o nome de uma mesa, que vale para
todos. Cada palavra tem de 1 a 60 caracteres; onde o modelo usa um artigo ("o ofício"), a palavra nova também começa
com um ("a notificação"). A troca aparece logo nas telas, nos eventos (inclusive os antigos) e nas respostas do
assistente de IA, e fica na trilha com a palavra antiga e a nova.

## As mesas

Em **Mesas**, cada mesa do projeto mostra o nome que aparece no escritório (troque-o em **Nomes e rótulos**) e, se a
mesa tem agente, o **perfil do agente**: profissão e senioridade, nas mesmas listas das pessoas. Os agentes aparecem
na sala e na equipe com esse perfil, como as pessoas.

## Perfis da equipe

**Perfis da equipe**, no grupo Pessoas, guarda as listas de profissões e de senioridades do escritório. Um escritório
novo começa com Advogado, Estagiário, Paralegal, Financeiro e Administrativo, e com Júnior, Pleno, Sênior e Sócio.

- Troque o nome de um item no próprio campo: quem já o tem passa a mostrar o nome novo.
- **Incluir em Profissões** (ou em Senioridades) acrescenta um item no fim da lista.
- O **x** tira um item da lista. Um item que alguém (pessoa ou agente) tem não pode sair: mude o perfil dessa pessoa
  ou agente antes.
- Clique em **Salvar** para guardar as duas listas. Cada lista tem até 30 itens, cada nome até 40 caracteres, sem
  repetir.

## As conexões

Em **Conexões e IA**, cada cartão mostra o estado de uma conexão: o Google Workspace (funcionando, só leitura, com
problema, a testar, pausada ou não configurada), o modelo de IA, quantos assistentes de IA estão permitidos e os avisos
pelo Chat. Clique no cartão para abrir a página da conexão.

### Google Workspace

O Andar 42 lê as caixas de entrada e grava no Drive, nas planilhas e no Docs com uma conta de serviço do Google com
delegação no domínio do escritório. O responsável de TI cria a conta de serviço e a delegação no console do Google e
entrega o arquivo da chave (`.json`).

- **Conectar.** Se o projeto ainda não tem conexão, informe a conta operadora (a que grava no Drive, nas planilhas e no
  Docs), as caixas de entrada que o Andar 42 lê, todas do mesmo domínio, e escolha o arquivo da chave. A chave é
  guardada no cofre e nunca aparece de novo.
- **Testar agora** pede ao Google cada permissão, uma de cada vez, para cada conta, sem tocar em dados. A tabela mostra
  o que foi concedido e o que foi negado. Sem leitura, a conexão fica **com problema**; sem as permissões de escrita,
  fica **só leitura**.
- **Pausar** interrompe o uso da conexão: o que precisa dela espera, e o resto continua. **Retomar** volta a usá-la.
- **Trocar a chave** recebe um novo arquivo de chave. A conexão volta a **a testar** e só é usada de novo depois de um
  teste.

Em **Onde o fluxo lê e grava**, informe:

- a pasta do Drive onde ficam as pastas dos casos;
- o documento modelo da resposta (veja "O modelo de resposta");
- a planilha de entrada: o identificador, a aba, a coluna que identifica cada linha, a coluna e o valor que liberam
  uma linha para o Andar 42 e as colunas lidas;
- a planilha de cadastro, onde o Andar 42 escreve uma linha por caso.

Os identificadores estão no endereço de cada arquivo no Drive. As colunas são indicadas uma por linha, como
`reference=Processo`. As planilhas precisam de uma conexão já criada. Cada mudança fica na trilha de auditoria, com o
nome do que mudou.

### Avisos pelo Chat

Os avisos de prazo vão como mensagem direta do app Andar 42 no Google Chat, pela conexão do Workspace. Chegam a quem
tem o app instalado; o administrador do Workspace pode instalá-lo para todos. Para os demais, vão por e-mail. O cartão
mostra **Prontos** quando a conexão do Workspace está funcionando.

## O modelo de IA

O Andar 42 usa o Gemini com a chave do próprio escritório: nenhuma outra chave é usada no lugar dela. Em **Modelo de
IA**, cole a chave de API do Gemini, escolha o modelo e clique em **Salvar chave**. A chave não aparece de novo
depois de salva. **Testar a chave** confirma que ela funciona com o modelo escolhido.

Em **Outros modelos**, cadastre outros modelos do Gemini com a mesma chave (por exemplo, um mais barato e um mais
preciso), para os perfis de IA dos projetos. Cada um tem o seu estado e o botão de testar. O modelo padrão é o
escolhido junto com a chave; um modelo que algum projeto usa num perfil não pode ser removido.

Se a chave for recusada ou a cota acabar, a seção mostra o estado **Com problema** e o motivo. Enquanto isso, nada para:
as tarefas que usariam o modelo seguem pelo caminho manual (as datas e a minuta são preenchidas por uma pessoa).

## O modelo de resposta

A minuta de cada resposta é uma cópia de um documento do Google Docs do escritório, com marcas como `{{processo}}`,
`{{orgao}}`, `{{numero_oficio}}`, `{{pedido}}`, `{{prazo}}`, `{{data_protocolo}}` e `{{codigo}}` onde os valores
entram. O documento precisa estar compartilhado com a conta operadora do Andar 42. Informe o identificador dele em
**Google Workspace**, no campo **Documento modelo da resposta**. Sem ele, quem redige escreve cada resposta à mão.

## A saúde do projeto

No cartão **Saúde** da configuração (ou em **Ver a saúde do projeto**, no escritório), o administrador do escritório, o gestor de
configuração e o administrador de cada projeto veem o que está parando o trabalho do projeto, por quê e quem pode
resolver. O gestor de configuração vê os mesmos problemas, sem o código dos casos:

- **Cada conexão com o Google Workspace:** se está funcionando, a última chamada bem-sucedida, quando o canal de
  notificações expira, a última notificação e a mais antiga ainda pendente.
- **A chave do modelo de IA:** se foi cadastrada e se funciona.
- **Trabalho parado:** execuções suspensas (a conexão de que precisam não está disponível) ou com falha, avisos que
  não foram entregues nem por Chat nem por e-mail, envios cujo resultado não se sabe e, por 7 dias, os resumos por
  e-mail dos **Indicadores** que nenhuma das três tentativas entregou (eles são do escritório, por isso aparecem em
  todos os projetos).

Cada problema diz **quem age**: o administrador do escritório, o do projeto ou o papel da tarefa que resolve o caso
(por exemplo, a controladoria confirma um envio incerto). O administrador do escritório vê também, para cada execução
parada, o caminho dela no fluxo (**Ver o caminho no fluxo**).

**Pausar.** O botão **Pausar** de uma conexão, ou **Pausar o projeto**, para tudo o que depende dela: nada é lido do
Workspace e nenhuma ação é executada; as execuções esperam suspensas. **Retomar** volta ao normal, e cada execução
segue de onde parou. Toda pausa e retomada fica na trilha.

## Assistentes de IA

As pessoas do escritório podem conectar o assistente de IA que usam na web (Gemini Enterprise, Claude ou ChatGPT) para
ler o próprio trabalho no Andar 42. O assistente só lê, com o acesso de quem o conectou: nunca decide, aprova nem envia.
Em **Assistentes de IA**, o administrador do escritório ou o gestor de configuração decide quais podem conectar.

**Ligar e permitir.** Primeiro, ligue os assistentes no escritório (**Assistentes ligados neste escritório**).
Desligados, nenhum conecta nem responde, a partir da próxima pergunta. Ligados, só os que você permitir: cada
assistente tem o seu botão **Permitir**. Ao permitir, o Andar 42 pede que você confirme que entende que as respostas
dadas ao assistente saem da plataforma e ficam guardadas pelo provedor dele (Google, Anthropic ou OpenAI), conforme as
regras desse provedor. A confirmação fica na trilha, com quem confirmou e quando. Retirar a permissão corta o acesso
do assistente na hora, para todos.

**Pessoas e configuração.** Cada assistente abre um painel com:

- **Pessoas conectadas:** quem conectou o assistente e desde quando, com **Desconectar** para cortar o acesso de uma
  pessoa. Ela pode conectar de novo se o assistente continuar permitido.
- **Como conectar:** os valores que cada pessoa cola no assistente, cada um com um botão para copiar.

**Claude e ChatGPT.** Cada pessoa adiciona um conector personalizado com o endereço do servidor MCP e o Client ID que o
painel mostra, e entra com a própria conta do Andar 42. Não há nada a configurar pelo escritório além de permitir.

**Gemini Enterprise.** O Gemini Enterprise é configurado uma vez pelo administrador do Google do escritório, com um
cliente que só vale para este escritório:

1. No painel do Gemini Enterprise, **Emitir o cliente do escritório**. O segredo do cliente aparece uma vez: copie-o
   na hora. Se perder, **Trocar o segredo** emite outro e o anterior deixa de valer.
2. No app do Gemini Enterprise, em **Connected Data Stores**, crie um **Custom MCP Server** e cole o endereço do
   servidor MCP, a Authorization URL, a Token URL, o Client ID, o Client Secret e, em Scopes, `andar42:read` (só esse).
3. Deixe **Enable PKCE Support** e **Use HTTP Basic Authentication** ligados.
4. Clique em **Verify Auth** e entre com a sua conta do Andar 42; depois, ative as ferramentas. Elas só leem, então o
   Gemini não pede confirmação a cada uso.

Daí em diante, cada pessoa do escritório usa o Andar 42 no Gemini Enterprise entrando com a própria conta.
**Revogar o cliente** desliga esse cliente e desconecta todos que o usavam. O painel tem um link para a página de
configuração do Google.

**O que o assistente lê.** As tarefas e os casos que a pessoa vê, os prazos, o histórico e os números dela; a
coordenação lê também os números da equipe. Do caso, só os campos que o modelo permite (no de ofícios: a referência,
o emissor e o número do ofício). Nunca partes, texto de documento, minuta ou e-mail.

## Ferramentas MCP

As ferramentas são o que os assistentes chamam para ler o Andar 42: a fila da pessoa, um caso, o histórico, os
números do escritório e assim por diante. São as mesmas para o Gemini Enterprise, o Claude e o ChatGPT. Em
**Ferramentas MCP**, o administrador do escritório ou o gestor de configuração vê todas elas, agrupadas pelo que leem.
Para cada uma, a página mostra:

- o nome e a descrição, com as palavras que o assistente lê para escolher a ferramenta;
- **Só lê**: nenhuma ferramenta decide, aprova ou envia;
- **Quem usa**: o que a ferramenta permite e os papéis que podem usá-la. Uma pessoa só vê as ferramentas que os
  papéis dela permitem, e cada uma responde só com o que ela já vê na web.

Cada ferramenta tem uma chave, que vale para todos os assistentes do escritório. Desligada, a ferramenta sai da lista
de todos eles a partir da próxima pergunta, e uma chamada a ela é recusada como se não existisse. A página
**Assistentes de IA** mostra quantas estão ligadas, com um link para esta página. Uma ferramenta nova da plataforma
aparece aqui ligada, sem mudança na tela.

## O que fica registrado

Cada convite, revogação, mudança de papel (inclusive a mudança de estação na sala), desativação, instalação ou atualização de projeto pela equipe Andar 42, carteira, troca de nomes e rótulos, mudança de perfil (das listas, de uma pessoa ou de um agente), pausa, permissão de
assistente (com a confirmação de que as respostas saem da plataforma), chave de ferramenta, cliente do Gemini emitido,
trocado ou revogado, assistente desconectado, exportação e resumo por e-mail escolhido, enviado ou não entregue fica
na trilha de auditoria do escritório, com quem fez, quando e de onde. A trilha não guarda senhas nem chaves.

Para consultá-la, abra o cartão **Trilha de auditoria**, em Acompanhamento. Cada linha diz quando aconteceu, quem fez
(com o avatar da pessoa; os passos do próprio Andar 42 aparecem com o robô), o que foi feito, sobre o quê (um evento
de um caso leva à página do caso) e de onde veio. A lista começa pelo mais recente; filtre pelo tipo de evento ou a
partir de uma data, e use **Carregar mais** para ver os anteriores.

Os recados que as pessoas deixam na sala aparecem no tipo **Recados**: quem deixou ou leu, para quem (uma pessoa ou a
mesa de um agente) e quando. O texto do recado nunca vai para a trilha, e quem administra o escritório não lê os
recados deixados para outras pessoas; só os deixados nas mesas dos agentes, como as pessoas da estação.

O gestor de configuração vê só os eventos de configuração: entradas, pessoas, convites, papéis, projetos, mesas,
conexões, chaves e assistentes. Nada ligado a um caso aparece para ele.
