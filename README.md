# SPED Contábil com o Claude

Você entrega o plano de contas e os lançamentos. O Claude monta a ECD, confere as contas e mostra, em português claro, o que não fecha, em qual conta e em qual mês.

> **Versão inicial.** Os arquivos ainda não foram testados no PGE da Receita. Importe e valide lá antes de confiar no resultado. A revisão e a assinatura continuam sendo do contador.

## No que ajuda

| Você tem | Você pede | Você recebe |
|---|---|---|
| A ECD do ano passado | "Aproveita esta ECD para começar 2026" | Planilha com plano de contas, plano referencial, saldos de abertura e signatários já preenchidos |
| Lançamentos em Excel ou CSV | "Gera minha ECD" | Arquivo `.txt` para importar no PGE, com balanço e DRE montados |
| Uma ECD do seu sistema | "Confere este arquivo" | Lista de erros com a conta, o mês e como corrigir |
| Uma ECD que você não conhece | "Resume esta ECD" | Balanço, DRE e movimento mês a mês |

Na conversa, fica mais ou menos assim:

> **Você:** confere essa ECD pra mim
>
> **Claude:** Achei um lançamento que não fecha. O nº 1, de aluguel, em janeiro, tem 3.300,00 a débito e 3.200,00 a crédito. Por isso o saldo da conta 4.1.01.001 também não bate. Qual dos dois valores está certo?

Ele aponta a diferença e pergunta. Não inventa lançamento para fechar.

## Não precisa ter tudo pronto

Diga *"quero fazer minha ECD"* e mande o que tiver, mesmo pela metade. O Claude:

1. faz algumas perguntas rápidas: regime, período, se há ECD anterior e de onde vêm os lançamentos;
2. mostra quantas das 6 etapas já estão prontas;
3. pede o que falta aos poucos e diz onde encontrar cada coisa.

> **Claude:** Já temos 4 de 6 etapas. Não achei nenhum lançamento em maio. Ficou faltando na exportação ou a empresa não teve movimento?

O arquivo só é gerado quando não há pendência. Se precisar parar, guarde a planilha de andamento e anexe outro dia para continuar.

## Como começar

1. **Instale.** No Claude, pelo navegador ou app de computador, abra **Plugins › Add › Add marketplace** e cole:
   ```
   https://github.com/brenoLucasN/sped-contabil
   ```
   Depois, adicione o plugin **SPED Contábil (ECD)** que aparece na lista.
2. **Libere os cálculos.** Em **Configurações › Capacidades**, deixe ligada a opção "Code execution and file creation" (em algumas contas, "Create and edit files").
3. **Converse.** Abra um chat e escreva *"quero fazer minha ECD"*. Se já tiver arquivos, anexe.

Quer só experimentar? Peça: *"mostra um exemplo de ECD com uma empresa fictícia"*.

## O que ele vai pedir

- A ECD do ano anterior, se existir. É o que mais economiza tempo.
- Os lançamentos do período, com data, conta, valor, débito ou crédito e histórico.
- A conta do patrimônio líquido que recebe o lucro ou prejuízo.
- Os dados do contador (CPF, CRC e certidão) e do responsável pela empresa.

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

---

É da área técnica? Comandos, registros cobertos e uso sem o Claude estão em [docs/tecnico.md](docs/tecnico.md).

Feito por [Breno Lucas](https://github.com/brenoLucasN), com base no Manual da ECD, Leiaute 9, de janeiro de 2026. Projeto independente, sem vínculo com a Receita Federal ou a Anthropic.
