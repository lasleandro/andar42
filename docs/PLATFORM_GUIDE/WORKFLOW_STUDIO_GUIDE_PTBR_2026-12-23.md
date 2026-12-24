# O estúdio de fluxos

Para a equipe Andar 42 que monta o trabalho dos clientes. O estúdio é onde um modelo ganha forma: você desenha os
fluxos arrastando passos e ligando as saídas deles, preenche as outras partes do modelo em formulários, simula o
resultado numa área de testes e publica uma versão. Depois, a versão é instalada no escritório do cliente pela aba
**Instalações** do console (veja o [guia do console](PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md)).

Os clientes não abrem o estúdio. Eles não são técnicos: quem monta, publica e instala os modelos é a equipe Andar 42.
No escritório, os administradores só trocam as palavras ("Nomes e rótulos") e os parâmetros das regras.

## Antes de começar: as palavras do estúdio

- **Modelo**: o trabalho de uma empresa descrito para o Andar 42 (os fluxos, os tipos, as regras, o plano do caso, o
  escritório virtual e as palavras).
- **Versão**: uma fotografia do modelo. Uma versão **publicada** não muda mais; os escritórios instalam versões
  publicadas.
- **Rascunho**: a próxima versão, enquanto é montada. Cada modelo tem um rascunho por vez. Tudo o que você faz no
  estúdio é salvo no rascunho, na hora.
- **Fluxo**: um caminho de trabalho, do começo ao fim (por exemplo, a entrada de um documento até o caso aberto).
- **Passo**: cada etapa de um fluxo (uma tarefa de uma pessoa, uma ação num sistema, uma espera...).
- **Saída**: cada jeito de sair de um passo. Uma tarefa sai pela decisão tomada ("aprovado", "devolvido"); uma ação
  sai por "ok", "unknown" (não se sabe se deu certo) ou "denied" (o sistema recusou). Ligar uma saída a outro passo
  diz para onde o trabalho vai depois.
- **Problema**: algo que impede a publicação (um passo que nenhum caminho alcança, uma saída solta, uma ação
  protegida sem aprovação...). O estúdio mostra cada problema no passo onde ele está.

## Abrir o estúdio

Na **Configuração da plataforma**, aba **Modelos**:

- **Abrir o rascunho** abre o rascunho de um modelo no estúdio.
- **Novo rascunho a partir da vN** começa a próxima versão a partir da última publicada, com tudo o que ela tem.
- **Novo modelo** cria um modelo (nome, chave e quem pode instalar) e abre o primeiro rascunho dele.

Um modelo novo já vem com um **ponto de partida**: um tipo de objeto (**item**, com as situações **received** e
**done**), um fluxo de entrada (**intake**), um plano em que o caso fecha quando o item fica pronto, e as palavras
disso. Assim as listas dos formulários já têm o que oferecer. Renomeie e amplie a partir dali.

A seta no canto superior esquerdo do estúdio volta para a aba **Modelos**.

## A tela do estúdio

O estúdio ocupa a tela inteira, como os editores de automação do tipo n8n.

- **No alto**: o nome do modelo, a versão do rascunho e a situação dele (**Pronto para publicar** ou **N problema(s)
  para publicar**), os botões **Simular** e **Comparar versões**, o campo **O que muda nesta versão** e **Publicar**.
- **À esquerda**: os **Fluxos** do modelo, o campo **Novo fluxo** e as **Outras partes** (Modelo, Tipos, Regras,
  Plano do caso, Escritório, Palavras, Objetos de exemplo). Um número vermelho ao lado de uma parte diz quantos
  problemas ela tem.
- **No meio**: o fluxo aberto, desenhado, ou o formulário da parte aberta.
- **À direita**, quando você pede: a simulação ou a comparação com uma versão publicada.

Um fluxo tem três vistas, nas abas do canto superior esquerdo do desenho:

- **Desenho**: os passos e as ligações, para montar com o mouse.
- **Lista**: os passos em ordem, com as saídas de cada um. Serve para usar só o teclado e para achar um passo num
  fluxo longo.
- **YAML**: o texto do fluxo, para quem prefere escrever. Salve com **Salvar**.

As três vistas mostram o mesmo fluxo: o que você muda numa aparece nas outras.

## Os tipos de passo

Cada tipo tem um ícone e uma cor no desenho.

| Passo | Para que serve | Sai por |
| --- | --- | --- |
| **Tarefa de uma pessoa** | Alguém do escritório decide (aprovar, devolver, encaminhar...). Você escolhe a função que faz a tarefa, as decisões possíveis e o prazo. | Uma saída por decisão |
| **Ação num sistema** | Age num sistema do cliente ou do Andar 42: ler um e-mail, criar uma pasta no Drive, escrever numa planilha, pedir uma leitura ao modelo de IA, abrir um caso... | **ok**, **unknown** e **denied** |
| **Decisão por regra** | Segue um caminho conforme valores já conhecidos no fluxo (por exemplo, "o documento é urgente?", "o valor passa de 5.000?" ou "a mensagem é uma nota fiscal?"), sem ninguém decidir. Cada condição faz uma ou mais comparações, e todas precisam valer. | Uma saída por condição, e **otherwise** (nenhuma delas) |
| **Espera** | Espera um prazo (um dia, uma semana) ou até uma data. | **next** |
| **Outro fluxo** | Roda outro fluxo do modelo, ou um fluxo de uma **biblioteca**, dentro deste. | Uma saída por resultado do outro fluxo |
| **Passo da plataforma** | Uma conta feita pela plataforma (por exemplo, calcular um prazo). | **next** |
| **Fim** | Encerra o fluxo com um resultado. | Não tem saída |

Uma ação marcada **protegida** (como enviar um e-mail para fora) só pode ser feita depois da aprovação de uma pessoa:
o fluxo precisa de uma tarefa com a decisão **approved** antes dela, e a ação precisa dizer qual é essa tarefa.

Qualquer passo, menos o fim, pode ter um **limite de passagens**: quando o trabalho volta ao mesmo passo mais vezes
que o limite, ele sai pela saída **on_limit**. Isso é obrigatório num caminho que volta para trás (uma revisão que
pode ser devolvida várias vezes, por exemplo), para nenhum caso ficar rodando para sempre.

## Montar um fluxo

### Criar o fluxo

Em **Novo fluxo**, à esquerda, escreva a chave do fluxo (letras minúsculas, números e sublinhado, por exemplo
`aprovacao_pagamento`) e clique no botão ao lado. O fluxo nasce com um só passo, um **Fim**, e o painel **Incluir
passo** já abre.

### Título e entradas do fluxo

O último botão da barra de baixo do desenho, **Título e entradas do fluxo**, abre o título do fluxo e as **entradas**
que uma execução recebe ao começar, cada uma com um nome e um tipo de valor. O fluxo de entrada (o que roda quando
chega um documento novo) recebe a entrada: inclua `entry` com o tipo `ref<entry>`, senão o primeiro passo não tem o
que ler. Um fluxo chamado por outro recebe o que o passo **Outro fluxo** entrega a ele. Clique em **Salvar**; o
**desfazer** volta essa mudança como qualquer outra.

### Incluir passos

Há quatro jeitos de abrir o painel **Incluir passo**:

- o botão redondo **+**, no canto superior direito do desenho (ou a tecla **Tab**);
- o **+** ao lado de uma saída de um passo (ele aparece quando você aponta ou clica no passo);
- o **+** no meio de uma ligação (ele aparece quando você aponta ou clica na ligação);
- soltar uma ligação num espaço vazio do desenho.

No painel, busque pelo nome ("tarefa", "espera", "Drive", "e-mail"...). Em **Passos** ficam os tipos de passo, cada
um com uma linha dizendo para que serve; em **Ações nos sistemas**, as ações, agrupadas por sistema (Andar 42, Gmail,
Drive, Planilhas, Documentos, Modelo de IA). Clique numa peça, ou arraste-a até o lugar do desenho onde ela deve
ficar.

Onde o passo novo entra depende de onde o painel foi aberto:

- **De uma saída ou de uma ligação**: o passo entra nesse ponto sem cortar o caminho. A saída passa a ir para o passo
  novo, e o passo novo segue para onde a saída ia. O painel mostra no alto em que saída o passo vai entrar.
- **Do botão + ou arrastando**: o passo fica solto, com as saídas indo para o **Fim**; ligue-o depois (até lá, o
  estúdio avisa que nenhum caminho chega a ele).
- **Num fluxo que ainda só tem o Fim**: o primeiro passo incluído vira o começo do fluxo e segue para o Fim.

Um passo novo já vem com valores que funcionam: uma tarefa vem com a primeira função do modelo, a decisão **done** e o
prazo de um dia; uma espera, com um dia e a primeira função como responsável. Ajuste depois, abrindo o passo.

### Ligar os passos

- **Ligar**: arraste do ponto à direita de uma saída até o passo seguinte.
- **Mudar o destino**: arraste a ponta de uma ligação até outro passo.
- **Tirar uma ligação**: clique nela e use a lixeira (ou a tecla **Delete**). A saída volta para o **Fim**, como todo
  caminho que ainda não foi desenhado; só a saída **otherwise** de uma decisão por regra pode ficar sem destino.
- **Sem desenhar**: abra o passo e escolha, em **Saídas**, para onde vai cada saída.

### O passo selecionado

Um clique num passo mostra, em cima dele: **Abrir o passo**, **Duplicar**, **Começar por aqui** (o fluxo passa a
começar nele; o passo de início tem a marca **Início**) e **Remover o passo**. Ao remover, as saídas que iam para ele
passam a ir para o Fim, e o estúdio mostra o que ficou para religar.

### Arrumar o desenho

Arraste os passos para onde quiser: a posição é só do desenho e não muda o fluxo. No canto de baixo à esquerda ficam
**aproximar**, **afastar**, **Ver o fluxo inteiro**, **desfazer**, **refazer**, **Organizar**, que arruma os passos
em colunas, da esquerda para a direita, e **Título e entradas do fluxo**. O mapa no canto de baixo à direita mostra onde você está num fluxo grande;
arraste dentro dele para ir a outra parte. Um fluxo longo abre mostrando o começo dele.

## Abrir um passo

Dois cliques num passo (ou **Enter** com ele selecionado) abrem o passo inteiro, numa janela de três colunas:

- **Entrada**, à esquerda: **Vem de**, os passos que levam até este (clique num deles para abri-lo), e **Pode ler**,
  os valores que este passo pode usar naquele ponto do fluxo, com o tipo de cada um. Só aparece o que já foi definido
  em **todos** os caminhos até aqui; um valor que só existe num dos caminhos não pode ser lido.
- **No meio**, os campos do passo (veja abaixo).
- **Saídas**, à direita: para onde vai cada saída, numa lista de escolha, e **Entrega aos próximos passos**, os
  valores que este passo deixa para os seguintes (por exemplo, a decisão de uma tarefa ou o documento criado por uma
  ação).

Os campos de todos os passos:

- **Identificador**: o nome interno do passo (letras minúsculas, números e sublinhado). Ao mudá-lo, todas as
  ligações e referências a ele acompanham.
- **Título**: o nome que aparece no desenho.
- **Limite de passagens**: vazio é sem limite. Ao preencher, aparece a saída **on_limit**.
- **Nota**: um lembrete que aparece no cartão do passo.

E os de cada tipo:

| Passo | Campos |
| --- | --- |
| Tarefa de uma pessoa | **Função** que faz a tarefa; **Decisões** (separadas por vírgula, por exemplo `approved, returned`; cada decisão nova é uma saída que vai para o Fim até você ligá-la); **Prazo** (`P1D` é um dia, `PT4H` são quatro horas, `P2W` duas semanas); **O que a decisão aprova** (os valores que a pessoa está aprovando, como o texto de uma minuta); **Quem decidiu estas tarefas não decide esta** (para quem redigiu não aprovar o próprio trabalho); **Automação** (veja abaixo). |
| Ação num sistema | **Capacidade** (a ação); as escolhas dela, quando tem (por exemplo, o tipo de objeto e a situação); **Entradas**, cada uma escolhida entre os valores que o passo pode ler; **Perfil de modelo de IA**, numa ação que usa o modelo (veja abaixo); **Tarefa que aprova esta ação**, numa ação protegida. |
| Decisão por regra | **Condições**: cada uma tem uma ou mais comparações, e vale quando todas valem. Uma comparação tem o valor lido, o **Operador** e o resultado: **é igual a**, **é um de** (uma lista separada por vírgula), **é maior que** e **é menor que** (só para número, valor em dinheiro e data) e **existe** (o valor foi encontrado, ou não). **Incluir comparação (todas valem)** junta mais uma à condição. O que não cair em nenhuma condição sai por **otherwise**. |
| Espera | **Duração**, ou **Até a data em** (um valor de data do fluxo) com **Antecedência**; **Função avisada** se a espera atrasar. |
| Outro fluxo | **Fluxo** e as entradas dele. A lista mostra os fluxos do modelo e os das bibliotecas publicadas, com o nome e a versão da biblioteca. |
| Passo da plataforma | **Função da plataforma** e as entradas dela. |
| Fim | **Resultado** (por exemplo, `done` ou `cancelled`). |

**Automação de uma tarefa.** Uma tarefa de conferência pode ser decidida por uma regra, sem uma pessoa, quando o
modelo permitir. Marque **Uma regra pode decidir esta tarefa** e escolha: **A regra decide** (a decisão que a regra
toma, como `confirmed`); **Depois da leitura** (o passo com modelo de IA cuja leitura precisa ter terminado sem
dúvida); as comparações que também precisam valer (o resultado pode ser um parâmetro das políticas que o escritório
define, como `param.large_amount`); **Uma pessoa confere** (sempre, só quando houver dúvida, ou nunca); e as **Opções
que o escritório pode escolher** entre esses níveis. No nível **nunca**, escolha também a decisão tomada quando há
dúvida. Uma aprovação de ação protegida (pagar, enviar) só é dada por regra com uma comparação, e nunca é recusada por
regra sozinha: quem recusa é uma pessoa.

**Perfil de modelo de IA.** Uma ação que lê com o modelo de IA (ler uma nota, classificar uma mensagem) pode pedir um
perfil declarado em `template.yaml`, como `quick` (barato, para classificar) ou `careful` (mais preciso, para ler
documentos). Cada escritório escolhe qual dos seus modelos atende cada perfil; sem perfil, o passo usa o modelo
padrão do escritório.

**Bibliotecas.** Uma biblioteca é um modelo com fluxos prontos para outros modelos usarem (por exemplo, uma triagem
de e-mail), feito e publicado pela equipe Andar 42 como qualquer modelo, mas nunca instalado sozinho: `kind: library`
em `template.yaml`. Ao escolher um fluxo de biblioteca num passo **Outro fluxo** e salvar, o estúdio copia esse fluxo,
na versão escolhida, para dentro do modelo; a cópia é congelada na publicação, e uma versão nova da biblioteca só
chega ao modelo numa versão nova dele. O que o fluxo da biblioteca lê (uma lista de opções, um tipo, um perfil de
modelo) precisa estar declarado no modelo; a lista de problemas diz o que falta.

Em **No escritório e nos eventos** você escolhe a **mesa** do escritório virtual que cuida deste passo e as
palavras com que ele aparece nos eventos ("Ana Julia aprovou a minuta"): o termo, o lugar e a frase em português e
em inglês. Isso é salvo nas partes **Escritório** e **Palavras**, não no fluxo.

Uma ação que trabalha em mais de um sistema pode agir num lugar diferente em cada um: a leitura do ofício, por
exemplo, lê a pasta do caso no Drive e usa o modelo de IA do escritório. Marque **Um lugar em cada sistema** e escolha
o **Onde age** de cada sistema. Desmarcando, fica um lugar só (o primeiro).

Cada campo de texto é salvo quando você aperta **Enter** ou sai dele. Os problemas do passo aparecem em vermelho no
fim da coluna do meio. Feche a janela com **Esc** ou no **X**.

## Atalhos de teclado

Com o desenho em foco (clique numa área vazia dele):

| Tecla | O que faz |
| --- | --- |
| **Tab** | Abre o painel **Incluir passo** (na primeira saída do passo selecionado, se houver um) |
| **Enter** | Abre o passo selecionado |
| **Delete** ou **Backspace** | Remove o passo ou a ligação selecionada |
| **Esc** | Fecha o painel e tira a seleção |
| **Ctrl+Z** | Desfaz |
| **Ctrl+Y** ou **Ctrl+Shift+Z** | Refaz |
| **Ctrl+C** e **Ctrl+V** | Copia e cola o passo selecionado |
| **Ctrl+D** | Duplica o passo selecionado |

No Mac, use **Cmd** no lugar de **Ctrl**. Desfazer e refazer valem enquanto a página está aberta; ao recarregar, o
histórico recomeça (o rascunho continua salvo).

## Problemas

O estúdio confere o modelo inteiro a cada mudança, com as mesmas regras da publicação. Um rascunho pode ter problemas
enquanto é montado: nada se perde, mas ele só é publicado sem nenhum.

Os problemas aparecem em quatro lugares: no alto do estúdio (**N problema(s) para publicar**), no número vermelho ao
lado do fluxo ou da parte, no aviso vermelho no alto do desenho e no próprio passo, com uma borda vermelha tracejada e
um sinal de alerta. Clique no aviso do desenho para ver a lista; clique num problema para ir até o passo.

Os mais comuns, e o que fazer:

| O que o estúdio diz | O que fazer |
| --- | --- |
| Um passo que nenhum caminho alcança | Ligue uma saída de outro passo até ele, ou remova-o. |
| Uma saída ou referência a algo que não existe | Uma saída solta ou um valor que o passo não pode ler: ligue a saída, ou escolha um valor da lista **Pode ler**. |
| Tipos que não combinam | O valor escolhido não é do tipo que a entrada espera (uma data onde se espera um documento): escolha outro. |
| Uma decisão por regra sem alternativa | Inclua a saída **otherwise**, ou condições para todos os resultados possíveis. |
| Um caminho que volta sem limite | Dê um **limite de passagens** a um dos passos do caminho que volta, e ligue a saída **on_limit**. |
| Uma espera sem responsável | Escolha a **Função avisada** da espera. |
| Uma ação protegida sem aprovação | Inclua antes dela uma tarefa com a decisão **approved**, escolha essa tarefa em **Tarefa que aprova esta ação**, e diga em **O que a decisão aprova** os valores que a ação envia. |
| Uma regra do modelo não atendida | Uma regra (parte **Regras**) pede algo que o fluxo não faz, como duas aprovações acima de um valor. |
| Palavras | A parte **Palavras** fala de um passo, decisão ou termo que não existe mais (comum depois de renomear ou remover um passo): corrija ou apague a palavra. |
| Um passo lê uma seção do Modelo que falta | O passo usa algo da parte **Modelo** que o modelo não tem (um rascunho de resposta pede a seção **Rascunho e resposta**): abra a parte **Modelo** e clique em **Incluir** na seção marcada em vermelho. |
| Uma seção do Modelo escrita errado | Um campo da parte **Modelo** está num formato que a plataforma não lê (um horário de corte que não é HH:MM, um fuso horário que não existe, um nome de campo com erro de digitação): corrija o campo indicado. |

Se outra pessoa salvou o mesmo rascunho antes de você, o estúdio avisa ("O rascunho mudou em outra tela") e lê o
rascunho de novo, para ninguém apagar o trabalho do outro. Refaça a última mudança.

## As outras partes do modelo

As partes da lista **Outras partes** abrem como formulários, com o texto YAML ao lado. Cada formulário é salvo
inteiro, no botão **Salvar**. Os exemplos de entrada são editados só como texto YAML.

- **Modelo**: o que os passos usam quando rodam. Em **Geral**, o nome, o prefixo dos casos, o fluxo de entrada (o que
  roda quando chega um documento novo) e os campos das planilhas e do assistente; a chave e a versão não mudam aqui.
  Depois, uma seção para cada assunto: **Ligação com um caso** (o padrão das referências que ligam um documento a um
  caso existente; todo modelo tem), **Pastas do caso**, **Leitura do documento** (as instruções para o modelo de IA e
  os campos lidos), **Prazos**, **Alertas**, **Rascunho e resposta**, **Providências** e **Indicadores**. Cada seção diz
  quais passos a leem; se um passo lê uma seção que o modelo não tem, ela aparece em vermelho, com o botão
  **Incluir**, que a cria com valores iniciais para você ajustar. O modelo só é publicado com todas as seções que os
  passos leem, e cada uma no formato certo.
- **Tipos**: os objetos de que o trabalho trata (um ofício, uma nota fiscal, um fornecedor), cada um com os
  atributos, as situações e as passagens de uma situação para outra; as ligações entre os tipos; e as **Listas de
  opções**, cada uma com as opções e o que cada uma significa (por exemplo, o que uma mensagem pede: uma nota fiscal a
  pagar, ou outra coisa), que a ação de classificar uma mensagem usa.
- **Regras**: os parâmetros que o escritório pode ajustar (por exemplo, o valor acima do qual um pagamento precisa de
  duas aprovações) e as regras que os usam, montadas só com escolhas fechadas.
- **Plano do caso**: o que inicia cada fluxo num caso (por exemplo, "quando a nota fica *aprovada*, inicie o
  pagamento"), os marcos do caso e o marco que fecha o caso.
- **Escritório**: as mesas do escritório virtual, numa grade; os passos de cada mesa (arraste um passo da lista
  **Passos sem mesa** até uma mesa), os agentes e as estações.
- **Palavras**: todas as palavras que o escritório vê, em português e em inglês, com as que faltam em algum idioma
  primeiro e cada frase de evento como ela vai aparecer.
- **Objetos de exemplo**: objetos inventados para as simulações.

Quando uma lista ainda não tem o que oferecer, o campo fica cinza e diz o que falta ("Sem tipos ainda", "Escolha o
tipo", "Sem fluxos ainda"). No **Plano do caso**, um aviso leva direto ao que falta: **Declarar tipos** abre a parte
**Tipos**, e **Criar um fluxo** leva ao campo **Novo fluxo**.

Num rascunho sem tipos e sem fluxos (um modelo criado antes do ponto de partida existir), o aviso também oferece
**Usar o ponto de partida**: ele inclui o tipo **item**, o fluxo **intake**, o plano e as palavras deles, sem apagar
nada do que o rascunho já tem.

## Simular

Antes de publicar, rode o fluxo numa **área de testes** da plataforma, que não é de nenhum cliente. Nada é enviado nem
gravado nos sistemas do cliente: as ações só dizem o que teriam feito.

1. Clique em **Simular**, no alto, ou em **Simular este fluxo**, embaixo do desenho. O painel de simulação abre à
   direita.
2. Escolha o **Fluxo** e, em **Campos da entrada**, escreva os campos do documento de teste, um por linha, no formato
   `campo: valor` (por exemplo, `subject: Ofício 123/2026`).
3. Clique em **Simular agora**. O rascunho precisa estar sem problemas.
4. A simulação começa quando o trabalhador de fluxos a pega. No ambiente local ele procura trabalho a cada 30
   segundos, então a situação pode ficar **running**, sem caminho, por até meio minuto. Não é um erro.
5. O desenho marca os passos por onde a execução passou (**passou aqui**) e a tarefa que espera uma decisão
   (**esperando decisão**). No painel, a tarefa aparece com um botão por decisão: decida como a pessoa do escritório
   decidiria, e a execução segue.
6. **Ações que seriam feitas** lista as ações que a execução teria feito nos sistemas.

Você é colocado em todas as funções do fluxo na área de testes, então pode decidir todas as tarefas. **Limpar o
desenho** tira as marcas.

## Comparar e publicar

**Comparar versões** abre, à direita, a comparação do rascunho com uma versão publicada (de início, a versão de onde o
rascunho saiu). **Comparar** lista, por fluxo, se ele é novo, saiu ou mudou, e quantos passos entraram, saíram e
mudaram, quantas ligações e quantas palavras mudaram. **Ver no desenho** marca os passos **novo** e **mudou** e as
ligações mudadas, e diz quais passos saíram.

Para publicar:

1. Resolva todos os problemas (o alto do estúdio diz **Pronto para publicar**).
2. Escreva em **O que muda nesta versão** um resumo para quem vai instalar e para o cliente (ele vê essa nota no
   histórico do projeto).
3. Clique em **Publicar**.

A versão publicada não muda mais, e o estúdio volta para a aba **Modelos**. Para mudar algo depois, comece um **Novo
rascunho a partir da vN**. Para levar a versão a um cliente, use a aba **Instalações** do console: instalar, atualizar
e desfazer estão no [guia do console](PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md#instalar-um-modelo-num-escritório).
As execuções que já estão em andamento num escritório terminam na versão em que começaram.

## Um exemplo do começo ao fim

Um fluxo curto de conferência: alguém confere um pedido; se devolver, o pedido espera um dia e volta para a
conferência, no máximo três vezes.

1. Em **Novo fluxo**, crie `conferencia`. O painel **Incluir passo** abre.
2. Clique em **Tarefa de uma pessoa**. Ela vira o começo do fluxo e segue para o **Fim**.
3. Dois cliques na tarefa. Em **Título**, escreva "Conferir o pedido"; em **Decisões**, `approved, returned`; escolha
   a **Função**. Feche a janela. As duas saídas aparecem no cartão, as duas indo para o **Fim**.
4. Clique no **+** de **returned** e escolha **Espera**. A espera entra nessa saída, entre a tarefa e o Fim. Abra-a e
   confira a **Duração** (`P1D`, um dia).
5. Arraste a ponta da ligação que vai da espera ao Fim até a tarefa "Conferir o pedido". Agora o caminho volta para
   trás, e o estúdio avisa que ele não tem limite.
6. Abra a tarefa e escreva `3` em **Limite de passagens**. A saída **on_limit** aparece, ligada ao **Fim**.
7. Quando o alto do estúdio disser **Pronto para publicar**, clique em **Simular este fluxo**, depois em **Simular
   agora**. Decida **returned** uma vez e **approved** na segunda, e veja o caminho marcado no desenho.

## Montar um modelo conversando com um assistente

Você também pode pedir a um assistente de IA (o Claude Code ou o Claude Desktop, no seu computador) que escreva o
rascunho a partir de uma descrição em português, e depois corrigir no estúdio o que ele errou. O assistente usa o
**construtor de templates** do Andar 42: ele lê os modelos, escreve rascunhos, lê os problemas depois de cada
gravação, simula os fluxos na área de testes e compara versões. Ele **não publica**, não instala, não apaga e não
abre um modelo para os escritórios: isso continua com você, no console. Ele também não lê os dados de nenhum
escritório.

**Conectar (uma vez).**

1. Na **Configuração da plataforma**, aba **Assistentes**, o assistente precisa ter o uso **Construtor de templates**
   (registre-o ali se ainda não existir). O botão de configurar da linha mostra os valores a colar.
2. No Claude Code ou no Claude Desktop, inclua um servidor MCP com o endereço `https://<endereço do Andar 42>/mcp-build/`.
3. O navegador abre no Andar 42. Entre com a sua conta e clique em **Permitir** na página "Permitir que ... escreva
   rascunhos de templates?". Só um operador da plataforma vê o botão.

**Pedir.** Descreva o processo como contaria a um colega, por exemplo: "Crie um modelo `compras` para o escritório
`escritorio_modelo`. Quando chega um pedido de compra por e-mail, leia o pedido e o anexo, extraia o fornecedor, o
valor e a data; acima de 5.000, duas pessoas aprovam; depois grave uma linha na planilha." O assistente lê o guia da
linguagem e as peças disponíveis, cria o modelo (sempre privado ao escritório que você nomeou), escreve as partes em
ordem e conserta os problemas que aparecem. Peça também que ele simule o fluxo com dois ou três exemplos inventados.
Para mudar um modelo que já existe, peça um novo rascunho a partir da versão publicada e o que deve mudar; peça a
comparação com a versão publicada no fim.

**Revisar no estúdio.** Abra o rascunho no estúdio como sempre. Se o assistente gravar algo enquanto a página está
aberta, o estúdio lê o rascunho de novo quando você volta para a janela, e avisa "O rascunho mudou em outro lugar". Use
o assistente para o que ele faz bem (escrever um fluxo inteiro, as descrições dos tipos, os exemplos, as palavras,
consertar uma lista de problemas) e a tela para o resto: arrumar o desenho, renomear e religar alguns passos, escolher
perfis e parâmetros, e publicar.

Cada coisa que o assistente faz fica no registro da plataforma, com o seu nome e o do assistente.

## Perguntas frequentes

**O desenho não mostra nada.** Clique em **Ver o fluxo inteiro** (canto de baixo à esquerda). Se o fluxo for novo, ele
tem só o **Fim**: inclua o primeiro passo pelo **+**.

**Mudei a posição dos passos. Isso muda o fluxo?** Não. A posição é só do desenho: não conta como mudança do
rascunho, não cria problema e não aparece na comparação.

**Apaguei um passo sem querer.** **Ctrl+Z** (ou o botão desfazer) traz o passo de volta, com as ligações dele,
enquanto a página está aberta.

**Uma lista está cinza e diz "Sem tipos ainda" (ou "Sem fluxos ainda").** O modelo ainda não tem o que essa lista
oferece. Declare os tipos na parte **Tipos**, ou crie um fluxo, e a lista se enche.

**A simulação ficou em "running" e não andou.** Espere até meio minuto: o trabalhador de fluxos procura trabalho de
tempos em tempos. Se continuar parada, confira se o trabalhador está ligado (no ambiente local, ele sobe com o
`start_server.py`).

**Não consigo publicar.** O botão **Publicar** precisa de uma nota em **O que muda nesta versão** e de nenhum
problema. Abra o aviso vermelho do desenho para ver o que falta.

**Posso mudar um fluxo que já está num cliente?** Não diretamente: uma versão publicada não muda. Comece um novo
rascunho, mude, publique e atualize o projeto do cliente na aba **Instalações**. Se algo der errado, **Desfazer a
atualização** volta à versão anterior.

**O cliente pode mudar o fluxo?** Não. No escritório, os administradores só trocam as palavras em **Nomes e
rótulos** e os parâmetros das regras. Qualquer mudança de estrutura é pedida à equipe Andar 42.

**O assistente pode publicar o modelo?** Não. Ele só escreve rascunhos. Publicar, instalar e decidir quem pode
instalar são feitos por você, no console.

**O assistente disse que o rascunho "mudou desde que foi lido".** Você ou outra pessoa gravou o mesmo rascunho no
estúdio enquanto ele trabalhava. Ele lê o rascunho de novo e refaz a mudança dele sobre o que você gravou; nada do que
você fez se perde.
