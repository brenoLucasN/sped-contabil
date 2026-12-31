"""Leitura e criação da planilha de entrada (.xlsx ou pasta de .csv)."""
import csv
import io
import os

from comum import ErroEntrada, codigo, limpar, sem_acento

ABAS = {
    "empresa": ["campo", "valor", "explicacao"],
    "contas": ["codigo", "nome", "natureza", "tipo", "superior", "cod_ref", "cod_agl"],
    "saldos_iniciais": ["conta", "centro_custo", "valor", "dc"],
    "lancamentos": ["numero", "data", "conta", "centro_custo", "valor", "dc", "historico", "tipo", "documento", "data_ext"],
    "centros_custo": ["codigo", "nome"],
    "signatarios": ["nome", "cpf_cnpj", "cod_assin", "qualificacao", "crc", "uf_crc", "email", "fone",
                    "certidao_crc", "validade_certidao", "responsavel"],
    "demonstracoes": ["cod_agl", "tipo", "superior", "descricao"],
}
OBRIG = {"empresa": ["campo", "valor"], "contas": ["codigo", "nome", "natureza", "tipo"],
         "saldos_iniciais": ["conta", "valor", "dc"],
         "lancamentos": ["numero", "data", "conta", "valor", "dc", "historico"],
         "signatarios": ["nome", "cpf_cnpj", "cod_assin", "responsavel"]}

EMPRESA = [
    ("nome", "", "Nome empresarial, igual ao do CNPJ"),
    ("cnpj", "", "14 posições"),
    ("uf", "", "Sigla"),
    ("cod_mun", "", "Código IBGE do município, 7 dígitos (opcional)"),
    ("municipio", "", "Nome do município"),
    ("ie", "", "Inscrição estadual (opcional)"),
    ("im", "", "Inscrição municipal (opcional)"),
    ("nire", "", "11 dígitos; vazio se não tem registro na Junta"),
    ("dt_arq", "", "Data de arquivamento dos atos constitutivos (opcional)"),
    ("dt_ini", "", "Início do período do arquivo, ex.: 01/01/2026"),
    ("dt_fin", "", "Fim do período do arquivo, ex.: 31/12/2026"),
    ("dt_ex_social", "", "Data de encerramento do exercício social"),
    ("num_ord", "1", "Número do livro Diário (continua do livro anterior)"),
    ("nat_livr", "DIARIO GERAL", "Natureza do livro"),
    ("cod_plan_ref", "", "1 Lucro Real | 2 Lucro Presumido | 5 imunes e isentas | nao = decidiu não mapear agora"),
    ("ind_sit_ini_per", "0", "0 início normal | 1 abertura | 2 cisão/fusão/incorporação | 3 início da obrigatoriedade no ano"),
    ("ind_sit_esp", "", "Vazio, ou 1 cisão | 2 fusão | 3 incorporação | 4 extinção"),
    ("ind_grande_porte", "0", "1 se sujeita a auditoria independente"),
    ("ind_centralizada", "0", "0 centralizada | 1 descentralizada"),
    ("ind_mudanc_pc", "0", "1 se o plano de contas mudou em relação à ECD anterior"),
    ("regime", "", "Lucro Real, Lucro Presumido, Simples Nacional, imune ou isenta"),
    ("conta_resultado", "", "Conta do PL que recebe o lucro ou prejuízo no encerramento, ex.: lucros acumulados"),
    ("encerramento", "anual", "anual ou trimestral"),
    ("sem_saldo_abertura", "", "S somente se a empresa realmente começa o período sem saldo em nenhuma conta"),
    ("meses_sem_movimento", "", "Meses confirmados sem nenhum lançamento, ex.: 05/2026, 06/2026"),
    ("nivel_demonstracao", "3", "Nível do plano que vira linha de detalhe no balanço e na DRE"),
]


def _abas_xlsx(caminho):
    import openpyxl
    wb = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
    for ws in wb.worksheets:
        yield sem_acento(ws.title), ws.iter_rows(values_only=True)


def _abas_csv(pasta):
    for f in sorted(os.listdir(pasta)):
        if f.lower().endswith(".csv"):
            b = open(os.path.join(pasta, f), "rb").read()
            try:
                t = b.decode("utf-8-sig")
            except UnicodeDecodeError:
                t = b.decode("cp1252")
            sep = ";" if t.split("\n", 1)[0].count(";") else ","
            yield sem_acento(f[:-4]), csv.reader(io.StringIO(t), delimiter=sep)


def ler(caminho):
    """-> {aba: [dict(coluna: valor, _l: nº da linha)], "_problemas": [(aba, texto)]}

    Não para no que falta: quem chama decide, para poder listar tudo de uma vez."""
    out = {a: [] for a in ABAS}; out["_problemas"] = []; ignoradas = []
    for nome, linhas in (_abas_csv if os.path.isdir(caminho) else _abas_xlsx)(caminho):
        if nome not in ABAS:
            ignoradas.append(nome); continue
        it = iter(linhas)
        cab = [sem_acento(c).replace(" ", "_") if c is not None else "" for c in next(it, [])]
        falta = [c for c in OBRIG.get(nome, []) if c not in cab]
        if falta:
            out["_problemas"].append((nome, f"faltam as colunas {', '.join(falta)} na aba {nome}")); continue
        for n, l in enumerate(it, 2):
            if any(v not in (None, "") for v in l):
                d = {c: v for c, v in zip(cab, l) if c}
                d["_l"] = n
                out[nome].append(d)
    if ignoradas and not any(out[a] for a in ABAS):
        raise ErroEntrada("nenhuma aba no formato da skill (encontrei: " + ", ".join(ignoradas[:8]) + "). "
                          "Converta os dados para a planilha criada por 'modelo'")
    return out


def gravar(caminho, dados):
    """dados: {aba: [listas na ordem de ABAS]}"""
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = openpyxl.Workbook(); wb.remove(wb.active)
    texto = {"codigo", "superior", "cod_ref", "cod_agl", "conta", "centro_custo", "cpf_cnpj", "cod_assin",
             "natureza", "numero", "valor_empresa", "fone", "crc", "documento"}
    for aba, cols in ABAS.items():
        ws = wb.create_sheet(aba); ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F4E79")
        ws.freeze_panes = "A2"
        for l in dados.get(aba, []):
            ws.append(list(l))
        for i, c in enumerate(cols, 1):
            letra = get_column_letter(i)
            ws.column_dimensions[letra].width = {"nome": 44, "historico": 50, "descricao": 44, "explicacao": 80,
                                                 "valor": 40 if aba == "empresa" else 16}.get(c, 18)
            if c in texto or (aba == "empresa" and c == "valor"):
                # Texto evita que 1.10 vire 1.1 e que o CNPJ perca o zero à esquerda.
                for r in range(2, max(ws.max_row, 500) + 1):
                    ws.cell(r, i).number_format = "@"
            elif c == "valor":
                for r in range(2, ws.max_row + 1):
                    ws.cell(r, i).number_format = "#,##0.00"
            elif c in ("data", "data_ext", "validade_certidao"):
                for r in range(2, ws.max_row + 1):
                    ws.cell(r, i).number_format = "dd/mm/yyyy"
    wb.save(caminho)


def empresa_padrao(valores=None):
    v = valores or {}
    return [(c, v.get(c, p), x) for c, p, x in EMPRESA]


def txt(d, c):
    return limpar(d.get(c))


def cod(d, c, aba):
    return codigo(d.get(c), f"{aba}, linha {d['_l']}, coluna {c}")
