"""Empresa fictícia para testar o fluxo de ponta a ponta. Nenhum dado é real."""
import datetime as dt

import entrada

CONTAS = """1|ATIVO|01|S
1.1|ATIVO CIRCULANTE|01|S
1.1.01|DISPONIBILIDADES|01|S
1.1.01.001|CAIXA|01|A
1.1.01.002|BANCO CONTA MOVIMENTO|01|A
1.1.02|CLIENTES|01|S
1.1.02.001|CLIENTES NACIONAIS|01|A
1.2|ATIVO NÃO CIRCULANTE|01|S
1.2.01|IMOBILIZADO|01|S
1.2.01.001|COMPUTADORES|01|A
1.2.01.010|(-) DEPRECIAÇÃO ACUMULADA|01|A
2|PASSIVO|02|S
2.1|PASSIVO CIRCULANTE|02|S
2.1.01|OBRIGAÇÕES|02|S
2.1.01.001|FORNECEDORES|02|A
2.1.01.002|TRIBUTOS A RECOLHER|02|A
2.3|PATRIMÔNIO LÍQUIDO|03|S
2.3.01|CAPITAL SOCIAL|03|S
2.3.01.001|CAPITAL SUBSCRITO|03|A
2.3.02|RESULTADOS ACUMULADOS|03|S
2.3.02.001|LUCROS ACUMULADOS|03|A
3|RECEITAS|04|S
3.1|RECEITA OPERACIONAL|04|S
3.1.01|SERVIÇOS|04|S
3.1.01.001|RECEITA DE SERVIÇOS|04|A
3.1.02|DEDUÇÕES|04|S
3.1.02.001|(-) TRIBUTOS SOBRE SERVIÇOS|04|A
4|DESPESAS|04|S
4.1|DESPESAS OPERACIONAIS|04|S
4.1.01|ADMINISTRATIVAS|04|S
4.1.01.001|ALUGUEL|04|A
4.1.01.002|SERVIÇOS DE TERCEIROS|04|A
4.1.01.003|DEPRECIAÇÃO|04|A"""


def dados(ano=2026):
    contas = [(*l.split("|"), "", "", "") for l in CONTAS.split("\n")]
    sal = [("1.1.01.001", "", 1500.00, "D"), ("1.1.01.002", "", 48500.55, "D"), ("1.2.01.001", "", 12000.00, "D"),
           ("1.2.01.010", "", 2400.00, "C"), ("2.1.01.001", "", 3600.55, "C"), ("2.3.01.001", "", 50000.00, "C"),
           ("2.3.02.001", "", 6000.00, "C")]
    lc, n = [], 0

    def lanca(d, h, *partidas):
        nonlocal n
        n += 1
        for c, v, s in partidas:
            lc.append((str(n), d, c, "", v, s, h, "N", "", None))

    for m in range(1, 13):
        rec = round(18000 + 731.37 * m, 2); trib = round(rec * 0.0865, 2)
        fim = (dt.date(ano + m // 12, m % 12 + 1, 1) - dt.timedelta(days=1))
        lanca(dt.date(ano, m, 5), f"Pagamento de aluguel {m:02d}/{ano}", ("4.1.01.001", 3200.00, "D"), ("1.1.01.002", 3200.00, "C"))
        lanca(dt.date(ano, m, 10), "Serviços de terceiros – NF do mês", ("4.1.01.002", 5150.10, "D"), ("2.1.01.001", 5150.10, "C"))
        lanca(dt.date(ano, m, 20), "Faturamento de serviços", ("1.1.02.001", rec, "D"), ("3.1.01.001", rec, "C"))
        lanca(dt.date(ano, m, 25), "Recebimento de clientes", ("1.1.01.002", round(rec * 0.9, 2), "D"), ("1.1.02.001", round(rec * 0.9, 2), "C"))
        lanca(fim, "Tributos sobre o faturamento", ("3.1.02.001", trib, "D"), ("2.1.01.002", trib, "C"))
        lanca(fim, "Depreciação do mês", ("4.1.01.003", 200.00, "D"), ("1.2.01.010", 200.00, "C"))
    emp = dict(nome="EMPRESA FICTICIA DE TESTE LTDA", cnpj="11222333000181", uf="AM", cod_mun="1302603", municipio="MANAUS",
               nire="13200000001", dt_arq="02/03/2020", dt_ini=f"01/01/{ano}", dt_fin=f"31/12/{ano}", dt_ex_social=f"31/12/{ano}", num_ord="6",
               regime="Lucro Presumido", conta_resultado="2.3.02.001")
    sig = [("CONTADORA DE TESTE", "11144477735", "900", "", "AM000000", "AM", "contadora@exemplo.com", "92000000000",
            f"AM/{ano + 1}/1", dt.date(ano + 1, 12, 31), "N"),
           ("EMPRESA FICTICIA DE TESTE LTDA", "11222333000181", "001", "", "", "", "", "", "", None, "S")]
    return dict(empresa=entrada.empresa_padrao(emp), contas=contas, saldos_iniciais=sal, lancamentos=lc, signatarios=sig)
