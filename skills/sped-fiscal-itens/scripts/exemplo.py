"""Empresa fictícia do Amazonas com um caso de cada divergência. Nenhum dado é real."""
import os

from arquivo import Efd, Erro

CNPJ, FORN = "11222333000181", "44555666000181"
# código, descrição, unidade, NCM, GTIN, tipo
CAD = [("100", "REFRIGERANTE GUARANA LATA 350ML", "UN", "22021000", "7890000000109", "00"), ("45", "BISCOITO AGUA E SAL 400G", "UN", "19053100", "7890000000451", "00"),
       ("CAFE500", "CAFE TORRADO E MOIDO 500G", "UN", "09012100", "7890000005005", "00"), ("310", "DETERGENTE NEUTRO 500ML", "UN", "34025000", "7890000003100", "00"),
       ("320", "ARROZ BRANCO TIPO 1 5KG", "UN", "10063021", "7890000003209", "00"), ("321", "ARROZ BRANCO TIPO 1 5KG", "UN", "10063021", "", "00"),
       ("500", "PAPEL A4 500 FOLHAS", "UN", "48025610", "7890000005005"[:0], "07")]


def _gt(s):
    d = [int(x) for x in s.zfill(13)[:12]]
    return s[:-1] + str((10 - sum(x * (1 if i % 2 == 0 else 3) for i, x in enumerate(d)) % 10) % 10) if s else ""


def cadastro():
    return [(*c[:4], _gt(c[4]), c[5]) for c in CAD]


def _xml(chave, n, data, emit, dest, itens):
    det = "".join(f'<det nItem="{i}"><prod><cProd>{c}</cProd><cEAN>{g or "SEM GTIN"}</cEAN><xProd>{d}</xProd><NCM>{ncm}</NCM><CFOP>5102</CFOP><uCom>{u}</uCom><qCom>{q}</qCom>'
                  f'<cEANTrib>{gt or "SEM GTIN"}</cEANTrib><uTrib>{ut}</uTrib><qTrib>{qt}</qTrib></prod></det>' for i, (c, d, ncm, g, u, q, gt, ut, qt) in enumerate(itens, 1))
    return (f'<?xml version="1.0" encoding="UTF-8"?><nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00"><NFe><infNFe Id="NFe{chave}" versao="4.00"><ide><mod>55</mod><nNF>{n}</nNF><dhEmi>{data}T10:00:00-04:00</dhEmi></ide>'
            f'<emit><CNPJ>{emit}</CNPJ><xNome>{"FORNECEDOR FICTICIO" if emit == FORN else "EMPRESA FICTICIA"}</xNome></emit><dest><CNPJ>{dest}</CNPJ></dest>{det}</infNFe></NFe></nfeProc>')


def criar(pasta):
    if os.path.exists(pasta) and os.listdir(pasta):
        raise Erro(f"{pasta} não está vazia")
    os.makedirs(os.path.join(pasta, "xml"), exist_ok=True)
    c = {x[0]: x for x in cadastro()}
    with open(os.path.join(pasta, "produtos.csv"), "w", encoding="utf-8") as f:
        f.write("Código;Descrição;Unidade;NCM;Código de barras;Tipo\n" + "\n".join(";".join(x) for x in cadastro()) + "\n")
    p = lambda k, q=1, u="UN": (k, c[k][1], c[k][3], c[k][4], u, q, c[k][4], "UN", q)
    E = "1326" + "0" * 40
    ch = lambda n: E[:-len(str(n))] + str(n)
    notas = [
        (ch(1), 1, "2026-11-05", CNPJ, "99888777000199", [("200", "REFRIGERANTE GUARANA LATA CX C/12", "22021000", "", "CX", 5, c["100"][4], "UN", 60), p("100", 10)]),
        (ch(2), 2, "2026-11-08", CNPJ, "99888777000199", [("CAFE-OLD", "CAFE TORRADO E MOIDO 500G", "09012100", c["CAFE500"][4], "UN", 8, c["CAFE500"][4], "UN", 8)]),
        (ch(3), 3, "2026-11-20", CNPJ, "99888777000199", [p("CAFE500", 4), ("00045", "BISCOITO AGUA E SAL 400G", "19053100", "", "UN", 6, "", "UN", 6)]),
        (ch(4), 4, "2026-11-21", CNPJ, "99888777000199", [("310", "VASSOURA DE PELO 30CM", "96039000", "", "UN", 2, "", "UN", 2)]),
        (ch(901), 901, "2026-11-03", FORN, CNPJ, [("F-778", "BISCOITO AGUA SAL PCT 400G", "19053100", c["45"][4], "UN", 100, c["45"][4], "UN", 100), ("F-900", "DETERGENTE NEUTRO CX", "34025000", "", "CX", 2, c["310"][4], "UN", 48)]),
    ]
    for x in notas:
        open(os.path.join(pasta, "xml", f"{x[0]}.xml"), "w", encoding="utf-8").write(_xml(*x))
    i = lambda k: ["0200", c[k][0], c[k][1], c[k][4], "", c[k][2], c[k][5], c[k][3], "", c[k][3][:2], "", "", ""]
    c170 = lambda n, k, q, u, v: ["C170", n, k, "", q, u, v, "", "0", "000", "1102", ""] + [""] * 26
    R = [["0000", "020", "0", "01112026", "30112026", "EMPRESA FICTICIA LTDA", CNPJ, "", "AM", "041234567", "1302603", "", "", "A", "1"], ["0001", "0"], ["0005", "FICTICIA", "69000000", "RUA A", "1", "", "CENTRO", "", "", ""],
         ["0150", "F1", "FORNECEDOR FICTICIO", "1058", FORN, "", "", "1302603", "", "RUA B", "2", "", ""], ["0190", "UN", "UNIDADE"], ["0190", "CX", "CAIXA"],
         i("100"), i("45"), ["0200", "F-778", "BISCOITO AGUA SAL PCT 400G", "", "", "UN", "00", "19053100", "", "19", "", "", ""], i("CAFE500"), i("310"), i("320"), i("500"), ["0990", "0"],
         ["B001", "1"], ["B990", "0"], ["C001", "0"],
         ["C100", "0", "1", "F1", "55", "00", "1", "901", ch(901), "03112026", "04112026", "480,00", "0", "", "", "480,00", "9"] + [""] * 12, c170("1", "F-778", "100", "UN", "300,00"), c170("2", "310", "2", "CX", "180,00"),
         ["C190", "000", "1102", "0", "480,00", "0", "0", "0", "0", "0", "0", ""], ["C990", "0"], ["D001", "1"], ["D990", "0"], ["E001", "1"], ["E990", "0"], ["G001", "1"], ["G990", "0"],
         ["H001", "0"], ["H005", "30112026", "500,00", "01"], ["H010", "45", "UN", "40", "3", "120,00", "0", "", "", "", ""], ["H010", "F-778", "UN", "60", "3", "180,00", "0", "", "", "", ""],
         ["H010", "320", "UN", "10", "18", "180,00", "0", "", "", "", ""], ["H010", "500", "UN", "1", "20", "20,00", "0", "", "", "", ""], ["H990", "0"], ["K001", "1"], ["K990", "0"], ["1001", "1"], ["1990", "0"]]
    e = Efd(R); e.recontar(); e.gravar(os.path.join(pasta, "EFD.txt"))
