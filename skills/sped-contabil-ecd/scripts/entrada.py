"""Planilha de andamento: leitura (.xlsx ou pasta de .csv) e criação.

A planilha é a fonte da ECD: tudo que sai no .txt vem dela. O usuário vê nomes em português;
o código usa os nomes curtos (chaves), que também servem de cabeçalho nos CSVs.
"""
import csv
import datetime as dt
import io
import os
import re

from comum import NATUREZA, NATUREZA_TEXTO, ErroEntrada, codigo, limpar, para_centavos, para_data, sem_acento

SIM_NAO = ["Sim", "Não"]
LISTAS = {
    "regime": ["Lucro Real", "Lucro Presumido", "Imune ou isenta", "Simples Nacional", "Simples - entrega voluntária"],
    "ind_sit_ini_per": ["0 - Normal", "1 - Abertura da empresa", "2 - Cisão/fusão/incorporação", "3 - Ficou obrigada no ano"],
    "ind_sit_esp": ["1 - Cisão", "2 - Fusão", "3 - Incorporação", "4 - Extinção"],
    "cod_plan_ref": ["1 - Lucro Real", "2 - Lucro Presumido", "5 - Imunes e isentas", "Não mapear agora"],
    "encerramento": ["Anual", "Trimestral"], "sem_saldo_abertura": SIM_NAO, "ind_grande_porte": SIM_NAO, "ind_mudanc_pc": SIM_NAO,
    "ind_centralizada": ["0 - Centralizada", "1 - Descentralizada"],
    "natureza": ["Ativo", "Passivo", "Patrimônio Líquido", "Resultado", "Compensação", "Outras"],
    "tipo_conta": ["Sintética", "Analítica"], "tipo_lcto": ["Normal", "Encerramento", "Extemporâneo"],
    "cod_assin": ["900 - Contador", "001 - e-CNPJ da empresa", "205 - Administrador", "203 - Diretor", "801 - Empresário",
                  "309 - Procurador", "999 - Outro"],
    "responsavel": SIM_NAO, "tipo_dem": ["ATIVO", "PASSIVO", "DRE"],
}

# chave, padrão, explicação, nome na planilha, seção, obrigatório, formato
_EMP = [
    ("nome", "", "Igual ao do cartão do CNPJ", "Nome empresarial", "IDENTIFICAÇÃO", 1, "t"),
    ("cnpj", "", "14 posições, com ou sem pontuação", "CNPJ", "", 1, "t"),
    ("uf", "", "Sigla do estado, ex.: AM", "UF", "", 1, "t"),
    ("municipio", "", "Nome do município da sede", "Município", "", 1, "t"),
    ("cod_mun", "", "7 dígitos, tabela do IBGE", "Código IBGE do município", "", 0, "t"),
    ("nire", "", "11 dígitos. Vazio se a empresa não tem registro na Junta Comercial", "NIRE", "", 0, "t"),
    ("ie", "", "", "Inscrição estadual", "", 0, "t"),
    ("im", "", "", "Inscrição municipal", "", 0, "t"),
    ("dt_arq", "", "Data em que o contrato social foi arquivado na Junta", "Arquivamento do contrato social", "", 0, "d"),
    ("regime", "", "Do período da ECD. Simples em geral é dispensado", "Regime tributário", "PERÍODO", 1, "l"),
    ("dt_ini", "", "Ex.: 01/01/2026", "Início do período", "", 1, "d"),
    ("dt_fin", "", "Ex.: 31/12/2026", "Fim do período", "", 1, "d"),
    ("dt_ex_social", "", "Quase sempre 31/12", "Encerramento do exercício", "", 1, "d"),
    ("ind_sit_ini_per", "0", "Mude só se a empresa abriu, passou por reorganização ou ficou obrigada no meio do ano", "Situação no início do período", "", 0, "l"),
    ("ind_sit_esp", "", "Só em cisão, fusão, incorporação ou extinção", "Situação especial", "", 0, "l"),
    ("num_ord", "1", "Continua a numeração do último livro Diário", "Número do livro", "LIVRO E ENCERRAMENTO", 1, "t"),
    ("nat_livr", "DIARIO GERAL", "", "Natureza do livro", "", 1, "t"),
    ("conta_resultado", "", "Código da conta do PL que recebe o lucro ou prejuízo, ex.: lucros acumulados", "Conta que recebe o resultado", "", 1, "t"),
    ("encerramento", "anual", "Trimestral se as contas de resultado são zeradas a cada trimestre", "Encerramento do resultado", "", 0, "l"),
    ("sem_saldo_abertura", "", "Marque Sim só se nenhuma conta tinha saldo no início, como em empresa nova", "Começa sem saldos", "CONFIRMAÇÕES", 0, "l"),
    ("meses_sem_movimento", "", "Meses em que realmente não houve lançamento, ex.: 05/2026, 06/2026", "Meses sem movimento", "", 0, "t"),
    ("cod_plan_ref", "", "Mapear agora adianta a ECF. Se escolher um plano, todas as contas precisam do código", "Plano referencial", "AJUSTES DO CONTADOR", 0, "l"),
    ("nivel_demonstracao", "3", "Nível do plano de contas que aparece como linha no balanço e na DRE", "Nível de detalhe das demonstrações", "", 0, "t"),
    ("ind_grande_porte", "0", "Sim se a empresa é obrigada a ter auditoria", "Auditoria independente", "", 0, "l"),
    ("ind_centralizada", "0", "Descentralizada se as filiais têm escrituração própria", "Escrituração", "", 0, "l"),
    ("ind_mudanc_pc", "0", "Em relação à ECD anterior", "Plano de contas mudou", "", 0, "l"),
]
EMPRESA = [(k, p, x) for k, p, x, *_ in _EMP]
ROTULO = {k: r for k, _, _, r, *_ in _EMP}

# chave, nome na planilha, largura, formato (c código, t texto, v valor, d data, l:lista, a automático), obrigatório, ajuda
COLUNAS = {
    "contas": [("codigo", "Código", 18, "c", 1, "Como no seu sistema, ex.: 1.1.01.001"), ("nome", "Nome da conta", 46, "t", 1, ""),
               ("tipo", "Tipo", 13, "l:tipo_conta", 1, "Sintética agrupa. Analítica recebe lançamento"),
               ("natureza", "Natureza", 20, "l:natureza", 1, "Receitas, custos e despesas são Resultado"),
               ("superior", "Conta superior", 18, "c", 0, "Pode ficar vazia quando o código tem pontos"),
               ("cod_ref", "Conta referencial", 20, "c", 0, "Código do plano da Receita, se for mapear agora"),
               ("cod_agl", "Linha da demonstração", 20, "c", 0, "Só se usar a aba Demonstrações")],
    "saldos_iniciais": [("conta", "Conta", 18, "c", 1, "Código da conta analítica"), ("", "Nome (automático)", 44, "a", 0, "Preenchido pelo plano de contas"),
                        ("centro_custo", "Centro de custo", 16, "c", 0, "Só se a empresa usa"),
                        ("debito", "Saldo devedor", 18, "v", 1, "Preencha devedor OU credor"), ("credito", "Saldo credor", 18, "v", 1, "Preencha devedor OU credor")],
    "lancamentos": [("numero", "Nº", 11, "c", 1, "O mesmo número em todas as linhas do lançamento"), ("data", "Data", 14, "d", 1, ""),
                    ("conta", "Conta", 16, "c", 1, "Código da conta analítica"), ("", "Nome (automático)", 38, "a", 0, "Preenchido pelo plano de contas"),
                    ("centro_custo", "Centro de custo", 15, "c", 0, "Só se a empresa usa"),
                    ("debito", "Débito", 18, "v", 1, "Débito OU crédito em cada linha"), ("credito", "Crédito", 18, "v", 1, "Débito OU crédito em cada linha"),
                    ("historico", "Histórico", 52, "t", 1, ""), ("tipo", "Tipo", 18, "l:tipo_lcto", 0, "Vazio = Normal"),
                    ("documento", "Documento", 16, "c", 0, "Nota, recibo etc."), ("data_ext", "Data do fato", 17, "d", 0, "Só para lançamento extemporâneo")],
    "signatarios": [("nome", "Nome", 38, "t", 1, ""), ("cpf_cnpj", "CPF ou CNPJ", 20, "c", 1, "CNPJ quando a empresa assina com e-CNPJ"),
                    ("cod_assin", "Assina como", 26, "l:cod_assin", 1, ""), ("responsavel", "Responsável pela empresa", 16, "l:responsavel", 1, "Sim para uma pessoa só. O contador não pode"),
                    ("crc", "CRC", 16, "c", 0, "Obrigatório para o contador"), ("uf_crc", "UF do CRC", 11, "t", 0, "Obrigatório para o contador"),
                    ("email", "E-mail", 32, "t", 0, "Obrigatório para o contador"), ("fone", "Telefone", 16, "c", 0, "Obrigatório para o contador"),
                    ("certidao_crc", "Certidão do CRC", 18, "t", 0, "Formato UF/ano/número"), ("validade_certidao", "Validade da certidão", 15, "d", 0, ""),
                    ("qualificacao", "Cargo", 24, "t", 0, "Só se quiser um texto diferente do padrão")],
    "centros_custo": [("codigo", "Código", 18, "c", 1, ""), ("nome", "Nome", 46, "t", 1, "")],
    "demonstracoes": [("cod_agl", "Linha", 16, "c", 1, "Código da linha"), ("tipo", "Demonstração", 16, "l:tipo_dem", 1, "ATIVO, PASSIVO (com o PL) ou DRE"),
                      ("superior", "Linha superior", 16, "c", 0, "Vazio só na primeira linha de cada demonstração"), ("descricao", "Descrição", 50, "t", 1, "")],
}
# chave -> (nome da aba, título, orientação)
TITULOS = {
    "empresa": ("Empresa", "Empresa e período", "Preencha a coluna amarela. Os campos com * são obrigatórios."),
    "contas": ("Plano de contas", "Plano de contas", "Uma linha por conta, incluindo as sintéticas. Ativo, passivo e PL precisam de pelo menos 4 níveis."),
    "saldos_iniciais": ("Saldos de abertura", "Saldos de abertura", "Saldo de cada conta analítica no início do período. A diferença precisa ser zero."),
    "lancamentos": ("Lançamentos", "Lançamentos", "Uma linha para cada débito ou crédito, com valor positivo. Repita o número nas linhas do mesmo lançamento."),
    "signatarios": ("Assinaturas", "Assinaturas", "O contador e um responsável pela empresa. O mais simples é a própria empresa assinar com o e-CNPJ."),
    "centros_custo": ("Centros de custo", "Centros de custo (opcional)", "Só se a empresa controla por centro de custo."),
    "demonstracoes": ("Demonstrações", "Demonstrações (opcional)", "Deixe vazia para o balanço e a DRE seguirem o plano de contas."),
}
INICIO = "Início"
ABAS = {"empresa": ["campo", "valor"], **{a: [c[0] for c in cs if c[0]] for a, cs in COLUNAS.items()}}
OBRIG = {"empresa": ["campo", "valor"], "contas": ["codigo", "nome", "natureza", "tipo"], "saldos_iniciais": ["conta", "valor"],
         "lancamentos": ["numero", "data", "conta", "valor", "historico"], "signatarios": ["nome", "cpf_cnpj", "cod_assin", "responsavel"],
         "centros_custo": ["codigo"], "demonstracoes": ["cod_agl", "tipo", "descricao"]}
CAB, DADOS = 5, 6                       # linha do cabeçalho e primeira linha de dados
FOLGA = 200                             # linhas vazias já formatadas para digitar


def norma(v):
    return re.sub(r"[^a-z0-9]+", "_", sem_acento("" if v is None else v)).strip("_")


_ABA = {norma(t[0]): a for a, t in TITULOS.items()} | {a: a for a in TITULOS}
_COL = {a: {norma(r): k for k, r, *_ in cs if k} | {k: k for k, *_ in cs if k} for a, cs in COLUNAS.items()}
for _a in ("saldos_iniciais", "lancamentos"):
    _COL[_a] |= {"valor": "valor", "dc": "dc"}
_COL["empresa"] = {"campo": "campo", "valor": "valor", "preencha_aqui": "valor"}
_CAMPO = {norma(r): k for k, r in ROTULO.items()} | {k: k for k in ROTULO}


# ------------------------------------------------------------------ leitura
def _abas_xlsx(caminho):
    import openpyxl
    wb = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
    for ws in wb.worksheets:
        yield ws.title, ws.iter_rows(values_only=True)


def _abas_csv(pasta):
    for f in sorted(os.listdir(pasta)):
        if f.lower().endswith(".csv"):
            b = open(os.path.join(pasta, f), "rb").read()
            try:
                t = b.decode("utf-8-sig")
            except UnicodeDecodeError:
                t = b.decode("cp1252")
            sep = ";" if t.split("\n", 1)[0].count(";") else ","
            yield f[:-4], csv.reader(io.StringIO(t), delimiter=sep)


def _vazio(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _cabecalho(aba, linhas):
    """Procura o cabeçalho nas primeiras linhas -> (nº da linha, {posição: chave}, colunas que faltam)."""
    melhor = (0, {}, OBRIG[aba])
    for n, l in enumerate(linhas, 1):
        m = {}
        for i, c in enumerate(l):
            k = _COL[aba].get(norma(c))
            if k and k not in m.values():
                m[i] = k
        tem = set(m.values())
        if tem & {"debito", "credito"} or {"valor", "dc"} <= tem:
            tem.add("valor")
        elif aba in ("saldos_iniciais", "lancamentos"):
            tem.discard("valor")
        falta = [c for c in OBRIG[aba] if c not in tem]
        if len(m) > len(melhor[1]):
            melhor = (n, m, falta)
        if not falta:
            return n, m, []
    return melhor


def _opcao(chave, v):
    """Texto escolhido na lista -> código usado pelos scripts."""
    s = sem_acento(limpar(v))
    if chave in ("ind_grande_porte", "ind_mudanc_pc"):
        return {"sim": "1", "s": "1", "nao": "0", "n": "0"}.get(s, limpar(v))
    if chave == "cod_plan_ref" and s.startswith("nao"):
        return "nao"
    if chave == "tipo_lcto":
        return "X" if s.startswith("ex") or s == "x" else limpar(v)
    if chave in ("ind_sit_ini_per", "ind_sit_esp", "cod_plan_ref", "ind_centralizada", "cod_assin"):
        m = re.match(r"\d+", s)
        return m.group(0) if m else limpar(v)
    return v


def ler(caminho):
    """-> {aba: [dict(chave: valor, _l: nº da linha)], "_problemas": [(aba, texto)]}

    Não para no que falta: quem chama decide, para poder listar tudo de uma vez."""
    out = {a: [] for a in ABAS}; out["_problemas"] = []; outras = []
    for titulo, linhas in (_abas_csv if os.path.isdir(caminho) else _abas_xlsx)(caminho):
        aba = _ABA.get(norma(titulo))
        if not aba:
            if norma(titulo) != norma(INICIO):
                outras.append(titulo)
            continue
        linhas = iter(linhas); topo = [l for _, l in zip(range(12), linhas)]
        ncab, mapa, falta = _cabecalho(aba, topo)
        if not any(not _vazio(c) for l in topo for c in l):
            continue
        if falta:
            nomes = {k: r for k, r, *_ in COLUNAS.get(aba, [])} | {"valor": "Débito/Crédito" if aba == "lancamentos" else "Saldo devedor/credor"}
            out["_problemas"].append((aba, f"faltam as colunas {', '.join(nomes.get(c, c) for c in falta)} na aba {TITULOS[aba][0]}"))
            continue
        for n, l in enumerate((*topo[ncab:], *linhas), ncab + 1):
            d = {k: l[i] for i, k in mapa.items() if i < len(l)}
            if all(_vazio(v) for v in d.values()):
                continue
            d["_l"] = n
            if aba == "empresa":
                k = _CAMPO.get(norma(d.get("campo")))
                if not k:                       # título de seção, ou campo que não existe
                    if not _vazio(d.get("valor")):
                        out["_problemas"].append((aba, f"campo {d.get('campo')!r} não reconhecido na aba Empresa"))
                    continue
                d = {"campo": k, "valor": None if _vazio(d.get("valor")) else _opcao(k, d["valor"]), "_l": n}
            elif aba in ("saldos_iniciais", "lancamentos"):
                _deb_cred(aba, d, out["_problemas"])
                if aba == "lancamentos":
                    d["tipo"] = _opcao("tipo_lcto", d.get("tipo"))
            elif aba == "signatarios":
                d["cod_assin"] = _opcao("cod_assin", d.get("cod_assin"))
            out[aba].append(d)
    if outras and not any(out[a] for a in ABAS) and not out["_problemas"]:
        raise ErroEntrada("nenhuma aba no formato da skill (encontrei: " + ", ".join(outras[:8]) + "). "
                          "Converta os dados e use 'modelo' e 'preencher'")
    return out


def _deb_cred(aba, d, problemas):
    """Colunas Débito e Crédito -> valor + dc."""
    if "debito" not in d and "credito" not in d:
        return
    zero = lambda v: _vazio(v) or (isinstance(v, (int, float)) and v == 0) or str(v).strip() in ("0", "0,00", "0.00", "-")
    b, c = d.pop("debito", None), d.pop("credito", None)
    if not zero(b) and not zero(c):
        problemas.append((aba, f"{aba}, linha {d['_l']}: débito e crédito preenchidos na mesma linha; separe em duas"))
    d["valor"], d["dc"] = (c, "C") if zero(b) and not zero(c) else (0 if zero(b) else b, "D")


# ------------------------------------------------------------------ criação
AZUL, MEDIO, CLARO, AMARELO, CINZA, TEXTO = "17435A", "5C8294", "DCE9ED", "FFF9E3", "6B7780", "22313A"


def _estilos():
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    f = lambda **k: Font(name="Arial", **{"size": 10, "color": TEXTO, **k})
    p = lambda c: PatternFill("solid", fgColor=c)
    return Alignment, Border, Side, f, p


def _titulo(ws, titulo, texto, ncol):
    Alignment, _, _, f, p = _estilos()
    for r, h in ((1, 30), (2, 20)):
        ws.row_dimensions[r].height = h
        for c in range(1, ncol + 1):
            ws.cell(r, c).fill = p(AZUL)
    ws["A1"] = titulo; ws["A1"].font = f(size=16, bold=True, color="FFFFFF"); ws["A1"].alignment = Alignment(vertical="center", indent=1, horizontal="left")
    ws["A2"] = texto; ws["A2"].font = f(color="DCE9ED"); ws["A2"].alignment = Alignment(vertical="center", indent=1, horizontal="left")
    ws.sheet_view.showGridLines = False


def _lista(ws, chave, faixa):
    from openpyxl.worksheet.datavalidation import DataValidation
    v = DataValidation(type="list", formula1='"' + ",".join(LISTAS[chave]) + '"', allow_blank=True, errorStyle="warning",
                       showErrorMessage=True, errorTitle="Fora da lista", error="Escolha uma opção da lista, se possível.")
    ws.add_data_validation(v); v.add(faixa)


def _mostrar(chave, v):
    """Código -> texto da lista, para a pessoa ler."""
    if _vazio(v):
        return None
    s = limpar(v); n = sem_acento(s); op = LISTAS[chave]
    if chave in ("ind_grande_porte", "ind_mudanc_pc"):
        return {"1": "Sim", "0": "Não"}.get(s, s)
    if chave == "natureza":
        cod = NATUREZA_TEXTO.get(n, n.zfill(2))
        return dict(zip(NATUREZA, op)).get(cod, s)
    if chave == "cod_plan_ref" and n.startswith("nao"):
        return op[-1]
    if chave == "tipo_lcto":
        return {"n": None, "e": op[1], "x": op[2]}.get(n[:1] if not n.startswith("ex") else "x", s)
    if re.match(r"\d", op[0]):
        c = re.match(r"\d*", n).group(0)
        return next((o for o in op if c and int(re.match(r"\d+", o).group(0)) == int(c)), s)
    return next((o for o in op if n == sem_acento(o) or (len(n) == 1 and sem_acento(o)[0] == n)), s)


def _valor(fmt, v):
    if _vazio(v):
        return None
    try:
        if fmt == "v":
            c = para_centavos(v)
            return c / 100 if c else None
        if fmt == "d":
            return para_data(v)
        if fmt == "c":
            return codigo(v)
    except ErroEntrada:
        return v                                # fica como veio: 'pendencias' aponta o problema
    if fmt[0] == "l":
        return _mostrar(fmt[2:], v)
    return limpar(v)


def _dicts(aba, linhas):
    """Aceita dicts ou listas; listas seguem ORDEM_LISTA."""
    for l in linhas:
        yield l if isinstance(l, dict) else dict(zip(ORDEM_LISTA[aba], l))


ORDEM_LISTA = {
    "empresa": ["campo", "valor"], "contas": ["codigo", "nome", "natureza", "tipo", "superior", "cod_ref", "cod_agl"],
    "saldos_iniciais": ["conta", "centro_custo", "valor", "dc"],
    "lancamentos": ["numero", "data", "conta", "centro_custo", "valor", "dc", "historico", "tipo", "documento", "data_ext"],
    "centros_custo": ["codigo", "nome"], "demonstracoes": ["cod_agl", "tipo", "superior", "descricao"],
    "signatarios": ["nome", "cpf_cnpj", "cod_assin", "qualificacao", "crc", "uf_crc", "email", "fone", "certidao_crc", "validade_certidao", "responsavel"],
}


def _aba_empresa(ws, linhas):
    Alignment, Border, Side, f, p = _estilos()
    val = {_CAMPO.get(norma(d.get("campo")), ""): d.get("valor") for d in linhas}
    _titulo(ws, *TITULOS["empresa"][1:], 3)
    for c, (t, w) in enumerate((("Campo", 40), ("Preencha aqui", 44), ("Como preencher", 84)), 1):
        x = ws.cell(4, c, t); x.font = f(bold=True, color="FFFFFF"); x.fill = p(MEDIO); x.alignment = Alignment(vertical="center", indent=1, horizontal="left")
        ws.column_dimensions["ABC"[c - 1]].width = w
    ws.row_dimensions[4].height = 22
    fio = Border(bottom=Side(style="thin", color="D5DEE2")); r = 5
    for k, padrao, ajuda, rot, secao, ob, fm in _EMP:
        if secao:
            for c in range(1, 4):
                ws.cell(r, c).fill = p(CLARO)
            ws.cell(r, 1, secao).font = f(bold=True, size=9, color=AZUL); ws.cell(r, 1).alignment = Alignment(vertical="center", indent=1, horizontal="left")
            ws.row_dimensions[r].height = 20; r += 1
        v = val.get(k); v = padrao if _vazio(v) else v
        v = _mostrar(k, v) if fm == "l" else _valor(fm, v)
        a, b, c = ws.cell(r, 1, rot + (" *" if ob else "")), ws.cell(r, 2, v), ws.cell(r, 3, ajuda or None)
        a.font = f(bold=bool(ob)); b.font = f(color="0000FF"); c.font = f(color=CINZA, size=9); b.fill = p(AMARELO)
        for x in (a, b, c):
            x.border = fio; x.alignment = Alignment(vertical="center", indent=1, horizontal="left")
        b.number_format = "dd/mm/yyyy" if fm == "d" else "@"
        if fm == "l":
            _lista(ws, k, b.coordinate)
        ws.row_dimensions[r].height = 19; r += 1
    ws.freeze_panes = "A5"


def _aba_tabela(ws, aba, linhas, plano):
    from openpyxl.comments import Comment
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.utils import get_column_letter as L
    Alignment, Border, Side, f, p = _estilos()
    cols = COLUNAS[aba]; n = len(linhas); fim = CAB + n + FOLGA
    _titulo(ws, *TITULOS[aba][1:], len(cols))
    for i, (k, rot, w, fm, ob, ajuda) in enumerate(cols, 1):
        x = ws.cell(CAB, i, rot + (" *" if ob else "")); x.fill = p(AZUL if ob else MEDIO)
        x.font = f(bold=True, color="FFFFFF"); x.alignment = Alignment(vertical="center", horizontal={"v": "right", "d": "center"}.get(fm, "left"), indent={"v": 2, "d": 0}.get(fm, 1), wrap_text=True)   # recuo: a seta do filtro cobre a borda direita
        if ajuda:
            x.comment = Comment(ajuda, "SPED Contábil", width=260, height=70)
        ws.column_dimensions[L(i)].width = w
        if fm[0] == "l":
            _lista(ws, fm[2:], f"{L(i)}{DADOS}:{L(i)}{fim}")
    ws.row_dimensions[CAB].height = 30
    pos = {k: i for i, (k, *_) in enumerate(cols, 1) if k}
    auto = next((i for i, c in enumerate(cols, 1) if c[3] == "a"), None)
    fontes = {"t": f(), "c": f(), "v": f(), "d": f(), "l": f(), "a": f(color=CINZA)}
    nf = {"c": "@", "t": "@", "v": "#,##0.00", "d": "dd/mm/yyyy"}
    esq = Alignment(horizontal="left", indent=1)
    al = {"v": Alignment(horizontal="right"), "d": Alignment(horizontal="center"), "c": esq, "t": esq, "a": esq, "l": esq}
    fio = Border(bottom=Side(style="hair", color="D5DEE2"))
    for r in range(DADOS, fim + 1):
        d = linhas[r - DADOS] if r - DADOS < n else {}
        if d and "dc" in d:
            d = {**d, "credito" if limpar(d.get("dc"))[:1].upper() == "C" else "debito": d.get("valor")}
        for i, (k, _, _, fm, _, _) in enumerate(cols, 1):
            x = ws.cell(r, i)
            if k and d:
                x.value = _valor(fm, d.get(k))
            elif fm == "a":
                x.value = plano.get(limpar(d.get("conta")), "conta não cadastrada" if plano else None) if d else \
                    f"=IF({L(pos['conta'])}{r}=\"\",\"\",IFERROR(INDEX('Plano de contas'!$B:$B,MATCH({L(pos['conta'])}{r},'Plano de contas'!$A:$A,0)),\"conta não cadastrada\"))"
            t = fm[0]; x.font = fontes[t]; x.border = fio
            if t in nf:
                x.number_format = nf[t]
            if t in al:
                x.alignment = al[t]
    if aba == "contas":
        niv = _niveis(linhas)
        for r, v in enumerate(niv, DADOS):
            ws.cell(r, 2).alignment = Alignment(horizontal="left", indent=max(v - 1, 0) * 2 + 1)
        ws.conditional_formatting.add(f"A{DADOS}:{L(len(cols))}{fim}", FormulaRule(formula=[f'LEFT($C{DADOS},1)="S"'], font=f(bold=True), fill=p("EEF4F6")))
    if "debito" in pos:
        D, C = L(pos["debito"]), L(pos["credito"]); Z = L(pos["debito"] - 1); H = L(pos["credito"] + 1)
        ws.row_dimensions[3].height = 22
        for cel, v, neg in ((f"{Z}3", "Totais", 1), (f"{D}3", f"=SUM({D}{DADOS}:{D}1048576)", 1), (f"{C}3", f"=SUM({C}{DADOS}:{C}1048576)", 1),
                            (f"{Z}4", "Diferença", 0), (f"{D}4", f"=ROUND({D}3-{C}3,2)", 1),
                            (f"{C}4", f'=IF({D}4=0,"✔ fecha","✘ não fecha")', 1)):
            x = ws[cel]; x.value = v; x.font = f(bold=bool(neg)); x.number_format = "#,##0.00"; x.alignment = Alignment(horizontal="right", vertical="center")
        for cond, cor, fundo in ((f"${D}$4=0", "1E6B34", "E3F2E6"), (f"${D}$4<>0", "9B1C1C", "FBE3E0")):
            ws.conditional_formatting.add(f"{D}4:{C}4", FormulaRule(formula=[cond], font=f(bold=True, color=cor), fill=p(fundo)))
        if aba == "lancamentos":                # acompanha o filtro; o total acima é sempre do livro inteiro
            for r, (rot, col) in enumerate((("Débito do que está filtrado", D), ("Crédito do que está filtrado", C)), 3):
                x = ws[f"{H}{r}"]; x.value = rot; x.font = f(color=CINZA, size=9); x.alignment = Alignment(horizontal="right", vertical="center")
                x = ws.cell(r, pos["credito"] + 2, f"=SUBTOTAL(109,{col}{DADOS}:{col}{fim})")
                x.font = f(bold=True, color=AZUL); x.number_format = "#,##0.00"; x.alignment = Alignment(horizontal="right", vertical="center")
        if n <= 5000:                           # em volumes grandes, essa busca deixa o Excel lento
            ct = L(pos["conta"])
            ws.conditional_formatting.add(f"{ct}{DADOS}:{L(auto)}{fim}", FormulaRule(
                formula=[f"AND(${ct}{DADOS}<>\"\",ISNA(MATCH(${ct}{DADOS},'Plano de contas'!$A${DADOS}:$A$20000,0)))"], font=f(bold=True, color="9B1C1C"), fill=p("FBE3E0")))
    if aba == "lancamentos":
        ws.conditional_formatting.add(f"A{DADOS}:{L(len(cols))}{fim}", FormulaRule(
            formula=[f"AND($A{DADOS}<>\"\",$A{DADOS}<>$A{DADOS - 1})"], border=Border(top=Side(style="thin", color=MEDIO))))
    ws.freeze_panes = ws.cell(DADOS, 2 if aba == "contas" else 1)
    ws.print_area = f"A1:{L(len(cols))}{max(CAB + n, CAB + 10)}"
    ws.auto_filter.ref = f"A{CAB}:{L(len(cols))}{fim}"


def _niveis(linhas):
    sup, cods = {}, set()
    for d in linhas:
        cods.add(limpar(d.get("codigo")))
    for d in linhas:
        c, s = limpar(d.get("codigo")), limpar(d.get("superior"))
        while not s and "." in c:
            q = c.rpartition(".")[0]
            while q and q not in cods:
                q = q.rpartition(".")[0]
            s = q
            break
        sup[c] = s
    out = []
    for d in linhas:
        n, c, v = 1, limpar(d.get("codigo")), set()
        while sup.get(c) and c not in v:
            v.add(c); c = sup[c]; n += 1
        out.append(n)
    return out


def gravar(caminho, dados, so=None):
    """Cria a planilha inteira; com `so`, refaz apenas essas abas de uma planilha existente."""
    import openpyxl
    dados = {a: list(_dicts(a, dados.get(a, []))) for a in ABAS}
    if so is None:
        wb = openpyxl.Workbook(); wb.remove(wb.active); wb.create_sheet(INICIO)
    else:
        wb = openpyxl.load_workbook(caminho)
    plano = {limpar(d.get("codigo")): limpar(d.get("nome")) for d in dados["contas"]}
    for i, (aba, (nome, *_)) in enumerate(TITULOS.items(), 1):
        if so is not None and aba not in so:
            continue
        if so is not None:
            i = wb.sheetnames.index(nome) if nome in wb.sheetnames else i
            if nome in wb.sheetnames:
                wb.remove(wb[nome])
        ws = wb.create_sheet(nome, i)
        ws.sheet_properties.tabColor = "B8C4CA" if aba in ("centros_custo", "demonstracoes") else AZUL
        if aba == "empresa":
            _aba_empresa(ws, dados[aba])
        else:
            _aba_tabela(ws, aba, dados[aba], plano)
        ws.page_setup.orientation = "landscape"; ws.page_setup.fitToHeight = 1 if aba == "empresa" else 0; ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
        if aba != "empresa":
            ws.print_title_rows = f"{CAB}:{CAB}"
    salvar_livro(wb, caminho)


def salvar_livro(wb, caminho):
    tmp = f"{caminho}.tmp"
    wb.save(tmp)
    try:
        os.replace(tmp, caminho)
    except PermissionError:
        os.remove(tmp)
        raise ErroEntrada(f"não consegui gravar {caminho}: feche a planilha no Excel e tente de novo")


def empresa_padrao(valores=None):
    v = valores or {}
    return [(c, v.get(c, p), x) for c, p, x in EMPRESA]


def txt(d, c):
    return limpar(d.get(c))


def cod(d, c, aba):
    return codigo(d.get(c), f"{aba}, linha {d['_l']}, coluna {c}")
