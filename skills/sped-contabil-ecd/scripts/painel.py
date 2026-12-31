"""Aba Início: explica para que serve a planilha e mostra o andamento das etapas."""
import datetime as dt

from entrada import AMARELO, AZUL, CINZA, CLARO, INICIO, MEDIO, TITULOS, COLUNAS, DADOS, _estilos, _titulo, _vazio, salvar_livro
from comum import limpar

CORES = {"OK": ("1E6B34", "E3F2E6"), "FALTA": ("9B1C1C", "FBE3E0"), "CONFIRMAR": ("8A5A00", "FFF1D0"), "A DECIDIR": ("44545E", "E8EDF0")}
ABA_DA_ETAPA = ["empresa", "contas", "saldos_iniciais", "lancamentos", "empresa", "signatarios", "contas"]


def situacao(e, opcional):
    return "FALTA" if e.falta else "CONFIRMAR" if e.confirmar else "A DECIDIR" if opcional and e.revisar else "OK"


def desenhar(ws, etapas):
    from openpyxl.styles import Border, Side
    Alignment, _, _, f, p = _estilos()
    for m in list(ws.merged_cells.ranges):
        ws.unmerge_cells(str(m))
    if ws.max_row > 1:
        ws.delete_rows(1, ws.max_row)
    for c, w in zip("ABCD", (36, 17, 84, 50)):
        ws.column_dimensions[c].width = w
    _titulo(ws, "SPED Contábil (ECD)", "Planilha de andamento. O arquivo da ECD é gerado a partir do que está aqui.", 4)
    esq = Alignment(vertical="center", wrap_text=True, indent=1, horizontal="left")
    topo = Alignment(vertical="top", wrap_text=True, indent=1, horizontal="left")

    def faixa(r, t):
        for c in range(1, 5):
            ws.cell(r, c).fill = p(CLARO)
        ws.cell(r, 1, t).font = f(bold=True, size=9, color=AZUL); ws.cell(r, 1).alignment = esq; ws.row_dimensions[r].height = 20

    faixa(4, "COMO FUNCIONA")
    for r, (a, b) in enumerate((
            ("1. Seus arquivos", "Você envia ao Claude o plano de contas, o Diário, o balancete ou a ECD anterior."),
            ("2. Esta planilha", "O Claude organiza tudo aqui. Você pode conferir, corrigir e completar."),
            ("3. Arquivo da ECD (.txt)", "Sai direto desta planilha. Mudou algo aqui? Peça para gerar de novo."),
            ("4. PGE da Receita", "Você importa o .txt, valida, assina com o contador e transmite.")), 5):
        ws.cell(r, 1, a).font = f(bold=True); ws.cell(r, 2, b).font = f(); ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=4)
        ws.cell(r, 1).alignment = ws.cell(r, 2).alignment = esq; ws.row_dimensions[r].height = 19

    obrig = etapas[:-1]; prontas = sum(not e.bloqueia for e in obrig)
    faixa(10, "ANDAMENTO")
    x = ws.cell(11, 1, f"{prontas} de {len(obrig)} etapas prontas"); x.font = f(size=14, bold=True, color=AZUL); x.alignment = esq
    x = ws.cell(11, 2, "Pronta para gerar a ECD" if prontas == len(obrig) else "Ainda não dá para gerar: veja o que falta abaixo")
    x.font = f(bold=True, color="1E6B34" if prontas == len(obrig) else "9B1C1C"); x.alignment = esq
    ws.merge_cells("B11:C11")
    x = ws.cell(11, 4, f"Conferido em {dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))):%d/%m/%Y}"); x.font = f(size=9, color=CINZA); x.alignment = Alignment(horizontal="right", vertical="center")
    ws.row_dimensions[11].height = 28
    for c, t in enumerate(("Etapa", "Situação", "O que falta ou precisa de atenção", "Onde encontrar"), 1):
        x = ws.cell(12, c, t); x.font = f(bold=True, color="FFFFFF"); x.fill = p(MEDIO); x.alignment = esq
    ws.row_dimensions[12].height = 22
    fio = Border(bottom=Side(style="thin", color="D5DEE2"))
    for i, e in enumerate(etapas):
        r = 13 + i; s = situacao(e, e is etapas[-1])
        itens = ["Falta: " + m for m in e.falta] + ["Confirmar: " + m for m in e.confirmar] + ["Revisar: " + m for m in e.revisar]
        itens = itens or [m[:1].upper() + m[1:] for m in e.ok]
        extra = len(itens) - 8
        texto = "\n".join(itens[:8]) + (f"\n... e mais {extra}" if extra > 0 else "")
        a = ws.cell(r, 1, f"{i + 1}. {e.nome}" + (" (opcional)" if e is etapas[-1] else ""))
        a.hyperlink = f"#'{TITULOS[ABA_DA_ETAPA[i]][0]}'!A1"; a.font = f(bold=True, color=AZUL, underline="single")
        b = ws.cell(r, 2, s); b.font = f(bold=True, color=CORES[s][0]); b.fill = p(CORES[s][1])
        ws.cell(r, 3, texto).font = f(); ws.cell(r, 4, e.onde[:1].upper() + e.onde[1:] if s != "OK" else None).font = f(size=9, color=CINZA)
        for c in range(1, 5):
            ws.cell(r, c).alignment = topo; ws.cell(r, c).border = fio
        b.alignment = Alignment(horizontal="center", vertical="top")
        n = sum(1 + len(t) // 88 for t in texto.split("\n"))
        ws.row_dimensions[r].height = min(max(n, 1 + len(e.onde) // 48 if s != "OK" else 1) * 13.5 + 6, 400)
    r = 13 + len(etapas) + 1
    faixa(r, "LEGENDA")
    for k, (cor, t) in enumerate(((AMARELO, "Preencha ou corrija"), (AZUL, "Coluna obrigatória (*)"), (MEDIO, "Coluna opcional"), ("FBE3E0", "Problema: conta não cadastrada ou total que não fecha")), 1):
        ws.cell(r + k, 1).fill = p(cor); x = ws.cell(r + k, 2, t); x.font = f(); ws.merge_cells(start_row=r + k, start_column=2, end_row=r + k, end_column=4); x.alignment = esq
    ws.freeze_panes = "A3"; ws.sheet_properties.tabColor = "2A8C6E"
    ws.page_setup.orientation = "landscape"; ws.page_setup.fitToHeight = 0
    from openpyxl.worksheet.properties import PageSetupProperties
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)


def formulas_do_usuario(wb):
    """Colunas de dados com fórmula: regravar por aqui apagaria o resultado já calculado delas."""
    achou = []
    for aba, (nome, *_) in TITULOS.items():
        if nome in wb.sheetnames:
            autos = {i for i, c in enumerate(COLUNAS.get(aba, []), 1) if c[3] == "a"}
            for l in wb[nome].iter_rows(min_row=5 if aba == "empresa" else DADOS):
                achou += [f"{nome}!{c.coordinate}" for c in l if c.data_type == "f" and c.column not in autos]
    return achou


def atualizar(caminho, etapas, L=None):
    """Regrava só a aba Início (e os nomes automáticos). Devolve um aviso, ou None."""
    import openpyxl
    if not str(caminho).lower().endswith(".xlsx"):
        return None
    wb = openpyxl.load_workbook(caminho)
    if INICIO not in wb.sheetnames:
        return None
    fx = formulas_do_usuario(wb)
    if fx:
        return f"a aba Início não foi atualizada: há fórmulas nos dados ({', '.join(fx[:3])}). Cole como valores."
    desenhar(wb[INICIO], etapas)
    for nome, *_ in list(TITULOS.values())[1:]:   # planilhas criadas antes de o filtro existir em todas as abas
        if nome in wb.sheetnames and not wb[nome].auto_filter.ref and wb[nome].max_row >= DADOS:
            ws = wb[nome]; ws.auto_filter.ref = f"A{DADOS - 1}:{ws.cell(1, ws.max_column).column_letter}{ws.max_row}"
    if L is not None and L.contas:
        for aba in ("saldos_iniciais", "lancamentos"):
            ks = [c[0] for c in COLUNAS[aba]]; ct = ks.index("conta"); au = [c[3] for c in COLUNAS[aba]].index("a")
            for l in wb[TITULOS[aba][0]].iter_rows(min_row=DADOS):
                if not _vazio(l[ct].value) and l[au].data_type != "f":
                    l[au].value = L.contas.get(limpar(l[ct].value), {}).get("nome", "conta não cadastrada")
    wb.active = 0
    for ws in wb.worksheets:
        ws.sheet_view.tabSelected = ws.title == INICIO
    salvar_livro(wb, caminho)
