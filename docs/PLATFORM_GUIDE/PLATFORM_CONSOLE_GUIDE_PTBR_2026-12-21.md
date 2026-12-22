# Configuração da plataforma

Para os operadores da plataforma na Kognita. O console cria os escritórios (os clientes) do Andar 42, suspende e
reativa cada um, e guarda uma trilha própria. Ele não mostra nenhum dado de um escritório: casos, tarefas, pessoas e
trilhas ficam com cada escritório.

## Quem entra

O papel de operador é um **papel na plataforma**: é da pessoa, não de um escritório, e ninguém o recebe por um convite
ou por um papel no escritório. Em **Papéis na plataforma**, um operador vê quem tem o papel, o dá a quem já entrou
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

## Criar um escritório

Em **Novo escritório**, informe o nome, a chave (letras minúsculas, números e hífen), o domínio do Google Workspace do
cliente e o e-mail do primeiro administrador, que precisa ser desse domínio. O administrador recebe um convite de 14
dias e entra com a conta Google desse endereço; a partir daí, ele configura o escritório em **Configuração do escritório**.

Não é possível criar dois escritórios com a mesma chave ou o mesmo domínio. O script `scripts/create_tenant.py` faz o
mesmo pela linha de comando.

## Suspender e reativar

**Suspender** bloqueia o acesso de todas as pessoas do escritório e dos assistentes de IA dele: as sessões abertas
deixam de valer na próxima ação. **Reativar** devolve o acesso. O trabalho de fundo (leitura das caixas, fluxos,
avisos) não para com a suspensão: para parar o trabalho, pause os projetos na saúde do projeto (o cartão **Saúde** da configuração do escritório).

O escritório em que você está não pode ser suspenso pelo console. Um escritório encerrado não é reativado daqui.

## A trilha do console

Cada criação, suspensão, reativação e mudança de operador fica na **Trilha do console**, com quem fez, quando e de
onde. Essa trilha é só do console: a trilha de cada escritório mostra apenas a criação dele.
