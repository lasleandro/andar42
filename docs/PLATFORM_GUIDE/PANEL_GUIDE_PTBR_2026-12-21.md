# O painel

Para quem faz o trabalho do dia a dia no Andar 42: a controladoria, a verificação de conflitos, quem redige as
respostas e quem aprova o envio. No painel você vê as tarefas e os avisos que esperam por você, entende de onde cada
um veio e decide.

A barra abaixo do topo tem cinco abas: **Início**, **Painel**, **Escritório**, **Rede** e **Eventos**.

- O **Painel** reúne tudo o que é sobre tarefas, em três vistas: **Quadro**, **Lista** e **Indicadores**. A chave logo
  abaixo do título, ao centro, troca de vista, e a aba abre a vista que você usou por último, neste navegador. Ela fica marcada
  também na página de um caso.
- O **Escritório** é a sala onde a equipe trabalha; a **Rede**, quem passa o trabalho a quem; os **Eventos**, o que
  aconteceu, em frases.

Ao trocar de aba, o projeto escolhido vai junto, e a tarefa aberta também, do Painel para o Escritório e de volta. As
abas aparecem para todos que trabalham no escritório; as tarefas que você vê dependem dos seus papéis (veja a
[configuração do escritório](ADMINISTRATION_GUIDE_PTBR_2026-12-21.md)).

## Como o trabalho chega

O Andar 42 lê as caixas de e-mail e a planilha de entrada que o escritório indicou. Cada e-mail novo, e cada linha
liberada na planilha, vira uma **entrada**. Para cada entrada, o Andar 42 procura o caso a que ela pertence:

- Se encontra **um** caso com o mesmo número de processo, vincula a entrada a ele, arquiva o documento na pasta do
  caso e segue sem pedir nada a ninguém.
- Se **não encontra** caso nenhum, abre uma tarefa de **verificação de conflito** antes de criar um caso novo.
- Se fica **em dúvida** (mais de um caso possível, ou só o nome de uma parte que já aparece em outro caso), abre uma
  tarefa de **triagem** para a controladoria.

Nada é escrito no Drive ou na planilha de registro antes de alguém liberar o conflito de um caso novo.

Conforme o modelo do projeto, o Andar 42 também pode ler o e-mail e os anexos antes de procurar o caso, para saber do
que se trata (por exemplo, uma nota fiscal a pagar ou outra mensagem) e seguir o caminho certo. A leitura é feita na
hora e nada do conteúdo é guardado fora do lugar de origem. Quando a leitura fica em dúvida, quem decide é uma pessoa.

## A fila

O **Painel** mostra o trabalho em aberto de dois jeitos, com os mesmos dados e as mesmas ferramentas: o **Quadro** e a
**Lista**. No alto ficam, sempre no mesmo lugar:

- o **projeto**, quando você tem mais de um. Na Lista há também **Todos os projetos**; o Quadro mostra um projeto
  por vez, porque as colunas são as mesas daquele projeto;
- **Toda a equipe / Minhas tarefas**, para quem gerencia: **Toda a equipe** mostra o trabalho de todos, e **Minhas
  tarefas** só o que você pode decidir. Quem gerencia começa em **Toda a equipe**; os outros veem sempre as suas
  tarefas. O navegador lembra a escolha;
- a chave **Quadro / Lista / Indicadores**, abaixo do título, ao centro.

Abaixo vêm três números: as tarefas **Abertas**, as **Atrasadas** e as execuções **Paradas**.

Na primeira visita, quem gerencia abre o Quadro e os outros abrem a Lista; depois o Painel abre na última vista que
você usou. Numa tela estreita, como a de um celular, o Painel abre sempre na Lista.

**A Lista** mostra as tarefas como uma tabela, as que vencem primeiro no alto. Cada linha traz a tarefa e a entrada de onde ela veio, o caso e o processo, a mesa, a
função que a decide, **com quem** ela está (a pessoa, ou **Fila** enquanto ninguém a assumiu), o vencimento e a
situação:

| Marca | Quer dizer |
| --- | --- |
| **Atrasada** | O prazo da tarefa já passou. |
| **Vence em breve** | O prazo termina nas próximas quatro horas. |
| **No prazo** | Ainda há tempo. |
| **Simulação** | O projeto ainda está em simulação: a tarefa é real, mas o Andar 42 só anota o que escreveria no Drive e na planilha. |

**O Quadro** mostra uma coluna por mesa, na ordem do fluxo. O alto de cada coluna traz o estado da mesa (por exemplo
**Livre** ou **Com falha**), o agente que trabalha nela e quantas tarefas ela tem, quantas atrasadas. Dentro da coluna,
as tarefas atrasadas vêm primeiro e depois as que vencem antes. Uma execução parada aparece como um cartão na mesa
onde parou. O trabalho que não pertence a nenhuma mesa fica na coluna **Sem mesa**, que só aparece quando há algo
nela. Os cartões não se arrastam: uma tarefa muda de mesa quando alguém a decide.

Para achar o que importa agora (os filtros e a busca valem para o Quadro e para a Lista, e continuam ao trocar de
um para o outro):

- os **filtros rápidos** mostram só as **Minhas** (as que estão com você), as **Do departamento** (as que esperam na
  fila de uma função sua, sem ninguém), as atrasadas, as que vencem hoje ou as que aguardam aprovação, com quantas há
  em cada um;
- **Buscar nesta lista** procura pelo nome da tarefa, o assunto da entrada, o código do caso, o processo ou a mesa;
- na Lista, clique no título de uma coluna para ordenar por ela, e de novo para inverter;
- na Lista, **Salvar esta visão** guarda os filtros e a ordem com um nome, que aparece em **Minhas visões**. As visões
  ficam neste navegador.

Com um filtro ligado, o alto de cada coluna do Quadro diz quantas tarefas o filtro deixa ver, por exemplo "1 de 2 com
o filtro". Em **Todos os projetos**, a Lista mostra até 500 tarefas; se houver mais, ela avisa, e um filtro ou um
projeto mostra as outras.

Clique numa tarefa, no Quadro ou na Lista, para abri-la ao lado e decidi-la (numa tela menor, ela abre por cima;
**Fechar** volta ao trabalho). O endereço guarda a tarefa aberta, para enviar a um colega.

A fila se atualiza sozinha enquanto a página está aberta. Se um colega decidir uma tarefa antes de você, ela some da
sua fila.

## O escritório

O mesmo trabalho do Painel também pode ser visto como um escritório. Clique em **Escritório**, na barra abaixo do
topo. Cada mesa é uma etapa do trabalho:

| Mesa | O que passa por ela |
| --- | --- |
| **Recepção** | A entrada chega e é triada. |
| **Cadastro** | Verificação de conflito, reserva do código e abertura do caso. |
| **Arquivo** | O documento é arquivado na pasta do caso e registrado na planilha. |
| **Controladoria** | Leitura do ofício e confirmação dos prazos. |
| **Assistência** | A minuta da resposta. |
| **Secretaria** | Revisão, aprovação e envio da resposta. |

Os nomes acima são os do modelo; o escritório pode dar outros nomes às mesas na sua configuração.

O escritório abre como uma **sala**, vista de cima como num mapa: um prédio num jardim, que ocupa a tela toda abaixo
do cabeçalho. A equipe senta por **estação**, cada uma numa sala com a sua cor: Controladoria, Conflitos, Redação e
Aprovação, com a porta para o corredor do meio. Em cada estação, cada pessoa e cada agente tem a sua mesa: as pessoas
com o personagem que escolheram, os agentes como robôs do mesmo tamanho, com o nome sobre a cabeça. O robô verde segue as regras do escritório;
o lilás, o **Leitor**, lê o ofício com o modelo de IA e sugere; um robô cinza está parado. Quem tem duas funções tem
mesa nas duas estações.

Cada **etapa** do fluxo tem uma placa na frente da mesa do seu agente: o nome da etapa e o ícone do estado dela,
**Com falha** (uma execução parou nela), **Aguardando aprovação**, **Aguardando dados** ou **Livre** (o nome do estado
aparece ao passar o mouse). Clicar na placa abre a etapa, com as pessoas, o agente e as tarefas dela. As contagens de
tarefas e de atrasos ficam no **Painel**, no Quadro.

No alto do prédio ficam dois cômodos, um de cada lado do corredor:

- O **data center**, à esquerda, tem um rack para cada sistema de fora com que os agentes do projeto trabalham
  (Gmail, Drive, Planilhas, Docs, o modelo de IA) e um para cada assistente de IA que o escritório liberou (Claude,
  ChatGPT, Gemini Enterprise), um por fornecedor. As luzes do rack dizem o estado da conexão, como na Rede: verdes
  quando ela está ativa, amarelas quando está pausada ou ainda não foi verificada, vermelhas quando falha e cinzas
  quando não há conexão. A placa sobre o rack diz o nome e, ao passar o mouse, o estado.
- A **copa**, à direita, tem mesa, café, água e uma TV com os números do dia (abertas, atrasadas e paradas), os mesmos
  de "Hoje no escritório". O seu personagem pode ir até lá.

**A sala se mexe com o trabalho.** Quando um caso passa de uma etapa para outra, o robô da mesa que o entregou leva a
pasta até a mesa seguinte e volta para o seu lugar. Quando um agente age num sistema de fora (guarda um documento no
Drive, registra a planilha, envia um e-mail, lê o ofício com o modelo), o robô vai até o rack desse sistema, as luzes
do rack correm e ele volta. Se o passo não deu certo, as luzes piscam em amarelo e o robô volta com o balão vermelho.
Um robô de uma execução de simulação anda com a etiqueta "simulação". Quando um assistente de IA consulta o escritório,
as luzes do rack dele correm, sem robô: a consulta vem de fora. Cada movimento é algo que aconteceu de verdade e que
você também vê em **Eventos**; ele aparece alguns segundos depois (a sala lê o trabalho a cada 15 segundos), e
escritório sem movimento é sala parada. No máximo quatro robôs andam ao mesmo tempo; quando há mais, só a placa ou o
rack se acende. Se você pediu ao sistema menos movimento, ninguém anda: a placa que recebe o caso e o rack se
acendem.

Para se mover na sala, arraste o chão com o botão esquerdo ou o direito (ou use Shift com a roda do mouse). Como
num mapa, a roda do mouse aproxima e afasta no ponto onde está o cursor; o gesto de pinça no trackpad também. Os
botões **+** e **−**, no canto de baixo à esquerda, aproximam e afastam em passos; o terceiro botão volta a mostrar o
prédio inteiro. Quando a sala está muito afastada, os nomes aparecem só ao
passar o mouse. O navegador lembra
onde você deixou a vista. Numa tela estreita, como a de um celular, a sala não cabe: a aba **Escritório** não
aparece, e o endereço do escritório abre a **Rede**.

**Andar pela sala.** O seu personagem fica de pé ao lado da sua mesa. Clique na sala e use as setas para andar; as
paredes, as mesas e os racks estão no caminho, e cada sala, o data center e a copa se entram pela porta do corredor
do meio. Ao chegar ao lado de um colega, abre-se o balão de ações (veja abaixo); ao lado da sua
própria mesa, Enter abre a sua fila no painel. Shift com as setas move a vista. Um controle de videogame ligado ao
computador também anda: o direcional ou o analógico esquerdo movem o personagem, o botão de baixo (A, ou X no controle
de PlayStation) faz o que o Enter faz, e o botão da direita (B, ou bolinha) faz o que o Esc faz. Se o navegador não
notar o controle, aperte um botão dele com a sala aberta. Só você vê o seu personagem andando: nada disso vai para o
servidor. Andar nunca é o único caminho: as placas e as mesas também são botões.

**Encontrar um colega.** Quando o seu personagem para ao lado de alguém da equipe, pessoa ou agente, um balão de
ações aparece sobre a mesa dessa pessoa. Ele tem **Nada** (fecha o balão e você continua andando), **Deixar recado**
e **Ver o que está fazendo**. Para agentes, aparece também **Ver a etapa**, que abre a etapa cuja placa está na mesa
do agente, como clicar na placa. Para pessoas, aparece também **Conversar no Google Chat**, marcado "Em breve": a conversa
pelo Google Chat sem sair do Andar 42 ainda não está disponível. Com o balão aberto, as setas (ou o direcional) sobem
e descem pelas opções, Enter (ou A) escolhe, e Esc (ou B) fecha. "Nada" já vem escolhido, então passar por um colega
custa um toque só; o balão não abre de novo para a mesma pessoa até você se afastar dela. Clicar num colega abre o
mesmo balão, sem andar. Clicar na sua própria mesa abre o seu cartão.

**O que um colega está fazendo.** "Ver o que está fazendo" abre o cartão da pessoa ou do agente, com a parte **O que
está fazendo**. Para uma pessoa, **Agora** lista as tarefas em aberto com ela naquela estação; para um agente, mostra
quantas tarefas a etapa dele tem e quantas estão paradas. Embaixo vem o que a pessoa ou o agente fez hoje, como no
Eventos, e o link **Ver tudo no Eventos** abre a visão Eventos já filtrada por quem você escolheu. Tudo isso mostra só
os casos que você já pode ver: nada de novo aparece por estar no cartão.

**O trabalho de uma área.** Clique no nome de uma sala (Controladoria, Redação e as outras) para ver o trabalho em
aberto daquela área: quantas tarefas estão em aberto, atrasadas, vencendo em breve e ainda na fila, e a tabela das
tarefas, a mesma do Painel, com **Com quem**, prazo e situação, filtros e busca. Embaixo, os agentes da área, cada um
com o link para o que está fazendo. Clicar numa tarefa que é sua abre a tarefa para decidir; uma tarefa de outra
pessoa abre o caso. A tabela e as contagens mostram só os casos que você pode ver.

Prefere ver as mesas lado a lado, com as tarefas de cada uma? Use o **Quadro**, no Painel (veja **A fila**).

Na aba **Rede**, o escritório aparece como uma rede de atores, em três colunas: à esquerda as **Pessoas**, que decidem,
cada uma com o seu rosto e o nome embaixo; no meio os **Agentes**, que executam, uma linha por mesa; à direita os
**Sistemas**, onde cada ação acontece, com o lugar nas palavras do escritório ("Drive · pasta do caso", "Gmail · envio
da resposta"). Cada linha diz o que foi feito e quantas vezes:

- a linha tracejada laranja liga uma pessoa ao agente: a tarefa dela, quantas decidiu e quantas estão abertas;
- a linha verde, do agente ao sistema, é uma escrita; a azul pontilhada, do sistema ao agente, uma leitura (ou a
  chegada de uma entrada, como um e-mail);
- em vermelho, o que não foi concluído no período; o cadeado marca um efeito que só acontece depois da aprovação;
- a linha cinza entre dois agentes é a passagem do caso para a mesa seguinte.

Um sistema com a conexão pausada ou com falha aparece com o aviso no próprio cartão. Quando uma mesa tem mais de três
pessoas, elas viram um cartão só, com os rostos e a contagem. Os botões **Pessoas** e **Sistemas** mostram ou escondem
essas colunas. A rede ocupa a largura da página: a roda do mouse aproxima e afasta, e arrastar com o botão direito
move o desenho (o esquerdo só escolhe os cartões); os botões no canto inferior esquerdo fazem o mesmo, e **Ver a
rede inteira** volta ao desenho todo. **Hoje no escritório** e **Minhas tarefas** começam recolhidos num botão no canto
superior direito, sobre o desenho. Escolha o período: hoje, 7 dias ou 30 dias. Abaixo do desenho, **A rede em texto** diz o mesmo em
palavras, agente por agente. Você só conta o que pode ver, como em **Eventos**.

Clique numa pessoa, num agente ou num sistema para ver, ao lado, o que ele fez no período:

- de um agente, as ações, os sistemas que toca, quem decide as suas tarefas, a fila e a última falha;
- de uma pessoa, onde senta e as decisões que tomou;
- de um sistema, os agentes que o usam.

**Ver os eventos** abre **Eventos** já filtrado por esse ator. Esc ou **Fechar** fecha o painel, e o endereço guarda a
escolha, para enviar a um colega.

Em **Seguir um caso**, busque pelo código, pelo processo ou por uma parte: a rede passa a mostrar só o que aquele caso
percorreu. **Parar de seguir** volta ao escritório inteiro.

Clique na placa de uma etapa (ou no seu cartão): ao lado aparecem quem atende, o agente da etapa e o que ele faz, e as
tarefas dela. Clique numa mesa da sala para ver o cartão de quem senta ali: a pessoa ou o agente, a estação e, para
um agente, o que ele faz e a etapa em que trabalha. Clique numa tarefa para decidi-la logo abaixo, como na fila. Sem mesa escolhida, o lado mostra
**Hoje no escritório**, com as suas tarefas abertas, as atrasadas e as execuções paradas, e **Minhas tarefas**, as
cinco que vencem primeiro, em qualquer mesa. Quem cuida da saúde do projeto vê ali o caminho para ela. Na sala, esse
resumo flutua à direita; **Recolher** o guarda num botão.

O botão **Equipe** abre a equipe inteira, estação por estação: as pessoas e os agentes lado a lado, com o que cada
agente faz. Cada um mostra também a profissão e a senioridade que o escritório lhe deu (por exemplo **Advogado** e
**Sênior**), e os filtros **Profissão** e **Senioridade** mostram só quem tem esse perfil. O perfil só descreve a
pessoa ou o agente: quem decide cada tarefa continua sendo definido pelos papéis. O cartão de cada lugar na sala
mostra o mesmo perfil.

O administrador do escritório também muda as pessoas de estação pela sala; veja o guia de administração.

O Painel e o Escritório contam o mesmo trabalho. Se você está com uma tarefa aberta e troca de vista (do Quadro para
a Lista) ou de aba (do Painel para o Escritório), ela continua aberta.


## Eventos

A aba **Eventos** conta o que aconteceu no trabalho, em frases: quem fez o quê, em qual mesa e em qual caso. Por
exemplo:

- "Um e-mail de vara@tribunal.jus.br chegou";
- "Triador encaminhou “Verificação de conflito” para Conflitos";
- "“Verificação de conflito” ficou com Ana Julia (já acompanha o caso)";
- "Ana Julia aprovou a continuidade";
- "Redator escreveu a minuta da resposta".

Os eventos aparecem do mais recente ao mais antigo, agrupados por dia (Hoje, Ontem e as datas anteriores). Cada linha
mostra quem fez: o avatar da pessoa, o robô do agente, um ícone de caixa de entrada para quem mandou um e-mail ou uma
linha de planilha, e uma engrenagem para a própria plataforma, inclusive quando uma regra decidiu uma tarefa no lugar
de uma pessoa. Ao lado ficam há quanto tempo foi (passe o mouse para
ver a data e a hora), a mesa e o código do caso, que abre a página dele.

Os nomes são os de agora: se uma pessoa mudou de nome, os eventos antigos mostram o nome novo; se saiu do escritório,
aparecem como "Um membro removido".

Acima da lista, os **filtros**: a mesa, o departamento, uma pessoa ou um agente, o período e **Só os meus** (o que
você fez e o que foi passado para você). Os filtros ficam no endereço da página, então você pode mandar o link de uma
vista filtrada para um colega do escritório. **Limpar filtros** volta a mostrar tudo.

A página procura eventos novos a cada 30 segundos. Eles não empurram a lista enquanto você lê: aparece um botão
"3 novos eventos", e eles entram quando você clica. Mais abaixo, **Ver eventos anteriores** traz os mais antigos.

**Quem vê o quê.** Você vê os eventos dos casos que pode ver. Os eventos de uma entrada que ainda não tem caso (na
triagem ou na verificação de conflito) aparecem para quem administra o escritório e para quem tem papel no projeto
inteiro, sem restrição de carteira; quando a entrada é vinculada a um caso, esses eventos passam a aparecer também
para quem vê o caso.

**Eventos e trilha de atividades.** Os eventos contam o trabalho do escritório, em palavras do escritório. A trilha
de atividades, nas configurações, é outra coisa: o registro completo de tudo que mudou na plataforma (acessos,
papéis, conexões), para quem administra o escritório e para auditorias.

## O seu avatar

Abra o menu do cabeçalho (o botão de três linhas, no canto superior direito) e clique no seu rosto para abrir **Meu avatar**. Escolha a silhueta, o tom de pele, o cabelo e
a cor dele, a camisa, a calça e os sapatos, veja o personagem andando ou sentado, gire-o e clique em **Salvar**.
**Sortear** propõe um personagem ao acaso. Até você escolher, o Andar 42 sorteia um para você.

Não há foto: o avatar é guardado como sete escolhas, e vale em todos os escritórios de que você participa. Ele
aparece no cabeçalho, na sua mesa na sala e na equipe. A arte vem do Liberated Pixel Cup; **Sobre a arte e os
créditos** lista os autores e as licenças de cada arquivo.

## Com quem está cada tarefa

Toda tarefa tem um **departamento** (a função que a decide, como Controladoria ou Conflitos) e, assim que possível,
uma **pessoa**. É essa pessoa que decide. Quando uma tarefa nova abre, o Andar 42 escolhe a pessoa assim:

1. **Quem já acompanha o caso.** Se alguém da mesma função já decidiu ou teve uma tarefa deste caso, a tarefa nova vai
   para essa pessoa, desde que ela ainda tenha acesso ao projeto e à carteira.
2. **A fila do departamento.** Se ninguém acompanha o caso, a tarefa espera na fila da função, sem ninguém. Qualquer
   pessoa da função pode abri-la e clicar em **Assumir**. Se duas pessoas clicarem ao mesmo tempo, só uma fica com a
   tarefa; a outra vê o aviso de que alguém assumiu antes.

Algumas estações do escritório podem ser configuradas para **distribuir** as tarefas sem acompanhamento: a tarefa vai
direto para a pessoa da função com menos tarefas abertas no projeto.

Ao decidir uma tarefa que estava na fila, ela passa a ser sua. Uma tarefa que está com outra pessoa aparece para você,
com o nome de quem a tem, mas sem os botões de decisão. A regra de que quem redigiu uma minuta não aprova o seu
envio continua valendo: o Andar 42 não entrega a aprovação a quem escreveu a minuta.

Quem administra o escritório ou o projeto pode passar uma tarefa para outra pessoa da função (por exemplo, nas
férias de alguém), na página do caso. E se uma pessoa muda de estação ou perde o acesso, as tarefas dela voltam para
a fila do departamento.

## Decidir uma tarefa

Clique numa tarefa da fila. À direita aparecem:

- **A entrada**: de onde veio (e-mail ou planilha), quem mandou, quando chegou, os campos da planilha, o texto da
  mensagem e os documentos. Cada documento abre no Drive, com o seu próprio acesso.
- **O vínculo proposto**: o que o Andar 42 encontrou ao procurar o caso.
- **A decisão**: um botão para cada resposta possível.

Na **verificação de conflito**, escolha **Sem conflito** para abrir o caso novo, ou **Conflito: bloquear** para
bloquear a entrada. Um conflito bloqueado não cria caso nem escreve nada fora do Andar 42.

Na **triagem**, escolha **Caso novo**, **Descartar**, ou **Caso existente**. Para dizer que a entrada é de um caso
que já existe, primeiro vincule a entrada a ele: o painel mostra os casos possíveis (pelo número do processo ou pelo
nome da parte, com o CPF ou CNPJ de cada uma) e uma busca por código, processo ou título. Clique em **Vincular** no
caso certo, e só então **Caso existente** fica disponível.

Algumas tarefas pedem que você confira o que o assistente leu nos documentos (os dados de uma nota fiscal, por
exemplo). Elas mostram **Valores a confirmar**: um campo para cada dado, já preenchido com o valor lido, e ao lado o
trecho do documento de onde ele saiu, com a página. Um campo sem trecho diz **Sem fonte encontrada: confira este
valor**. Corrija o que estiver errado, complete o que faltar e clique em **Confirmar valores**; só depois decida a
tarefa. O Andar 42 guarda o valor lido e o confirmado, com quem confirmou, e um valor que você não mudou continua
ligado ao trecho de onde veio. Se alguém mudou os valores enquanto você conferia, eles são recarregados para você
conferir de novo.

**Tarefas que uma regra decide.** Quando o modelo do projeto permite e quem administra o escritório escolheu, uma
regra pode decidir uma tarefa sem passar por ninguém: por exemplo, aceitar os valores de uma nota fiscal lidos sem
nenhuma dúvida, ou dar a segunda aprovação de um pagamento abaixo do limite do escritório. Essas tarefas não aparecem
na fila; o evento mostra que a plataforma decidiu. Quando a leitura tem alguma dúvida, a tarefa vem para uma pessoa,
como sempre. Uma regra nunca recusa uma aprovação: recusar é sempre de uma pessoa. Quando um valor aceito pela regra é
corrigido depois por uma pessoa, a correção fica registrada com o nome dela, e o escritório usa essas correções para
decidir se a regra continua.

Uma regra do escritório pode recusar uma decisão, mesmo de quem tem o papel para tomá-la: por exemplo, quem cadastrou
uma nota não pode ser também quem a aprova, ou uma nota acima de um valor pede uma segunda aprovação de outra pessoa.
O painel avisa que a regra não permite, e a recusa fica registrada na trilha de auditoria do escritório. Quem administra o projeto ajusta os valores
dessas regras (como o valor acima do qual uma segunda aprovação é pedida); as regras em si vêm do modelo do
escritório, instalado pela equipe do Andar 42.

Se a tarefa mudou desde que você a abriu, o Andar 42 recusa a decisão e mostra a tarefa de novo: confira e decida
outra vez. Se outra pessoa já decidiu, a tarefa sai da sua fila.

## Prazos

Depois que um caso abre, o Andar 42 lê o ofício e sugere os três prazos: **Protocolo**, calculado do prazo escrito no
ofício, e **Cliente** e **Interno**, alguns dias úteis antes dele. A tarefa **Confirmar prazos** mostra o prazo como
está escrito no ofício e a data de cada um.

- Corrija qualquer data, ou marque **Não se aplica** e escreva o motivo.
- Quando o ofício diz só "dias", o Andar 42 conta dias úteis e avisa que supôs a unidade: confira.
- Se o documento não pôde ser lido, as datas vêm vazias: preencha cada uma.
- Clique em **Salvar prazos** e depois em **Confirmar prazos**. Nenhum prazo vale antes dessa confirmação.

Quando chega um ofício novo do mesmo processo, os prazos são sugeridos de novo e confirmados de novo. Os valores
anteriores continuam visíveis na página do caso, riscados.

## Avisos

Antes de cada prazo confirmado, quem cuida da controladoria recebe um aviso: no Google Chat, quando o aplicativo do
Andar 42 está instalado, ou por e-mail. Um ofício que chega já no limite do prazo gera um aviso de urgência na hora.
O aviso traz só o código do caso, o tipo de prazo e a data, nunca o nome das partes ou o assunto.

Receber o aviso não basta: registre que viu. No alto do painel aparecem os seus avisos pendentes; clique em
**Ciente** em cada um. Um aviso sem ciência dentro do tempo (quatro horas, ou meia hora na urgência) é repassado
uma vez a quem administra o projeto. Os avisos repassados aparecem com a marca **Escalado**.

## Recados

Um recado é um bilhete curto (até 1000 caracteres) deixado para um colega no Andar 42. Não é um chat: o colega não
precisa estar conectado, e lê o recado quando entrar. Para deixar um, vá até o colega na sala, ou clique nele, e
escolha **Deixar recado** no balão.

- **Para uma pessoa:** só ela lê. Nem quem administra o escritório lê os recados dos outros.
- **Para um agente:** o recado fica na mesa do agente para as pessoas da estação dele (e para quem administra o
  escritório). O agente não lê recados e nada que você escreve muda o que ele faz. Use para avisar a equipe, por
  exemplo, de que o Triador encaminhou um caso para a etapa errada. Quando uma dessas pessoas marca o recado como
  lido, ele fica lido para todas.

O envelope no alto da tela mostra quantos recados você ainda não leu; clique nele para ver a lista, com quem
escreveu, quando e em qual projeto. Em cada um há **Marcar como lido** e **Responder**, que deixa um recado de volta.
Na sala, um envelope sobre a sua mesa, ou sobre a mesa de um agente da sua estação, mostra onde há recados esperando.

A trilha de auditoria guarda que um recado foi deixado ou lido, por quem, para quem e quando, mas nunca o texto.
O que é de um caso se registra no caso: o recado não entra no histórico do caso. Recados não são para urgências: o
trabalho urgente passa pelas tarefas e pelos avisos.

## A minuta

Com os prazos confirmados, o Andar 42 prepara a resposta ao ofício: copia o modelo de resposta do escritório (um
documento do Google Docs) para a pasta **Minutas** do caso e preenche o que sabe: o processo, o órgão, o pedido, o
prazo e a data de protocolo. O que o ofício não trouxe fica marcado no texto como **[PREENCHER: campo]**, e o painel
lista esses campos.

Quem redige recebe a tarefa **Redigir a minuta**:

1. Clique em **Abrir no Google Docs** e complete o texto, trocando cada marca pelo valor certo.
2. Confira os destinatários: por padrão, quem enviou o ofício. Para mudar, use **Vincular documento ou alterar
   destinatários**.
3. Clique em **Minuta pronta**. Se ainda houver alguma marca no texto, a tarefa volta para você.

Se o Andar 42 não conseguiu criar o documento (o modelo de IA ou o Google estavam fora do ar, por exemplo), escreva a
resposta você mesmo num documento do Google Docs, cole o link dele em **Vincular documento ou alterar
destinatários** e salve. O fluxo segue com o seu documento, marcado como **Redigida à mão**.

## Revisar e aprovar o envio

Quem aprova envios recebe a tarefa **Revisar e aprovar o envio**. Quem redigiu a minuta não pode aprová-la. A tarefa
mostra a **versão a aprovar**: o texto da minuta como está agora, com o que foi incluído e o que foi retirado desde a
versão anterior, os destinatários e o assunto.

- **Aprovar e enviar**: o Andar 42 envia exatamente essa versão, em PDF, da caixa que recebeu o ofício.
- **Pedir ajustes**: a minuta volta para quem redige.
- **Não enviar**: nada é enviado.

A aprovação vale só para o que você viu. Se alguém mudar o documento, os destinatários ou o assunto depois da sua
aprovação, ou se você perder o acesso ao projeto antes do envio, o envio é recusado e a revisão volta para alguém
habilitado aprovar de novo.

## Quando o envio não se confirma

Às vezes o Gmail não responde ao envio. O Andar 42 nunca envia de novo sozinho: espera quinze minutos e procura a
mensagem na caixa. Se encontra, o envio fica confirmado. Se não encontra, a controladoria recebe a tarefa **Conciliar
o envio**:

- **Foi enviado à mão**: se alguém enviou a resposta por fora, registre aqui.
- **Não foi enviado**: a minuta volta para revisão e uma nova aprovação.

Cada envio confirmado, ou registrado como feito à mão, cria a **providência** do escritório: acompanhar o retorno do
ofício, com o seu prazo. Por enquanto ela aparece na página do caso, na seção **Envios**.

## Buscar um caso

A busca no topo de qualquer página encontra os seus casos pelo código, pelo número do processo ou pelo nome de uma
parte. Digite ao menos dois caracteres: os casos encontrados aparecem logo abaixo, e um clique abre a página do caso.
**Enter** abre o primeiro. A busca só mostra casos deste escritório, e só os que você pode ver.

## A página do caso

Clique no código de um caso para abrir a página dele. No alto estão o número do processo, o código, a situação e o
link da pasta no Drive, e logo abaixo os destaques: as partes, quando o caso foi aberto, o próximo prazo confirmado e
a mesa onde ele está agora.

As **etapas do caso** mostram as mesas do escritório em ordem: as que o caso já passou, a mesa onde está agora, uma
mesa onde ele parou por falha e as que ainda virão. Quando há uma tarefa aberta, o **próximo passo** diz qual é, em
que mesa, com quem ela está (ou quem pode decidi-la, enquanto espera na fila do departamento) e quando vence; o botão
**Abrir a tarefa** leva à tarefa no painel. Quem administra o escritório ou o projeto vê ali também **Atribuir a**,
para passar a tarefa a outra pessoa (veja [Com quem está cada tarefa](#com-quem-está-cada-tarefa)).

Os **marcos** são os pontos que contam para o escritório na vida do caso, com os nomes do seu modelo (por exemplo,
**Respondido**, quando a resposta foi enviada e o envio confirmado; ou **Aprovada** e **Paga**, para uma nota
fiscal). Cada marco aparece como alcançado ou ainda não. Nada é marcado à mão: o Andar 42 confere o que já aconteceu
no caso, e um marco alcançado continua alcançado (uma nota paga também foi aprovada). Os mesmos marcos aparecem no
painel, ao lado da tarefa que você está decidindo. Em alguns modelos, alcançar um marco encerra o caso.

Mais abaixo, as abas:

- **Minuta**: as minutas do caso e os envios;
- **Detalhes**: as partes e as entradas vinculadas;
- **Prazos**: os prazos com a sua revisão;
- **Documentos**: os documentos que chegaram com as entradas, cada um com o link para o Drive;
- **Rede**: a rede de atores do escritório, seguindo só este caso: quem decidiu, que agentes executaram e em que
  sistemas (veja **Rede** em [O escritório](#o-escritório)). Abaixo, as passagens do caso em ordem, e quem o passou
  adiante em cada uma: a pessoa que decidiu a tarefa ou o agente da mesa;
- **Histórico**: os eventos do caso, com as mesmas frases da vista **Eventos** (veja [Eventos](#eventos)), do mais
  recente ao mais antigo. A chegada das entradas aparece também, mesmo quando foi antes de o caso existir.

Ao lado, a **atividade recente** repete os últimos seis eventos do histórico.

Na aba Minuta, a seção **Envios** reconstrói cada envio do caso para uma auditoria: a regra do fluxo que o fez, quem redigiu a
minuta, a versão enviada, quem aprovou e quando, se o conteúdo enviado era o aprovado, o recibo do Gmail e as
providências criadas. O texto da mensagem não aparece ali.

Você só vê os casos dos projetos e carteiras em que tem um papel. Um caso fora do seu acesso aparece como não
encontrado.

## Indicadores

Em **Indicadores** (a terceira vista do Painel, ao lado do Quadro e da Lista), o painel mostra os números do escritório num período: casos
abertos e concluídos, prazos cumpridos, em risco e vencidos, o trabalho em aberto por idade e onde os casos esperam.
Escolha o **Período** (hoje, últimos 7 ou 30 dias, este mês, mês passado) e, se houver mais de um, o projeto.

- **Cada número abre a lista por trás dele.** Clique no número para ver os casos ou as tarefas que ele conta, do mais
  recente ao mais antigo. O total da lista é o número.
- **O que ficou de fora é dito.** Abaixo de um número, uma linha diz o que não entrou e por quê (por exemplo, prazos
  que ainda não venceram não entram na taxa de prazos cumpridos).
- **Os gráficos têm tabela.** Cada gráfico mostra, se você pedir, a tabela com os mesmos números.

**Quem vê o quê.** O administrador do escritório, o de cada projeto e o auditor veem os números da equipe nos
projetos e carteiras que acompanham, em três abas: **Visão geral**, **Equipe** e **Meus números**. Na aba **Equipe**
há uma linha por pessoa e por agente, em ordem de nome, com o que cada um decidiu e como as tarefas chegaram a ele
(distribuição, atribuição da coordenação, tarefa assumida). Prazos, retrabalho e esperas não são atribuídos a
pessoas, e não há ranking nem nota. Clicar numa linha abre as tarefas daquela pessoa no período. Os demais membros veem
só **os próprios números**, com as mesmas definições; ninguém vê os números de um colega.

**Exportar.** Cada lista tem **Baixar CSV** e **Baixar XLSX**. Quem vê a equipe baixa também a tabela da aba
**Equipe** e o **Relatório do mês passado (XLSX)**, com uma planilha por indicador. Toda exportação fica na trilha do
escritório, com os filtros e o número de linhas.

**Resumo por e-mail.** Quem vê a equipe pode receber os números por e-mail: em **Resumo por e-mail**, escolha **Todo
dia às 8h** (o dia anterior) ou **Às segundas às 8h** (a semana anterior); **Não receber** cancela. O resumo traz os
números do período, as funções com trabalho aberto há mais de 3 dias e um link para os Indicadores. Ele não traz
código de caso, partes, assunto nem números de pessoas, porque um e-mail pode ser encaminhado. Sai pela caixa do
projeto, a mesma dos avisos; se não for entregue, aparece na saúde do projeto.

## O assistente de IA do escritório

Se o escritório permitir, você pode conectar ao Andar 42 o assistente de IA que usa na web: Gemini Enterprise, Claude
ou ChatGPT. No menu da sua conta, **Assistentes conectados** mostra em **Conectar o seu assistente** os assistentes
que o escritório permite e, para o Claude e o ChatGPT, o endereço do servidor MCP e o Client ID que você cola num
conector personalizado. O Gemini Enterprise é configurado pelo escritório: procure o Andar 42 entre as fontes do seu
Gemini Enterprise.

**Conectar.** Ao adicionar o conector, o assistente abre uma página do Andar 42 que pergunta se você permite que ele
leia o seu trabalho. Se você ainda não entrou, **Entrar com Google** volta à mesma página depois. Se você está em mais
de um escritório, escolha nela o escritório que o assistente vai ler; ele lê só esse.

**O que ele faz.** Ele vê só o que você vê no painel, e só lê:

- a sua fila, com os filtros do painel (atrasadas, para hoje, aguardando aprovação, minhas, da minha função);
- buscar um caso pelo código ou pela referência (por exemplo, o número do processo) e dizer onde ele está, com quem, os
  prazos e o estado das minutas;
- o histórico de um caso, com as palavras de **Eventos**, e os seus avisos pendentes;
- os seus números ("como estou esta semana?"), com as mesmas definições dos **Indicadores**;
- para a coordenação, também os números da equipe, a fila do escritório e os eventos.

Do caso, ele lê só os campos que o modelo do escritório permite (no de ofícios: a referência, o emissor e o número do
ofício). Não lê partes, texto de documento, minuta nem e-mail. Ele não pode decidir, aprovar nem enviar nada: isso
continua no painel. Cada consulta dele fica na trilha do escritório.

**Desconectar.** No menu da sua conta, **Assistentes conectados** lista os assistentes que você conectou, em cada
escritório, e **Desconectar** corta o acesso de um deles na hora. A próxima pergunta dele vai pedir para conectar de
novo.

