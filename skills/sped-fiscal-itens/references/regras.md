# Regras de item na EFD ICMS/IPI

Base: Guia Prático 3.2.4 (30/07/2026), portal do SPED:
https://www.gov.br/sped/pt-br/assuntos/escrituracoes-digitais/efd-icms-ipi

Pode haver versão mais nova. Confirme antes de afirmar regra para período recente.

## Leiaute por ano
017 em 2023, 018 em 2024, 019 em 2025, 020 em 2026 e 021 em 2027. No 021 entram CNPJ alfanumérico, IND_BENEFICIO em alguns registros e COD_PROD no C180, que esta skill não confere.

## Código do item (0200)
- É o código próprio da empresa, o mesmo na emissão de notas, na entrada e em qualquer informação ao fisco.
- Não pode ser duplicado, atribuído a itens diferentes nem reaproveitado depois.
- Se o produto muda de características, recebe código novo.
- No inventário, usa-se o código vigente no mês inventariado.
- Descrição genérica não é aceita, com exceções como consumo sem crédito e imobilizado por tipo.
- O item precisa ser usado em outro registro, ou ter 0205, 0220 ou 0221.
- O código anterior vai no 0205, e não no campo 05 do 0200.

## Notas
- Entrada de terceiros leva os itens (C170), com o código da empresa, e não o da nota.
- NF-e de emissão própria, em regra, só tem C100 e C190. O C170 é aceito em casos como C176, C177, C180 e C181.

## 0205, alteração do item
- Descrição anterior OU código anterior; se mudaram os dois, dois registros.
- O fim do uso anterior deve ser menor que a data final do arquivo, e períodos do mesmo campo não se sobrepõem.
- Sem movimento no período da mudança, informa-se no primeiro período com movimento ou no inventário.

## 0220, conversão de unidade
- O fator multiplica a unidade comercial para chegar à de estoque, e deve ser maior que zero.
- O fator da mesma unidade não muda entre arquivos.

## 0221, correlação de códigos
- Só para tipo 00 (revenda). A menor unidade aponta para ela mesma com quantidade 1.
- Cada estado define se é obrigatório, desde 2024.
- Confirmados na norma ou na página da SEFAZ: **Amazonas** (Resolução GSEFAZ 16/2014, art. 11-B, a partir de 2024) e **Mato Grosso do Sul** (Resolução 3.353/2023). Outros estados também exigem: consulte a SEFAZ antes de dizer que não precisa. Se exigir, valide com `--exigir-0221`.

## Assinatura e entrega
Mensal, com certificado A1 ou A3. O prazo é do estado. O PVA valida antes da assinatura.
