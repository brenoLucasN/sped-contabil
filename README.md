# SPED Contábil e Fiscal com o Claude

Um plugin para quem é da contabilidade e quer gastar menos tempo com o SPED. Você conversa e anexa os arquivos. O Claude confere, explica o problema em português claro e prepara o arquivo.

> **Versão inicial.** Os arquivos ainda não foram testados nos validadores da Receita (PGE e PVA). Valide lá antes de confiar no resultado. A revisão e a assinatura continuam sendo do contador.

## Qual é o seu caso?

| | SPED Contábil (ECD) | SPED Fiscal (EFD ICMS/IPI) |
|---|---|---|
| **Trata de** | Contas, lançamentos, balanço e DRE | Notas, produtos, estoque e imposto |
| **O plugin** | Monta, confere e corrige a ECD | Acha e corrige **códigos de produto que não batem** |
| **Você pede** | "Quero fazer minha ECD" | "O código da nota é um e o do cadastro é outro" |
| **Você recebe** | Planilha de andamento e o arquivo para o PGE | Planilha de decisões e a EFD corrigida para o PVA |
| **Saiba mais** | [Guia do Contábil](docs/contabil.md) | [Guia do Fiscal](docs/fiscal.md) |

Nos dois, vale a mesma regra: **ele aponta e pergunta, você decide**. Nada é inventado para o arquivo passar.

## Como começar

1. **Instale.** No Claude, pelo navegador ou app de computador, abra **Plugins › Add › Add marketplace** e cole:
   ```
   https://github.com/brenoLucasN/sped-contabil
   ```
   Depois, adicione o plugin **SPED Contábil e Fiscal** que aparece na lista.
2. **Libere os cálculos.** Em **Configurações › Capacidades**, deixe ligada a opção "Code execution and file creation" (em algumas contas, "Create and edit files").
3. **Converse.** Abra um chat e diga o que precisa, com suas palavras. Se já tiver arquivos, anexe.

Quer só experimentar? Peça: *"mostra um exemplo de ECD com uma empresa fictícia"* ou *"mostra um exemplo de códigos divergentes no SPED Fiscal"*.

## Sigilo

A ECD traz a contabilidade inteira da empresa, e a EFD e os XML trazem clientes, fornecedores e preços. Os cálculos não enviam nada para outros sites, mas o que você anexa na conversa passa pelo Claude e segue as configurações da sua conta. Verifique se isso está de acordo com o que você combinou com o cliente.

Se for relatar um problema aqui no GitHub, **não anexe arquivos reais**.

## Atualizações

- **No navegador ou app de computador:** na página de plugins, use **Check for updates** no marketplace, ou ligue **Sync automatically** para receber sozinho.
- **No Claude Code:** `claude plugin update sped-contabil-ecd@sped-contabil`

## O que já foi testado

| Teste | Contábil | Fiscal |
|---|---|---|
| Empresa fictícia, do início ao fim | ✅ Ano completo, com virada para o seguinte | ✅ Um mês, com 7 tipos de divergência |
| Erros colocados de propósito | ✅ 23 de 23 encontrados | ✅ 7 de 7 encontrados |
| Volume | ✅ 100 mil lançamentos, cerca de 10 segundos | ✅ 105 mil linhas e 5 mil itens, cerca de 11 segundos |
| Validador da Receita | ⏳ PGE: falta | ⏳ PVA: falta |
| Arquivos de um sistema real | ⏳ Falta | ⏳ Falta |
| Uso por profissionais de contabilidade | ⏳ Falta | ⏳ Falta |

Fez algum dos que faltam? Conte como foi em uma [issue](https://github.com/brenoLucasN/sped-contabil/issues), sem anexar dados reais.

---

É da área técnica? Comandos, registros cobertos e uso sem o Claude estão em [docs/tecnico.md](docs/tecnico.md).

Feito por [Breno Lucas](https://github.com/brenoLucasN), com base no Manual da ECD (Leiaute 9, janeiro de 2026) e no Guia Prático da EFD ICMS/IPI (3.2.4, julho de 2026). Projeto independente, sem vínculo com a Receita Federal ou a Anthropic.
