# SPED Contábil com o Claude

Você entrega o plano de contas e os lançamentos. O Claude monta a ECD, confere as contas e mostra, em português claro, o que não fecha, em qual conta e em qual mês.

> **Versão inicial.** Os arquivos ainda não foram testados no PGE da Receita. Importe e valide lá antes de confiar no resultado. A revisão e a assinatura continuam sendo do contador.

## No que ajuda

| Você tem | Você pede | Você recebe |
|---|---|---|
| A ECD do ano passado | "Aproveita esta ECD para começar 2026" | Planilha com plano de contas, plano referencial, saldos de abertura e signatários já preenchidos |
| Lançamentos em Excel ou CSV | "Gera minha ECD" | Planilha organizada para conferir e arquivo `.txt` para importar no PGE, com balanço e DRE montados |
| Uma ECD do seu sistema | "Confere este arquivo" | Lista de erros com a conta, o mês e como corrigir |
| Uma ECD que você não conhece | "Resume esta ECD" | Balanço, DRE e movimento mês a mês |

Na conversa, fica mais ou menos assim:

> **Você:** confere essa ECD pra mim
>
> **Claude:** Achei um lançamento que não fecha. O nº 1, de aluguel, em janeiro, tem 3.300,00 a débito e 3.200,00 a crédito. Por isso o saldo da conta 4.1.01.001 também não bate. Qual dos dois valores está certo?

Ele aponta a diferença e pergunta. Não inventa lançamento para fechar.

## Como começar

1. **Instale.** No Claude, pelo navegador ou app de computador, abra **Plugins › Add › Add marketplace** e cole:
   ```
   https://github.com/brenoLucasN/sped-contabil
   ```
   Depois, adicione o plugin **SPED Contábil (ECD)** que aparece na lista.
2. **Libere os cálculos.** Em **Configurações › Capacidades**, deixe ligada a opção "Code execution and file creation" (em algumas contas, "Create and edit files").
3. **Converse.** Abra um chat e escreva *"quero fazer minha ECD"*. Se já tiver arquivos, anexe.

Quer só experimentar? Peça: *"mostra um exemplo de ECD com uma empresa fictícia"*.

## Ele conduz você, passo a passo

Não precisa ter tudo pronto. Mande o que tiver, mesmo pela metade.

Primeiro, o Claude olha os arquivos e pergunta só o que não encontrou neles: regime tributário, período, se existe ECD anterior e de onde vêm os lançamentos. Depois, vai pedindo o que falta, no máximo três coisas por vez, até completar 6 etapas:

| Etapa | O que precisa | Onde costuma estar |
|---|---|---|
| 1. Empresa e período | CNPJ, NIRE (se houver), município, regime e datas | Cartão do CNPJ, contrato social, último livro Diário |
| 2. Plano de contas | Código, nome, hierarquia e natureza das contas | Sistema contábil ou ECD anterior |
| 3. Saldos de abertura | Saldo de cada conta no início do período | Balancete de fechamento anterior ou ECD anterior |
| 4. Lançamentos | Data, conta, valor, débito ou crédito e histórico | Diário ou razão, em Excel ou CSV |
| 5. Encerramento | A conta do PL que recebe o lucro ou prejuízo | Com o contador |
| 6. Assinaturas | Dados do contador, com CRC, e do responsável | Contador e empresa; certidão no site do CRC |

**Atalho:** a ECD do ano anterior adianta quase todas as etapas de uma vez. Se tiver, comece por ela.

> **Claude:** Recebi o plano de contas e o Diário. Já temos 4 de 6 etapas. Não achei nenhum lançamento em maio. Ficou faltando na exportação ou a empresa não teve movimento?

## A planilha é a base da ECD

Tudo que você envia é organizado em uma planilha, e **o arquivo final sai direto dela**:

> seus arquivos → **planilha** → arquivo da ECD (`.txt`) → PGE

Corrigiu um valor na planilha? Peça para gerar de novo, e a ECD muda junto. Você não precisa montá-la: o Claude preenche e entrega para você conferir.

A aba **Início** mostra o que está pronto, o que falta e onde encontrar:

![Aba Início, com o andamento de cada etapa](docs/img/inicio.png)

Nas outras abas, os totais conferem débito e crédito, e conta que não existe no plano fica em vermelho:

![Aba Lançamentos, com totais e uma conta não cadastrada em destaque](docs/img/lancamentos.png)

**Muitos itens?** Use as setas de filtro nos cabeçalhos para ver só uma conta, um mês ou um histórico. Em Lançamentos, o topo soma o débito e o crédito do que está filtrado. Filtrar não tira nada da ECD: o arquivo sempre sai com tudo.

**Precisou parar?** Guarde a planilha. Outro dia, anexe em um chat novo e continue de onde estava.

*Imagens com dados de uma empresa fictícia.*

## O que ele percebe sozinho

**Só gera o arquivo depois que você resolver ou confirmar:**

- mês sem nenhum lançamento
- falta de saldos de abertura
- lançamento ou saldos de abertura que não fecham
- conta usada que não está no plano de contas
- dados da empresa, do contador ou do responsável incompletos
- empresa do Simples, que em geral é dispensada da ECD

**Pergunta, mas não trava:**

- despesa que aparece quase todo mês e some em um ("esqueceram o aluguel de maio?")
- mês com movimento bem abaixo do normal
- certidão do CRC vencida
- conta do ativo com saldo credor, como caixa negativo

## Antes de entregar

1. Confira o balanço e a DRE com o seu balancete.
2. Importe o arquivo no **PGE** e valide.
3. Contador e responsável assinam, e a transmissão é feita por lá.

O PGE acusou algum erro? Cole o relatório na conversa e peça ajuda para corrigir.

## O que ainda não faz

Atende o caso mais comum, o **Livro Diário Geral (G)**. Ficam de fora:

- notas explicativas e DLPA/DMPL
- ECD substituta
- SCP, balanços consolidados e moeda funcional
- livros auxiliares e escrituração resumida
- mudança de plano de contas no meio do caminho

Se a sua empresa precisa de algum desses itens, parte pode ser completada direto no PGE.

## Sigilo

A ECD traz a contabilidade inteira da empresa. Os cálculos não enviam nada para outros sites, mas o que você anexa na conversa passa pelo Claude e segue as configurações da sua conta. Verifique se isso está de acordo com o que você combinou com o cliente.

Se for relatar um problema aqui no GitHub, **não anexe arquivos reais**.

## Atualizações

- **No navegador ou app de computador:** na página de plugins, use **Check for updates** no marketplace, ou ligue **Sync automatically** para receber sozinho.
- **No Claude Code:** `claude plugin update sped-contabil-ecd@sped-contabil`

## O que já foi testado

| Teste | Situação |
|---|---|
| Ano completo de uma empresa fictícia, com virada para o ano seguinte | ✅ Feito |
| 23 erros colocados de propósito em uma ECD | ✅ Todos encontrados |
| 23 situações de preenchimento, a maioria com dados faltando | ✅ Todas como esperado |
| 100 mil lançamentos em um só arquivo | ✅ Gerado em cerca de 10 segundos |
| Importação e validação no PGE da Receita | ⏳ Falta |
| Dados exportados de um sistema contábil real | ⏳ Falta |
| Uso por profissionais de contabilidade | ⏳ Falta |

Fez algum dos que faltam? Conte como foi em uma [issue](https://github.com/brenoLucasN/sped-contabil/issues), sem anexar dados reais.

---

É da área técnica? Comandos, registros cobertos e uso sem o Claude estão em [docs/tecnico.md](docs/tecnico.md).

Feito por [Breno Lucas](https://github.com/brenoLucasN), com base no Manual da ECD, Leiaute 9, de janeiro de 2026. Projeto independente, sem vínculo com a Receita Federal ou a Anthropic.
