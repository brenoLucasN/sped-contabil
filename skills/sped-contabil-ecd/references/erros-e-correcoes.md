# Erros comuns: causa e correção

Os nomes seguem as regras do manual da Receita quando existem; os do PGE podem vir como texto, então procure também pelo registro.

## Formato e contadores
| Regra | Causa | Correção |
|---|---|---|
| CODIFICACAO | arquivo salvo em UTF-8, muitas vezes após edição no bloco de notas | gerar de novo, ou regravar em ISO 8859-1 |
| QTD_CAMPOS | leiaute antigo ou `\|` dentro de um texto | trocar o pipe do histórico; conferir a versão do leiaute no ERP |
| FORMATO_NUMERICO | ponto de milhar, sinal ou ponto decimal | 1.255,42 vira 1255,42 |
| REGRA_QTD_LIN, REGRA_QTD_REG_BLC, REGRA_IGUAL_QTD_LIN_REG9999 | linhas mexidas à mão | gerar de novo; não corrigir contador manualmente |

## Plano de contas (I050 a I052)
| Regra | Causa | Correção |
|---|---|---|
| REGRA_VALIDA_NIVEL_CONTAS | conta patrimonial analítica em nível 1, 2 ou 3 | criar a sintética que falta no meio |
| REGRA_CTA_DE_NIVEL_SUPERIOR_INVALIDA | pulo de nível, ou superior que é analítica | a superior deve ser sintética e do nível imediatamente anterior |
| REGRA_NATUREZA_CONTA | natureza diferente da conta superior | corrigir a natureza; vale a partir do nível 3 |
| REGRA_I051_OBRIGATORIO | `cod_plan_ref` preenchido e conta sem mapeamento | mapear, usar `--so-movimentadas` ou deixar o plano referencial vazio |
| REGRA_AGLUTINACAO_EM_SINTETICA | conta ligada a linha totalizadora | ligar a uma linha de detalhe |

## Saldos e lançamentos (I155 a I250)
| Regra | Causa | Correção |
|---|---|---|
| REGRA_VALIDACAO_VL_LCTO_DEB/CRED | partida faltando, em geral por filtro na exportação | reexportar o lançamento completo |
| REGRA_VALIDACAO_VALOR_DEB/CRED | balancete e diário extraídos em momentos diferentes, ou lançamento não integrado | extrair os dois juntos; o relatório aponta conta e mês |
| REGRA_VALIDACAO_SALDO_INI_DIF_FIN | lançamento retroativo sem reprocessar saldos | reprocessar no ERP e exportar de novo |
| REGRA_VALIDACAO_SOMA_SALDO | conta fora da exportação, ou abertura errada | comparar a abertura com o fechamento da ECD anterior |
| REGRA_LANC_EXT_CONTA_RESULTADO | extemporâneo em conta de resultado | usar conta de PL (ajustes de exercícios anteriores) |
| REGRA_LCTO_4_FORMULA (aviso) | vários débitos com vários créditos | aceitável; desmembrar se for fácil |

Na recuperação da ECD anterior o PGE compara os saldos de abertura. Se a anterior estava errada, a abertura continua igual a ela e a correção entra como lançamento extemporâneo.

## Encerramento (I350, I355)
| Regra | Causa | Correção |
|---|---|---|
| REGRA_ENCERRAMENTO_EXERCICIO | sem lançamento tipo E na data do exercício | `--encerrar`, ou marcar como E os lançamentos do ERP |
| REGRA_VALIDACAO_SALDO_CONTA | encerramento feito antes do último ajuste | refazer o encerramento |
| REGRA_VALIDACAO_CONTA_RESULTADO | conta de resultado esquecida no encerramento | incluir a conta |

## Demonstrações (J100, J150)
| Regra | Causa | Correção |
|---|---|---|
| REGRA_EXISTEM_2_NIVEIS_1 | PL separado do passivo no nível 1 | o modo automático agrupa; no manual, criar a linha "Passivo e PL" |
| REGRA_OCO_UNICA_NIVEL_1 | receitas e despesas como duas raízes | uma única linha de nível 1: resultado do período |
| REGRA_VALIDA_BALANCO_SALDO_FIN, REGRA_VALIDA_SALDO_COM_DRE | demonstração digitada, ou conta sem I052 | recalcular a partir das contas |
| REGRA_VALIDA_ATIVO_PASSIVO | resultado não transferido ao PL | conferir o encerramento |

## Signatários (J930)
| Regra | Causa | Correção |
|---|---|---|
| REGRA_OBRIGATORIO_ASSIN_CONTADOR | falta o contador ou o segundo signatário | incluir os dois |
| REGRA_OBRIGATORIO_UM_RESP_LEGAL | nenhum ou mais de um responsável | só um com S |
| REGRA_QUALIF_INV_RESP_LEGAL | contador marcado como responsável | passar o S para a empresa ou o administrador |
