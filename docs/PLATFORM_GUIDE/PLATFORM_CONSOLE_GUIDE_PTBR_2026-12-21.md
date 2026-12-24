# Configuração da plataforma

Para os operadores da plataforma na Kognita. O console cria os escritórios (os clientes) do Andar 42, suspende e
reativa cada um, monta os modelos de trabalho e os instala nos escritórios, e guarda uma trilha própria. Ele não mostra nenhum dado de um escritório: casos, tarefas, pessoas e
trilhas ficam com cada escritório.

O console tem cinco abas: **Escritórios** (a lista e o novo escritório), **Modelos**, **Instalações**, **Operadores**
e **Trilha**. A aba aberta fica no endereço da página (por exemplo, `/platform?tab=templates`), e voltar do construtor
leva de novo à aba **Modelos**.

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

Com o papel, a **Configuração da plataforma** aparece em dois lugares: como um cartão na tela de entrada (**Por onde
você quer começar?**) e no menu da conta (o botão de três linhas, no canto superior direito). Para qualquer outra
pessoa, inclusive o administrador de um escritório, o console não existe: a página e as rotas respondem como não
encontradas.

No ambiente de desenvolvimento, o administrador de desenvolvimento (do `.env`) é operador.

## A tela Escritórios

Depois de entrar, o operador cai na tela **Escritórios** (`/offices`). Ela também abre pelo nome do escritório, no
topo da página, em **Ver todos os escritórios**. A tela tem duas listas:

- **Meus escritórios**: os escritórios em que você é membro, cada um com os seus papéis nele. **Abrir** leva à página
  inicial daquele escritório. Os papéis explicam por que a página inicial ("Por onde você quer começar?") muda de
  um escritório para outro: o cartão **Configuração do escritório** só aparece onde você é administrador do
  escritório ou gestor de configuração, e o cartão **Configuração da plataforma** aparece em todos, porque o papel
  de operador é seu, não do escritório.
- **Outros escritórios**: os escritórios ativos ou suspensos em que você não é membro. Eles não têm **Abrir**:
  ser operador não dá acesso aos dados de um escritório. O menu **Administrar** de cada um faz o que o console já
  faz sem esses dados: **Suspender** ou **Reativar** (com confirmação), **Instalações** (abre a aba já nesse
  escritório) e **Modelos**. Os escritórios encerrados não aparecem.

Os escritórios em que você é membro também têm o menu **Administrar**, ao lado de **Abrir**, sem **Suspender** no
escritório em que você está. Para trabalhar dentro de um escritório a pedido do cliente, peça ao administrador dele
um convite: com ele, o escritório passa para **Meus escritórios**, com os papéis que o administrador der.

## Criar um escritório

Na aba **Escritórios**, em **Novo escritório**, informe o nome, a chave (letras minúsculas, números e hífen), o domínio do Google Workspace do
cliente e o e-mail do primeiro administrador, que precisa ser desse domínio. O administrador recebe um convite de 14
dias e entra com a conta Google desse endereço; a partir daí, ele configura o escritório em **Configuração do escritório**.

Não é possível criar dois escritórios com a mesma chave ou o mesmo domínio. O script `scripts/create_tenant.py` faz o
mesmo pela linha de comando.

## Suspender e reativar

**Suspender** bloqueia o acesso de todas as pessoas do escritório e dos assistentes de IA dele: as sessões abertas
deixam de valer na próxima ação. **Reativar** devolve o acesso. O trabalho de fundo (leitura das caixas, fluxos,
avisos) não para com a suspensão: para parar o trabalho, pause os projetos na saúde do projeto (o cartão **Saúde** da configuração do escritório).

O escritório em que você está não pode ser suspenso pelo console. Um escritório encerrado não é reativado daqui.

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

## A trilha do console

Cada criação, suspensão, reativação, mudança de operador, mudança de modelo e instalação fica na **Trilha do
console** (aba **Trilha**), com quem fez, quando e de onde. A trilha de cada escritório mostra apenas a criação dele e o que foi
instalado, atualizado, desfeito ou retirado nele.
