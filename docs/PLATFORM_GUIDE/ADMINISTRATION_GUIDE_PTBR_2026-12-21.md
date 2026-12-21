# Configuração do escritório

Para o administrador e o gestor de configuração do escritório no Andar 42. Aqui você convida pessoas, decide o que
cada uma pode fazer, cria os projetos e as carteiras em que o trabalho acontece e dá nome às mesas.

Para abrir, clique em **Configuração**, na barra de áreas abaixo do topo. Ela só aparece para o administrador do
escritório e para o gestor de configuração. Ao entrar no Andar 42, o administrador escolhe entre **Configuração** e
**Escritório**; o gestor de configuração vai direto para a configuração.

A configuração abre com cartões agrupados em **Pessoas**, **Escritório**, **Conexões e IA** e **Acompanhamento**. Cada cartão abre a sua
seção, e o menu ao lado leva às outras.

## Os papéis

Cada pessoa recebe um ou mais papéis. O administrador do escritório e o gestor de configuração valem para o
escritório inteiro; os outros papéis valem para um projeto, ou só para uma carteira dele.

| Papel | Vale para | O que faz |
| --- | --- | --- |
| Administrador do escritório | O escritório inteiro | Convida pessoas, dá e tira papéis, cria projetos e carteiras, e vê todos os casos. |
| Gestor de configuração | O escritório inteiro | Configura o escritório sem ver o trabalho: pessoas, conexões, chaves, projetos e mesas. |
| Administrador do projeto | Um projeto | Cuida de um projeto e das suas carteiras. |
| Operador | Um projeto ou uma carteira, e uma função | Faz o trabalho de uma função, por exemplo a controladoria. |
| Aprovador externo | Um projeto ou uma carteira | Aprova o que lhe for pedido, sem ver o resto. |
| Auditor | Um projeto | Acompanha o que acontece no projeto. |

Quem não tem papel nenhum entra no Andar 42, mas não vê dados de nenhum projeto.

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
explica: os papéis são os da plataforma e não se criam nem se mudam ali.

- **Papéis de acesso.** Clique num papel para ver um diagrama com o que ele vê e faz em cada área (pessoas,
  projetos e fluxos, conexões, acompanhamento, trabalho do escritório), cada ação marcada como **Vê**, **Altera**
  ou **Decide**, e quem tem o papel.
- **Funções de cada projeto.** Clique numa função (controladoria, conflitos, redação, aprovador externo) para ver as
  tarefas que ela decide, em que mesa, e o que o fluxo faz depois de cada decisão e em que ferramenta: Drive,
  Planilhas, Docs, Gmail, o modelo de IA do escritório ou o próprio Andar 42. O envio por Gmail aparece como **só com
  aprovação**.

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

## Projetos e carteiras

Em **Projetos**, escolha o modelo (hoje, **Ofícios e controladoria**), dê um nome e um identificador ao projeto e
clique em **Novo projeto**. O identificador usa letras minúsculas, números e hífen, por exemplo `oficios-2027`.

Dentro de cada projeto, **Nova carteira** cria uma carteira. Um papel dado numa carteira só vale para ela; dado no
projeto, vale para todas as carteiras dele.

## O nome das mesas

Em **Mesas**, cada mesa do projeto mostra o nome que aparece no escritório. Troque o nome e clique em **Salvar** ao
lado dele, por exemplo para chamar a Controladoria de "Prazos e controle". Só o nome muda: as tarefas, os papéis e o
fluxo da mesa continuam os mesmos. Quando o nome é diferente do modelo, o nome do modelo aparece embaixo; salvar o nome
do modelo de novo volta ao original. O nome tem até 40 caracteres.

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

Se a chave for recusada ou a cota acabar, a seção mostra o estado **Com problema** e o motivo. Enquanto isso, nada para:
as tarefas que usariam o modelo seguem pelo caminho manual (as datas e a minuta são preenchidas por uma pessoa).

## O modelo de resposta

A minuta de cada resposta é uma cópia de um documento do Google Docs do escritório, com marcas como `{{processo}}`,
`{{orgao}}`, `{{numero_oficio}}`, `{{pedido}}`, `{{prazo}}`, `{{data_protocolo}}` e `{{codigo}}` onde os valores
entram. O documento precisa estar compartilhado com a conta operadora do Andar 42. Informe o identificador dele em
**Google Workspace**, no campo **Documento modelo da resposta**. Sem ele, quem redige escreve cada resposta à mão.

## A saúde do projeto

Em **Saúde**, na barra de áreas (ou no cartão da configuração), o administrador do escritório, o gestor de
configuração e o administrador de cada projeto veem o que está parando o trabalho do projeto, por quê e quem pode
resolver. O gestor de configuração vê os mesmos problemas, sem o código dos casos:

- **Cada conexão com o Google Workspace:** se está funcionando, a última chamada bem-sucedida, quando o canal de
  notificações expira, a última notificação e a mais antiga ainda pendente.
- **A chave do modelo de IA:** se foi cadastrada e se funciona.
- **Trabalho parado:** execuções suspensas (a conexão de que precisam não está disponível) ou com falha, avisos que
  não foram entregues nem por Chat nem por e-mail, e envios cujo resultado não se sabe.

Cada problema diz **quem age**: o administrador do escritório, o do projeto ou o papel da tarefa que resolve o caso
(por exemplo, a controladoria confirma um envio incerto). O administrador do escritório vê também, para cada execução
parada, o caminho dela no fluxo (**Ver o caminho no fluxo**).

**Pausar.** O botão **Pausar** de uma conexão, ou **Pausar o projeto**, para tudo o que depende dela: nada é lido do
Workspace e nenhuma ação é executada; as execuções esperam suspensas. **Retomar** volta ao normal, e cada execução
segue de onde parou. Toda pausa e retomada fica na trilha.

## Assistentes de IA

As pessoas do escritório podem conectar um assistente de IA (por exemplo, o Gemini) para ler o próprio trabalho no
Andar 42. Em **Assistentes de IA**, o administrador ou o gestor de configuração escolhe quais assistentes permite. Sem a
permissão, ninguém do escritório consegue conectá-lo. **Retirar a permissão** corta o acesso do assistente na hora,
para todos.

O assistente só lê, com o acesso de quem o conectou: nunca decide, aprova nem envia. A equipe de implantação cadastra
na plataforma os assistentes disponíveis.

## O que fica registrado

Cada convite, revogação, mudança de papel, desativação, projeto, carteira, nome de mesa, pausa e permissão de
assistente fica na trilha de auditoria do escritório, com quem fez, quando e de onde. A trilha não guarda senhas nem chaves.

Para consultá-la, abra o cartão **Trilha de auditoria**, em Acompanhamento. Cada linha diz quando aconteceu, quem fez
(com o avatar da pessoa; os passos do próprio Andar 42 aparecem com o robô), o que foi feito, sobre o quê (um evento
de um caso leva à página do caso) e de onde veio. A lista começa pelo mais recente; filtre pelo tipo de evento ou a
partir de uma data, e use **Carregar mais** para ver os anteriores.

O gestor de configuração vê só os eventos de configuração: entradas, pessoas, convites, papéis, projetos, mesas,
conexões, chaves e assistentes. Nada ligado a um caso aparece para ele.
