"""Planilha de conferência: mostra as divergências e recebe as decisões."""
import collections
import datetime as dt
import os

from arquivo import TIPOS, Erro
from conferir import ACOES, DIFERENTES, EMBALAGEM, MUDOU, SISTEMA, TROCAR, UNID

AZUL, MEDIO, CLARO, AMARELO, CINZA, TEXTO = "17435A", "5C8294", "DCE9ED", "FFF9E3", "6B7780", "22313A"
SEV = {"ERRO": ("9B1C1C", "FBE3E0"), "DECIDIR": ("8A5A00", "FFF1D0"), "REVISAR": ("44545E", "E8EDF0"), "AVISO": ("44545E", "E8EDF0")}
CAB, DADOS = 4, 5
# chave, título, largura, formato (c código/texto, n número, d data), preenchido pelo usuário, ajuda
DIV = [("sev", "Situação", 12, "c", 0, "ERRO: a EFD não passa assim. DECIDIR: precisa da sua resposta"), ("tipo", "O que foi encontrado", 30, "c", 0, ""), ("cod", "Código encontrado", 18, "c", 0, ""),
       ("desc", "Descrição", 38, "c", 0, ""), ("local", "Onde aparece", 38, "c", 0, ""), ("alvo", "Código sugerido", 18, "c", 0, ""), ("alvo_desc", "Descrição do sugerido", 38, "c", 0, ""),
       ("conf", "Confiança", 12, "c", 0, "Alta: código de barras ou o mesmo código. Média e baixa: confira com calma"), ("motivo", "Por quê", 46, "c", 0, ""), ("acao", "Sugestão", 24, "c", 0, ""),
       ("decisao", "Sua decisão", 28, "c", 1, "Escolha na lista. Em branco, nada é alterado"), ("certo", "Código certo", 18, "c", 1, "Já vem com o sugerido. Troque se for outro"),
       ("qtd", "Quantidade ou fator", 13, "n", 1, "Embalagem: quantas unidades dentro. Unidade: quantas unidades de estoque há em 1 da unidade da nota"),
       ("un", "Unidade", 11, "c", 1, "Unidade do código encontrado"), ("ini", "Usado de", 13, "d", 1, "Só quando o código mudou"), ("fim", "Usado até", 13, "d", 1, "Só quando o código mudou"),
       ("tipo_item", "Tipo do item", 26, "c", 1, "Só para cadastrar um item novo no 0200"), ("ncm", "NCM", 12, "c", 1, "Só para cadastrar um item novo no 0200"), ("gtin", "Código de barras", 17, "c", 1, "Só para cadastrar um item novo no 0200")]
ATO = [("cod", "Código", 18, "c", 0, ""), ("desc", "Descrição", 44, "c", 0, ""), ("sinal", "O que parece", 46, "c", 0, ""), ("alvo", "Código da menor unidade", 20, "c", 1, "O item vendido na menor unidade. Pode ser ele mesmo"),
       ("alvo_desc", "Descrição da menor unidade", 40, "c", 0, ""), ("qtd", "Quantas unidades contém", 14, "n", 1, "1 quando é a própria menor unidade"), ("ok", "Confirma?", 13, "c", 1, "Sim para gravar no 0221")]
FOR = [("forn", "CNPJ do fornecedor", 20, "c", 0, ""), ("nome", "Fornecedor", 36, "c", 0, ""), ("cod", "Código do fornecedor", 20, "c", 0, ""), ("desc", "Descrição na nota", 44, "c", 0, ""),
       ("usado", "Seu código na EFD", 22, "c", 0, ""), ("sug", "Sugestão, quando não há EFD", 52, "c", 0, "")]
ITE = [("cod", "Código", 18, "c", 0, ""), ("desc", "Descrição", 46, "c", 0, ""), ("un", "Unidade", 10, "c", 0, ""), ("tipo", "Tipo", 8, "c", 0, ""), ("ncm", "NCM", 12, "c", 0, ""), ("gtin", "Código de barras", 17, "c", 0, ""), ("efd", "Está na EFD", 13, "c", 0, "")]
REG = [("sev", "Situação", 12, "c", 0, ""), ("reg", "Registro", 11, "c", 0, ""), ("regra", "Regra", 26, "c", 0, ""), ("msg", "O que acontece", 110, "c", 0, "")]
ABAS = {"div": ("Divergências", "Decida linha a linha nas colunas amarelas. Nada é alterado sem a sua decisão.", DIV),
        "ato": ("Menor unidade", "Registro 0221: todo item de revenda aponta para a menor unidade vendida. Confirme com Sim.", ATO),
        "for": ("Fornecedores", "De-para do código do fornecedor para o seu. Serve para acertar o cadastro no sistema.", FOR),
        "ite": ("Itens", "Cadastro usado como referência.", ITE), "reg": ("Regras", "Conferência das regras de item na EFD original.", REG)}


def _est():
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    return Alignment, Border, Side, (lambda **o: Font(name="Arial", **{"size": 10, "color": TEXTO, **o})), (lambda c: PatternFill("solid", fgColor=c))


def _topo(ws, t, s, n):
    A, _, _, f, p = _est()
    for r, h in ((1, 30), (2, 20)):
        ws.row_dimensions[r].height = h
        for c in range(1, n + 1):
            ws.cell(r, c).fill = p(AZUL)
    ws["A1"], ws["A2"] = t, s
    ws["A1"].font = f(size=16, bold=True, color="FFFFFF"); ws["A2"].font = f(color="DCE9ED")
    for c in ("A1", "A2"):
        ws[c].alignment = A(vertical="center", horizontal="left", indent=1)
    ws.sheet_view.showGridLines = False


def _tabela(ws, titulo, sub, cols, linhas, folga):
    from openpyxl.comments import Comment
    from openpyxl.utils import get_column_letter as L
    A, Border, Side, f, p = _est()
    _topo(ws, titulo, sub, len(cols)); fio = Border(bottom=Side(style="hair", color="D5DEE2")); fim = CAB + len(linhas) + folga
    for i, (_, t, w, fm, ed, aj) in enumerate(cols, 1):
        x = ws.cell(CAB, i, t); x.fill = p(AZUL if ed else MEDIO); x.font = f(bold=True, color="FFFFFF"); x.alignment = A(vertical="center", horizontal="left", indent=1, wrap_text=True)
        ws.column_dimensions[L(i)].width = w
        if aj:
            x.comment = Comment(aj, "SPED Fiscal", width=260, height=80)
    ws.row_dimensions[CAB].height = 44
    F = {"n": f(), "e": f(color="0000FF")}; am = p(AMARELO); al = A(vertical="top", horizontal="left", wrap_text=True, indent=1)
    for r in range(DADOS, fim + 1):
        d = linhas[r - DADOS] if r - DADOS < len(linhas) else {}
        for i, (c, _, _, fm, ed, _) in enumerate(cols, 1):
            x = ws.cell(r, i); v = d.get(c)
            x.value = None if v in ("", None) else v
            x.border = fio; x.alignment = al; x.font = F["e" if ed else "n"]
            x.number_format = {"n": "#,##0.######", "d": "dd/mm/yyyy"}.get(fm, "@")
            if ed:
                x.fill = am
            if c == "sev" and v in SEV:
                x.font = f(bold=True, color=SEV[v][0]); x.fill = p(SEV[v][1])
    ws.auto_filter.ref = f"A{CAB}:{L(len(cols))}{max(fim, DADOS)}"
    ws.page_setup.orientation = "landscape"; ws.page_setup.fitToHeight = 0; ws.print_title_rows = f"{CAB}:{CAB}"
    ws.print_area = f"A1:{L(len(cols))}{max(CAB + len(linhas), DADOS)}"
    from openpyxl.worksheet.properties import PageSetupProperties
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    return fim


def _lista(ws, op, faixa):
    from openpyxl.worksheet.datavalidation import DataValidation
    v = DataValidation(type="list", formula1='"' + ",".join(op) + '"', allow_blank=True, showErrorMessage=True, errorTitle="Fora da lista", error="Escolha uma opção da lista.")
    ws.add_data_validation(v); v.add(faixa)


def gravar(caminho, c):
    import openpyxl
    if os.path.exists(caminho):
        raise Erro(f"{caminho} já existe; escolha outro nome para não perder decisões já tomadas")
    wb = openpyxl.Workbook(); ini = wb.active; ini.title = "Início"
    ordem = {"ERRO": 0, "DECIDIR": 1}
    div = []
    for a in sorted(c.achados, key=lambda a: (ordem.get(a["sev"], 2), a["tipo"], a["cod"])):
        v, it, b = c.vend.get(a["cod"].upper()), c.itens.get(a["cod"].upper()), c.bons.get(a["alvo"].upper(), {})
        r = (it["reg"] if it else []) + [""] * 13
        f = next((i for i in c.comp if i["cod"].upper() == a["cod"].upper()), {})
        q = float(a["qtd"]) if a["qtd"] != "" else None
        un = a["local"].split("vendido em ")[1].split(",")[0] if a["acao"] == UNID and "vendido em " in a["local"] else a["local"].split(") em ")[1].split(",")[0] if a["acao"] == UNID and ") em " in a["local"] else \
            (r[5] or (v["un"].most_common(1)[0][0] if v else f.get("un", "")))
        tp = r[6] or b.get("tipo", "")
        div.append(dict(a, decisao=None, certo=a["alvo"], qtd=int(q) if q and q.is_integer() else q, un=un.upper(), tipo_item=f"{tp} - {TIPOS[tp]}" if tp in TIPOS else "",
                        ncm=r[7] or (v or f or {}).get("ncm", ""), gtin=r[3] or (v or f or {}).get("gtin", "")))
    ite = [dict(b, efd="Sim" if k_ in c.itens else "Não") for k_, b in c.bons.items()]
    dados = {"div": div, "ato": [dict(a, ok=None) for a in c.atomicos], "for": c.fornec, "ite": ite, "reg": c.regras}
    for ch, (nome, sub, cols) in ABAS.items():
        ws = wb.create_sheet(nome); fim = _tabela(ws, nome, sub, cols, dados[ch], {"div": 60, "ato": 0}.get(ch, 0))
        ws.freeze_panes = ws.cell(DADOS, 4 if ch == "div" else 2); ws.sheet_properties.tabColor = AZUL if ch in ("div", "ato") else "B8C4CA"
        L = {x[0]: ws.cell(1, i).column_letter for i, x in enumerate(cols, 1)}
        if ch == "div":
            _lista(ws, ACOES, f"{L['decisao']}{DADOS}:{L['decisao']}{fim}"); _lista(ws, [f"{a} - {b}" for a, b in TIPOS.items()], f"{L['tipo_item']}{DADOS}:{L['tipo_item']}{fim}")
        elif ch == "ato":
            _lista(ws, ["Sim", "Não"], f"{L['ok']}{DADOS}:{L['ok']}{max(fim, DADOS)}")
    _inicio(ini, c, div)
    wb.save(caminho)


def _inicio(ws, c, div):
    from openpyxl.styles import Border, Side
    A, _, _, f, p = _est()
    for col, w in zip("ABC", (42, 16, 104)):
        ws.column_dimensions[col].width = w
    _topo(ws, "SPED Fiscal: códigos de item", "Compara o cadastro, as notas e a EFD, e recebe as suas decisões.", 3)
    e = A(vertical="center", horizontal="left", wrap_text=True, indent=1); r = 4

    def faixa(t):
        nonlocal r
        for i in range(1, 4):
            ws.cell(r, i).fill = p(CLARO)
        ws.cell(r, 1, t).font = f(bold=True, size=9, color=AZUL); ws.cell(r, 1).alignment = e; ws.row_dimensions[r].height = 20; r += 1

    def linha(a, b, t, neg=True, cor=TEXTO):
        nonlocal r
        for i, v in enumerate((a, b, t), 1):
            x = ws.cell(r, i, v); x.font = f(bold=neg and i < 3, color=cor if i == 2 else TEXTO); x.alignment = e; x.border = Border(bottom=Side(style="thin", color="E3EAED"))
        ws.row_dimensions[r].height = 15 * (1 + len(t or "") // 108) + 5; r += 1

    faixa("O QUE FOI ANALISADO")
    if c.efd:
        linha("EFD", None, f"{c.efd.nome}, CNPJ {c.efd.cnpj}, {c.efd.uf}, {c.efd.ini:%d/%m/%Y} a {c.efd.fin:%d/%m/%Y}, {len(c.itens)} itens")
    linha("Notas (XML)", None, f"{len(c.notas) - c.alheias} notas, com {len(c.vend)} códigos nas emitidas e {len(c.fornec)} nas de fornecedores" if c.notas else "não enviadas")
    linha("Cadastro de produtos", None, f"{len(c.cad)} itens" if c.cad else "não enviado; a referência foi o 0200 da EFD")
    r += 1; faixa("RESULTADO")
    n = collections.Counter(a["tipo"] for a in div)
    for t, q in n.most_common():
        linha(t, q, "Ver a aba Divergências", cor="9B1C1C")
    if c.atomicos:
        linha("Itens de revenda sem 0221", len(c.atomicos), "Ver a aba Menor unidade", cor="8A5A00")
    if not n and not c.atomicos:
        linha("Nenhuma divergência", 0, "Os códigos do cadastro, das notas e da EFD combinam.", cor="1E6B34")
    r += 1; faixa("COMO DECIDIR")
    for a, t in ((TROCAR, "O código encontrado está errado na EFD. Ex.: veio do fornecedor. Todos os registros passam a usar o código certo."),
                 (MUDOU, "O produto é o mesmo e o código foi trocado em uma data. Informe o período em que o código antigo foi usado."),
                 (EMBALAGEM, "O código encontrado é uma caixa, um fardo ou um kit. Informe o item de dentro e a quantidade. Kit com vários itens: uma linha para cada."),
                 (UNID, "O código está certo, mas a nota usa outra unidade. Informe quantas unidades de estoque cabem em 1 unidade da nota."),
                 (DIFERENTES, "Não é o item sugerido. Se faltar no 0200, é cadastrado com os dados das colunas finais."),
                 (SISTEMA, "A EFD não muda. Use quando a nota já foi emitida e o acerto é no cadastro, daqui para frente.")):
        linha(a, None, t)
    r += 1; faixa("IMPORTANTE")
    for t in ("Em branco significa não decidido: nada é alterado e a pendência continua.", "O contador deve aprovar as decisões. Nota já emitida não muda por aqui.",
              "O arquivo corrigido precisa ser validado no PVA antes da entrega. Se o período já foi transmitido, é uma retificação."):
        ws.cell(r, 1, t).font = f(); ws.cell(r, 1).alignment = e; ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3); ws.row_dimensions[r].height = 19; r += 1
    ws.sheet_properties.tabColor = "2A8C6E"; ws.page_setup.orientation = "landscape"; ws.page_setup.fitToHeight = 0
    from openpyxl.worksheet.properties import PageSetupProperties
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def ler(caminho):
    """-> {aba: [dict]} com a linha da planilha em _l"""
    import openpyxl
    wb = openpyxl.load_workbook(caminho, read_only=True, data_only=True); out = {}
    for ch in ("div", "ato", "ite"):
        nome, _, cols = ABAS[ch]
        if nome not in wb.sheetnames:
            raise Erro(f"a planilha não tem a aba {nome}: use a que foi criada por 'conferir'")
        it = wb[nome].iter_rows(values_only=True); mapa = {}; out[ch] = []
        for n, l in enumerate(it, 1):
            if not mapa:
                m = {t: c for c, t, *_ in cols}
                if sum(x in m for x in l) >= len(cols) - 2:
                    mapa = {i: m[x] for i, x in enumerate(l) if x in m}
                elif n > 10:
                    raise Erro(f"não achei o cabeçalho da aba {nome}")
                continue
            d = {c: ("" if l[i] is None else l[i]) for i, c in mapa.items() if i < len(l)}
            if any(v != "" for v in d.values()):
                d["_l"] = n; out[ch].append(d)
    return out
