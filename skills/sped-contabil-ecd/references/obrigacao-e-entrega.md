# Obrigação, prazo, multa, assinatura e substituição

Base: IN RFB 2.003/2021 e Manual da ECD, Leiaute 9, janeiro de 2026. Regras mudam; confirme na fonte quando a decisão depender disso.
Manual: https://www.gov.br/sped/pt-br/assuntos/escrituracoes-digitais/ecd

## Quem entrega
- Lucro Real: todas.
- Lucro Presumido: quem não usa livro caixa, ou distribuiu lucro sem IRRF acima da base presumida.
- Imunes e isentas: receitas, doações e similares a partir de R$ 4,8 milhões no ano.
- Simples Nacional: dispensado, salvo se recebeu aporte de capital de investidor (LC 123/2006, arts. 61-A a 61-D).
- Também: SCP nas mesmas condições, Empresa Simples de Crédito e quem mantém recursos de exportação no exterior.
- Inativas e órgãos públicos: dispensados. Quem não é obrigado pode entregar voluntariamente, sem multa por atraso.

## Prazo
Último dia útil de junho do ano seguinte. Em extinção, cisão, fusão ou incorporação: evento de janeiro a maio, até o fim de junho do mesmo ano; de junho a dezembro, até o último dia útil do mês seguinte ao evento.
A ECD vem antes da ECF, que aproveita os dados dela.

## Multa (Lei 8.218/1991, art. 12)
- Atraso: 0,02% da receita bruta por dia, até 1%.
- Informação omitida ou incorreta: 5% da operação, até 1% da receita bruta.
- Forma de apresentação descumprida: 0,5% da receita bruta.
- Cai à metade se cumprida antes de procedimento de ofício.

## Assinatura
- Mínimo de duas: contador (e-CPF, código 900) e um único responsável pela empresa.
- O responsável pode ser o e-CNPJ da empresa (código 001, forma recomendada), ou e-CPF de representante legal ou procurador.
- O contador não pode ser o responsável. Certificados A1 e A3 servem.
- Contador no J930: CRC, UF do CRC, e-mail e telefone obrigatórios; certidão de regularidade no formato UF/ano/número.
- Códigos usuais: 203 diretor, 205 administrador, 309 procurador, 801 empresário. Demais códigos: tabela do manual ou do PGE.

## Plano referencial (0000, campo 23)
1 Lucro Real; 2 Lucro Presumido; 3 financeiras Lucro Real; 4 seguradoras Lucro Real; 5 imunes e isentas; 6 financeiras imunes/isentas; 7 seguradoras imunes/isentas; 8 previdência fechada; 9 partidos; 10 financeiras Lucro Presumido.

## Erro depois de transmitir
Primeira saída: lançamento extemporâneo (tipo X) na ECD seguinte, sem conta de resultado e com o motivo no histórico. A substituição só cabe quando isso não resolve, exige Termo de Verificação (J801) assinado e só é possível até o fim do prazo da ECD do ano seguinte.
