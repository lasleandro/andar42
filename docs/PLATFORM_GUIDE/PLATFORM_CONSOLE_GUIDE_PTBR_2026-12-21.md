# Configuração da plataforma

Para os operadores da plataforma na Kognita. A plataforma tem duas partes, e nenhuma mostra dados de um escritório
(casos, tarefas, pessoas e trilhas ficam com cada escritório):

- a tela **Escritórios** (`/offices`), a casa do operador: os escritórios (os clientes) do Andar 42, criar um novo,
  suspender e reativar cada um;
- a **Configuração da plataforma** (`/platform`), o que vale para todos os escritórios, em cinco abas: **Modelos**,
  **Instalações**, **Operadores**, **Assistentes** e **Trilha**. A aba aberta fica no endereço da página (por exemplo,
  `/platform?tab=trail`), e voltar do construtor leva de novo à aba **Modelos**.

Nessas páginas o topo muda: no lugar do nome do escritório aparece **Plataforma**, as abas são **Escritórios** e
**Configuração da plataforma**, e não há busca de casos nem mensagens, que são de um escritório. A marca Andar 42, no
canto esquerdo, leva à tela Escritórios. Dentro de um escritório, a **Plataforma neste escritório** mostra o que a
plataforma faz nele (veja abaixo).

## Quem entra

O papel de operador é um **papel na plataforma**: é da pessoa, não de um escritório, e ninguém o recebe por um convite
ou por um papel no escritório. Na aba **Operadores**, em **Papéis na plataforma**, um operador vê quem tem o papel, o dá a quem já entrou
uma vez no Andar 42 (pelo e-mail, em **Incluir operador**) e o tira de outro operador. Ninguém tira o próprio papel,
para a plataforma não ficar sem operador por engano.

O primeiro operador recebe o papel pela equipe de engenharia, que também pode dá-lo ou tirá-lo pela linha de comando:

```
python scripts/platform_operator.py --grant pessoa@kognita.ai
python scripts/platform_operator.py --remove pessoa@kognita.ai
```

Com o papel, o menu da conta (o botão de três linhas, no canto superior direito) ganha **Escritórios**, que volta à
tela Escritórios de qualquer página, e **Configuração da plataforma**. Para qualquer outra pessoa, inclusive o
administrador de um escritório, essas páginas não existem: elas e as rotas respondem como não encontradas.

No ambiente de desenvolvimento, o administrador de desenvolvimento (do `.env`) é operador.

## A tela Escritórios

Depois de entrar, o operador cai na tela **Escritórios** (`/offices`). Ela também abre pelo menu da conta, pelo
nome do escritório no topo da página (**Ver todos os escritórios**) e pela aba **Escritórios** das páginas da
plataforma. A tela tem três partes:

- **Meus escritórios**: os escritórios em que você é membro, cada um com os seus papéis nele. **Abrir** leva à página
  inicial daquele escritório. Os papéis explicam por que a página inicial ("Por onde você quer começar?") muda de
  um escritório para outro: o cartão **Configuração do escritório** só aparece onde você é administrador do
  escritório ou gestor de configuração, e o cartão **Plataforma neste escritório** aparece em todos, porque o papel
  de operador é seu, não do escritório. O sandbox da plataforma, onde o construtor simula os rascunhos, aparece aqui
  com a marca **Sandbox da plataforma**: não é um cliente.
- **Outros escritórios**: os escritórios ativos ou suspensos em que você não é membro. Eles não têm **Abrir**:
  ser operador não dá acesso aos dados de um escritório. O menu **Administrar** de cada um faz o que o console já
  faz sem esses dados: **Suspender** ou **Reativar** (com confirmação), **Instalações** (abre a aba já nesse
  escritório) e **Modelos**. Os escritórios encerrados só aparecem com **Mostrar encerrados** ligado, sem ações.
- **Plataforma**: atalhos para as quatro abas da configuração da plataforma.

Os escritórios em que você é membro também têm o menu **Administrar**, ao lado de **Abrir**. No escritório em que
você está, **Suspender** aparece desativado, com o motivo: suspendê-lo encerraria a sua própria sessão. Para
suspendê-lo, abra outro escritório antes. Para trabalhar dentro de um escritório a pedido do cliente, peça ao administrador dele
um convite: com ele, o escritório passa para **Meus escritórios**, com os papéis que o administrador der.

## Criar um escritório

Na tela **Escritórios**, clique em **Novo escritório** e informe o nome, a chave (letras minúsculas, números e hífen), o domínio do Google Workspace do
cliente e o e-mail do primeiro administrador, que precisa ser desse domínio. O administrador recebe um convite de 14
dias e entra com a conta Google desse endereço; a partir daí, ele configura o escritório em **Configuração do escritório**.

Não é possível criar dois escritórios com a mesma chave ou o mesmo domínio. O script `scripts/create_tenant.py` faz o
mesmo pela linha de comando.

## Suspender e reativar

**Suspender** bloqueia o acesso de todas as pessoas do escritório e dos assistentes de IA dele: as sessões abertas
deixam de valer na próxima ação. **Reativar** devolve o acesso. O trabalho de fundo (leitura das caixas, fluxos,
avisos) não para com a suspensão: para parar o trabalho, pause os projetos na saúde do projeto (o cartão **Saúde** da configuração do escritório).

Suspender e reativar ficam no menu **Administrar** de cada escritório, na tela Escritórios, e pedem confirmação. O
escritório em que você está não pode ser suspenso. Um escritório encerrado não é reativado daqui.

## Modelos e o construtor

Um modelo é o trabalho de uma empresa descrito para o Andar 42: os fluxos, os tipos de objeto, as políticas, o plano
do caso, o escritório virtual e as palavras. Cada modelo tem versões: uma versão **publicada** não muda mais, e o
trabalho novo é feito num **rascunho** da próxima versão (um por modelo).

Na aba **Modelos**, cada modelo mostra as versões publicadas e o rascunho aberto. **Abrir o rascunho** leva ao
construtor; **Novo rascunho a partir da vN** começa um rascunho a partir da última versão publicada. Em **Novo
modelo**, informe o nome e a chave (letras minúsculas, números e sublinhado) e escolha **Quem pode instalar**: todos
os clientes, ou somente o escritório para o qual o modelo foi feito, que é o recomendado, porque o modelo descreve o
processo daquela empresa. Um modelo novo não começa vazio: ele já tem um tipo (**item**, com as situações
**received** e **done**), um fluxo de entrada (**intake**), um plano em que o caso fecha quando o item fica pronto e
as palavras disso. Assim as listas do plano e do desenho já têm o que oferecer desde a primeira tela; renomeie e amplie
a partir dali. O primeiro passo posto nesse fluxo passa a ser o início dele.

O construtor é um **estúdio** que ocupa a tela toda, no jeito dos editores de automação como o n8n: os fluxos são
desenhados arrastando passos e ligando as saídas deles, as outras partes do modelo (tipos, regras, plano do caso,
escritório, palavras e exemplos) são formulários, e tudo é salvo e conferido na hora. Antes de publicar, **Simular**
roda um fluxo numa área de testes da plataforma, sem chamar nenhum sistema, e **Comparar versões** mostra o que mudou
desde uma versão publicada. **Publicar** pede uma nota do que muda e só fica disponível quando não há nenhum problema.
Como usar o estúdio, passo a passo: o [guia do estúdio de fluxos](WORKFLOW_STUDIO_GUIDE_PTBR_2026-12-23.md).

**Bibliotecas.** Um grupo de passos que vários modelos repetem (uma triagem de e-mail, por exemplo) pode virar uma
**biblioteca**: um modelo com `kind: library` em `template.yaml`, só com fluxos, feito, conferido e publicado como
qualquer outro, e marcado para **todos os clientes**: um modelo de um escritório só descreve o trabalho dele e nunca é
copiado para outro. Uma biblioteca nunca é instalada num escritório. Um modelo usa um fluxo dela num passo **Outro
fluxo**; o estúdio copia o fluxo para dentro do modelo, e a cópia é congelada quando o modelo é publicado. Uma versão
nova da biblioteca só chega a um escritório numa versão nova do modelo, que você compara e instala como sempre.

## Instalar um modelo num escritório

Os clientes não são técnicos: quem instala e atualiza os modelos é a equipe Andar 42. Na aba **Instalações**,
escolha o **Cliente** para ver os projetos dele, com o modelo e a versão de cada um. Ali você pode:

- **Instalar um modelo**: escolha o modelo e a versão publicada, dê o nome e a chave do projeto (letras minúsculas,
  números e hífen) e clique em **Instalar**.
- **Atualizar para vN**: o projeto passa para a versão nova; as execuções em andamento terminam na versão delas.
- **Desfazer a atualização**: o projeto volta à versão anterior à última atualização.
- **Retirar**: arquiva o projeto, só enquanto nenhuma execução o usou. Nada é apagado.

Antes de aplicar, digite o **nome do cliente** para confirmar; o servidor confere o nome de novo, para a mudança
nunca ir para o escritório errado. Uma observação opcional acompanha o passo. Se a versão precisa de uma conexão que
o escritório ainda não fez, o projeto fica **Aguardando conexão** e passa a funcionar quando a conexão é feita. Cada
passo aparece para o escritório: no histórico do projeto, na trilha dele (como "Equipe Andar 42" e o seu e-mail) e
num aviso aos administradores. O console nunca mostra o trabalho do escritório, só o que foi instalado.

## Plataforma neste escritório

Dentro de um escritório em que você é membro, a tela de entrada mostra o cartão **Plataforma neste escritório**
(`/platform/office`). Ele reúne o que a plataforma faz naquele escritório: a situação dele e os projetos instalados,
com as mesmas ações da aba **Instalações**, já presas a esse escritório (sem escolher o cliente). No sandbox da
plataforma a página só avisa que ele não é um cliente. O que vale para todos os escritórios continua na
**Configuração da plataforma**.

## Assistentes de IA

A aba **Assistentes** lista os assistentes de IA que o Andar 42 conhece (por exemplo Claude, ChatGPT, Claude Code).
Cada linha mostra o nome, o Client ID, se está ativo, os usos e o alcance: quantos escritórios o permitem e quantas
conexões estão abertas. O alcance é só uma contagem: a aba não diz quais escritórios nem quem conectou.

Cada assistente tem até dois **usos**:

- **Oferecido aos escritórios**: o assistente aparece na página de assistentes de cada escritório, e o administrador
  do escritório decide se o permite. Ele lê o trabalho do escritório com as permissões de quem conecta.
- **Construtor de templates**: um operador da plataforma conecta o assistente ao construtor (`/mcp-build/`) para montar
  rascunhos de modelos conversando. Ele nunca publica nem instala.

**Registrar um assistente.** Em **Registrar assistente**, informe o nome (o que a página de consentimento mostra), o
Client ID e os endereços de retorno, um por linha, como a documentação do assistente indica: cada um em https, ou
`http://127.0.0.1:<porta>/...` para um assistente que roda no computador da pessoa. Escolha os usos. Um assistente sem
nenhum uso não é oferecido a ninguém. Se um endereço for recusado, a linha fica marcada.

**Mudar nome e usos.** No botão de editar da linha. Tirar o uso **Oferecido aos escritórios** de um assistente que
algum escritório permite, ou que tem conexões abertas, pede o nome do assistente digitado: as conexões param na próxima
chamada. A escolha de cada escritório fica guardada e volta se o uso voltar.

**Mudar os endereços de retorno.** Esses endereços recebem o código de entrada de cada pessoa que conecta o
assistente, em todos os escritórios que o permitem. Quem trocasse um endereço por um seu passaria a receber esses
códigos. Por isso a troca tem um passo próprio:

1. O passo mostra o que entra e o que sai, e o alcance do assistente.
2. Digite o nome do assistente.
3. Se você entrou no Andar 42 há mais de 5 minutos, o passo pede para entrar de novo com o Google. Os endereços
   digitados ficam guardados, e você volta a este passo depois de entrar.
4. Depois de salvar, todos os operadores veem um aviso da troca no alto da Configuração da plataforma por 7 dias, com
   quem trocou e quando. A trilha guarda a troca para sempre.

Entrar de novo prova que é você quem está no computador com a sua conta Google, e não alguém que copiou a sua sessão do
Andar 42. O Google não deixa o Andar 42 exigir a senha de novo: se a sua conta Google ainda estiver aberta no
navegador, escolher a conta basta. Por isso não deixe o computador aberto, e confira os avisos.

**Desativar e ativar.** Desativar um assistente com alcance pede o nome digitado; todas as conexões param na próxima
chamada. Ao ativar de novo, a escolha de cada escritório volta. Um assistente nunca é apagado, porque a trilha e os
consentimentos o citam.

**Configurar no assistente.** O botão de configurar mostra os valores a colar nas configurações do assistente (no
Claude Code ou no Claude Desktop, como conector MCP personalizado): o Client ID, o endereço MCP de cada uso, os
endereços de autorização e de token, e os escopos.

O assistente de um escritório (o Gemini Enterprise que o próprio escritório emite, com segredo) não aparece aqui: ele
é do escritório, que o emite, troca o segredo e o revoga na página dele.

## A trilha do console

Cada criação, suspensão, reativação, mudança de operador, mudança de modelo, mudança de assistente e instalação fica
na **Trilha do console** (aba **Trilha**), com quem fez, quando e de onde. A trilha de cada escritório mostra apenas a criação dele e o que foi
instalado, atualizado, desfeito ou retirado nele.
