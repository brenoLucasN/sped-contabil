"""Pré-validação de arquivo ECD (Leiaute 9). NÃO substitui o PGE da Receita."""
import collections
import datetime as dt
import re

from comum import (CAMPOS, COD_ASSIN, NATUREZA, PAI, UF_IBGE, UNICOS, VERSAO_LC, brl, cnpj_ok,
                   cpf_ok, ler_dma, ler_valor, meses, sem_acento)

RETIFICADORA = re.compile(r"\(-\)|^\s*-|deprec|amortiz|exaust|provis|perda|ajuste|reduc|a integralizar|"
                          r"prejuizo|desconto|duplicatas desc|tesouraria|apropriar|transcorrer|distribu")


class Rel:
    def __init__(self):
        self.itens = []

    def add(self, sev, linha, reg, regra, msg):
        self.itens.append(dict(severidade=sev, linha=linha, registro=reg, regra=regra, mensagem=msg))

    def erro(self, *a):
        self.add("ERRO", *a)

    def aviso(self, *a):
        self.add("AVISO", *a)

    def revisar(self, *a):
        self.add("REVISAR", *a)

    def n(self, sev):
        return sum(1 for i in self.itens if i["severidade"] == sev)


class Ecd:
    """Conteúdo do arquivo já interpretado (usado também por resumo e aproveitar)."""

    def __init__(self):
        self.c0 = None; self.i010 = None; self.i030 = None; self.j900 = None
        self.contas = collections.OrderedDict()   # cod -> dict
        self.ccustos = {}; self.hist = {}; self.part = set()
        self.periodos = []                        # dict(ini, fin, saldos{(cta,cc):(ini,deb,cred,fin)}, linha)
        self.mov = collections.defaultdict(lambda: [0, 0])     # (idx, cta, cc) -> [deb, cred]
        self.enc = collections.defaultdict(int)   # (data, cta, cc) -> débito - crédito dos lançamentos E
        self.i350 = {}                            # data -> {(cta,cc): valor com sinal}
        self.dem = []                             # J005
        self.assin = []; self.n_lcto = 0; self.n_part = 0; self.inscr = []
        self.contagem = collections.Counter()


def ler_linhas(caminho, rel):
    """Gera (nº da linha, campos). Junta RTF multilinha do J800/J801 e para no 9999."""
    bruto = open(caminho, "rb").read()
    pos = bruto.find(b"\n|9999|")
    if pos >= 0:
        fim = bruto.find(b"\n", pos + 1)
        bruto = bruto[:fim + 1] if fim >= 0 else bruto   # depois do 9999 vem a assinatura digital
    if any(b > 127 for b in bruto):
        try:
            bruto.decode("utf-8")
            rel.erro(0, "-", "CODIFICACAO", "arquivo está em UTF-8; o leiaute exige ISO 8859-1 (Latin-1)")
        except UnicodeDecodeError:
            pass
    if bruto.count(b"\n") != bruto.count(b"\r\n"):
        rel.aviso(0, "-", "FIM_DE_LINHA", "há linhas que não terminam em CR LF")
    acum, ini = None, 0
    for n, l in enumerate(bruto.decode("latin-1").replace("\r\n", "\n").split("\n"), 1):
        if acum is not None:
            acum += l
            if acum.endswith("FIM|"):
                yield ini, acum[1:-1].split("|"); acum = None
            continue
        if not l:
            continue
        if l.startswith(("|J800|", "|J801|")) and not l.endswith("FIM|"):
            acum, ini = l, n
            continue
        if not (l.startswith("|") and l.endswith("|") and len(l) > 2):
            rel.erro(n, l[:6].strip("|"), "DELIMITADOR", "a linha deve começar e terminar com |")
            l = "|" + l.strip("|") + "|"
        yield n, l[1:-1].split("|")
    if acum is not None:
        rel.erro(ini, acum[1:5], "RTF_SEM_FIM", "anexo RTF sem o marcador de fim (J800FIM/J801FIM)")


def sinal(v, ind):
    return v if ind == "D" else -v


def analisar(caminho, rel):
    e = Ecd()
    linhas_bloco = collections.Counter(); totais = {}; vistos = set(); nums = set()
    declarado = {}; ordem = "0CIJK9"; bloco_ant = -1
    per = lcto = conta = res = demo = None
    idx_data = []

    def num(n, c, i, nome):
        v = ler_valor(c[i])
        if v is None:
            rel.erro(n, c[0], "FORMATO_NUMERICO", f"{nome}: valor {c[i]!r} inválido (só dígitos e vírgula, sem sinal ou milhar)")
            return 0
        return v

    def data(n, c, i, nome, obrig=True):
        d = ler_dma(c[i])
        if d is None and (c[i] or obrig):
            rel.erro(n, c[0], "FORMATO_DATA", f"{nome}: data {c[i]!r} inválida (ddmmaaaa)")
        return d

    def fecha():
        nonlocal lcto
        if lcto and not (lcto["d"] == lcto["c"] == lcto["v"]):
            rel.erro(lcto["n"], "I200", "REGRA_VALIDACAO_VL_LCTO_DEB/CRED",
                     f"lançamento {lcto['num']}: valor {brl(lcto['v'])}, débitos {brl(lcto['d'])}, créditos {brl(lcto['c'])}")
        if lcto and lcto["tipo"] == "N" and lcto["nd"] > 1 and lcto["nc"] > 1:
            rel.aviso(lcto["n"], "I200", "REGRA_LCTO_4_FORMULA",
                      f"lançamento {lcto['num']} tem vários débitos e vários créditos (4ª fórmula)")
        lcto = None

    for n, c in ler_linhas(caminho, rel):
        r = c[0]
        e.contagem[r] += 1; linhas_bloco[r[0]] += 1
        b = ordem.find(r[0])
        if b < 0:
            rel.erro(n, r, "REGISTRO", "registro desconhecido"); continue
        if r not in ("0000", "9999"):
            if b < bloco_ant:
                rel.erro(n, r, "ORDEM_BLOCOS", "bloco fora de ordem (0, C, I, J, K, 9)")
            bloco_ant = max(b, bloco_ant)
        if r in CAMPOS and len(c) not in CAMPOS[r]:
            rel.erro(n, r, "QTD_CAMPOS", f"tem {len(c)} campos; o leiaute pede {' ou '.join(map(str, CAMPOS[r]))}")
            c = (c + [""] * 25)[:max(CAMPOS[r])]
        if r in PAI and PAI[r] not in vistos:
            rel.erro(n, r, "REGISTRO_PAI", f"não há registro pai {PAI[r]} antes dele")
            continue
        vistos.add(r)
        if r != "I250" and lcto:
            fecha()

        if r == "0000":
            e.c0 = c
            e.ini, e.fin = data(n, c, 2, "DT_INI"), data(n, c, 3, "DT_FIN")
            if e.ini and e.fin:
                if e.ini > e.fin:
                    rel.erro(n, r, "REGRA_DATA_INI_MAIOR", "DT_INI é posterior a DT_FIN")
                elif e.ini.year != e.fin.year:
                    rel.erro(n, r, "REGRA_PERIODO_MAXIMO_ESCRITURACAO", "o arquivo deve ficar dentro de um ano-calendário")
            for i, nome in ((4, "NOME"), (5, "CNPJ"), (6, "UF")):
                if not c[i]:
                    rel.erro(n, r, "OBRIGATORIO", f"{nome} não informado")
            if not cnpj_ok(c[5]):
                rel.erro(n, r, "REGRA_VALIDA_CNPJ", f"CNPJ {c[5]!r} inválido")
            if c[6] not in UF_IBGE:
                rel.erro(n, r, "REGRA_TABELA_UF", f"UF {c[6]!r} inválida")
            elif c[8] and not (re.fullmatch(r"\d{7}", c[8]) and c[8][:2] == UF_IBGE[c[6]]):
                rel.erro(n, r, "REGRA_COD_MUN_INV_UF", f"código de município {c[8]} não é da UF {c[6]}")
            for i, nome, ok in ((10, "IND_SIT_ESP", ("", "1", "2", "3", "4")), (11, "IND_SIT_INI_PER", "0123"),
                                (12, "IND_NIRE", "01"), (13, "IND_FIN_ESC", "01"), (15, "IND_GRANDE_PORTE", "01"),
                                (16, "TIP_ECD", "012"), (18, "IDENT_MF", "SN"), (19, "IND_ESC_CONS", "SN"),
                                (20, "IND_CENTRALIZADA", "01"), (21, "IND_MUDANC_PC", "01"),
                                (22, "COD_PLAN_REF", [""] + [str(x) for x in range(1, 11)])):
                if c[i] not in list(ok):
                    rel.erro(n, r, "VALOR_INVALIDO", f"{nome} = {c[i]!r}")
            if c[13] == "1" and not re.fullmatch(r"[0-9A-Fa-f]{40}", c[14]):
                rel.erro(n, r, "REGRA_HASH_SUBSTITUIDA", "ECD substituta exige o hash (40 hexadecimais) da substituída")
            if c[13] == "0" and c[14]:
                rel.erro(n, r, "REGRA_HASH_SUBSTITUIDA", "ECD original não deve ter hash de substituída")
            if c[16] == "2" and not cnpj_ok(c[17]):
                rel.erro(n, r, "REGRA_SCP_OBRIGATORIO", "ECD de SCP exige o CNPJ da SCP em COD_SCP")
            if c[16] != "2" and c[17]:
                rel.erro(n, r, "REGRA_SCP_NAO_PREENCHER", "COD_SCP só é preenchido na ECD da própria SCP")
            if not c[22]:
                rel.aviso(n, r, "PLANO_REFERENCIAL", "sem plano referencial (COD_PLAN_REF vazio): o mapeamento terá de ser feito na ECF")
        elif r == "0150":
            e.part.add(c[1])
        elif r == "0007":
            e.inscr.append(c[1:3])
        elif r == "I010":
            e.i010 = c
            if c[2] != VERSAO_LC:
                rel.erro(n, r, "REGRA_VERSAO_LC", f"versão {c[2]!r}; este validador conhece a {VERSAO_LC}")
            if c[1] not in "GRABZ" or not c[1]:
                rel.erro(n, r, "VALOR_INVALIDO", f"IND_ESC = {c[1]!r}")
            elif c[1] != "G":
                rel.aviso(n, r, "COBERTURA", f"livro tipo {c[1]}: aqui só o tipo G é conferido por completo")
        elif r == "I030":
            e.i030 = c; c.append(n)
            e.ex = data(n, c, 11, "DT_EX_SOCIAL")
            if c[1] != "TERMO DE ABERTURA":
                rel.erro(n, r, "TEXTO_FIXO", "campo 02 deve ser TERMO DE ABERTURA")
            if not re.fullmatch(r"0*[1-9]\d*", c[2]):
                rel.erro(n, r, "REGRA_MAIOR_QUE_ZERO", "número de ordem do livro deve ser maior que zero")
            if e.c0:
                if c[5] != e.c0[4]:
                    rel.erro(n, r, "REGRA_IGUAL_NOME_REG0000", "nome difere do 0000")
                if c[7] != e.c0[5]:
                    rel.erro(n, r, "REGRA_IGUAL_CNPJ_REG0000", "CNPJ difere do 0000")
                if (e.c0[12] == "1") != bool(c[6]):
                    rel.erro(n, r, "REGRA_CAMPO_OBRIGATORIO_NIRE", "NIRE incoerente com IND_NIRE do 0000")
                pref = {UF_IBGE.get(e.c0[6])} | ({"54"} if e.c0[6] == "MS" else set())
                if c[6] and (not re.fullmatch(r"\d{11}", c[6]) or c[6][:2] not in pref):
                    rel.erro(n, r, "REGRA_NIRE_UF", f"NIRE {c[6]} deve ter 11 dígitos e começar com o código da UF")
        elif r == "I050":
            conta = dict(n=n, nat=c[2], tipo=c[3], nivel=int(c[4]) if c[4].isdigit() else 0, cod=c[5],
                         sup=c[6], nome=c[7], ref=[], agl=[], dt=c[1])
            data(n, c, 1, "DT_ALT")
            if c[5] in e.contas:
                rel.erro(n, r, "REGRA_COD_CTA_DUPLICADO", f"conta {c[5]} repetida")
            e.contas[c[5]] = conta
            if c[2] not in NATUREZA:
                rel.erro(n, r, "REGRA_TABELA_NATUREZA", f"conta {c[5]}: natureza {c[2]!r} inválida")
            if c[3] not in ("S", "A"):
                rel.erro(n, r, "VALOR_INVALIDO", f"conta {c[5]}: IND_CTA {c[3]!r}")
            if not c[7]:
                rel.erro(n, r, "OBRIGATORIO", f"conta {c[5]} sem nome")
        elif r == "I051":
            conta["ref"].append((c[1], c[2]))
            if conta["tipo"] != "A":
                rel.erro(n, r, "REGRA_REGISTRO_PARA_CONTA_ANALITICA", f"conta sintética {conta['cod']} não pode ter I051")
        elif r == "I052":
            if conta["tipo"] != "A":
                rel.erro(n, r, "REGRA_EXISTE_I052_CTA_SINTETICA", f"conta sintética {conta['cod']} não pode ter I052")
            if (c[1], c[2]) in conta["agl"]:
                rel.erro(n, r, "REGRA_COD_CCUS_COD_AGL_DUPLICIDADE", f"conta {conta['cod']}: {c[2]} repetido")
            conta["agl"].append((c[1], c[2]))
        elif r == "I075":
            if c[1] in e.hist:
                rel.erro(n, r, "REGRA_REGISTRO_DUPLICADO", f"histórico {c[1]} repetido")
            e.hist[c[1]] = c[2]
        elif r == "I100":
            if c[2] in e.ccustos:
                rel.erro(n, r, "REGRA_COD_CCUS_DUPLICADO", f"centro de custos {c[2]} repetido")
            e.ccustos[c[2]] = c[3]
        elif r == "I150":
            per = dict(ini=data(n, c, 1, "DT_INI"), fin=data(n, c, 2, "DT_FIN"), saldos={}, n=n)
            e.periodos.append(per)
            idx_data.append((per["ini"], per["fin"]))
        elif r == "I155":
            k = (c[1], c[2])
            if k in per["saldos"]:
                rel.erro(n, r, "REGRA_DUPLICIDADE_CONTA_SALDO_PERIODICO", f"conta {c[1]} repetida no período")
            vi, d, cr, vf = (num(n, c, i, x) for i, x in ((3, "VL_SLD_INI"), (5, "VL_DEB"), (6, "VL_CRED"), (7, "VL_SLD_FIN")))
            for i, x in ((4, "IND_DC_INI"), (8, "IND_DC_FIN")):
                if c[i] not in ("D", "C"):
                    rel.erro(n, r, f"REGRA_{x}_OBRIGATORIO", f"conta {c[1]}: {x} deve ser D ou C, mesmo com saldo zero")
            si, sf = sinal(vi, c[4]), sinal(vf, c[8])
            if si + d - cr != sf:
                rel.erro(n, r, "REGRA_VALIDACAO_SALDO_FINAL",
                         f"conta {c[1]}: {brl(si)}{c[4]} + débitos {brl(d)} - créditos {brl(cr)} não dá {brl(sf)}{c[8]}")
            if not (vi or d or cr or vf):
                rel.aviso(n, r, "REGRA_CAMPOS_SALDOS_PERIODICOS_DIFERENTE_ZERO", f"conta {c[1]} toda zerada no período")
            per["saldos"][k] = (si, d, cr, sf, n)
        elif r == "I200":
            e.n_lcto += 1
            d = data(n, c, 2, "DT_LCTO")
            v = num(n, c, 3, "VL_LCTO")
            if c[1] in nums:
                rel.erro(n, r, "REGRA_REGISTRO_DUPLICADO", f"número de lançamento {c[1]} repetido")
            nums.add(c[1])
            if not v:
                rel.erro(n, r, "REGRA_OBRIG_NAO_MF_I200", f"lançamento {c[1]} com valor zero")
            if d and e.ini and e.fin and not e.ini <= d <= e.fin:
                rel.erro(n, r, "REGRA_DATA_INTERVALO_DO_ARQUIVO", f"lançamento {c[1]} com data fora do período do arquivo")
            if c[4] not in ("N", "E", "X"):
                rel.erro(n, r, "VALOR_INVALIDO", f"IND_LCTO = {c[4]!r}")
            if c[4] == "X" and not c[5]:
                rel.erro(n, r, "REGRA_DT_LCTO_EXT_OBRIGATORIA", f"lançamento extemporâneo {c[1]} sem DT_LCTO_EXT")
            if c[4] != "X" and c[5]:
                rel.erro(n, r, "REGRA_DT_LCTO_EXT_INDEVIDA", f"lançamento {c[1]} não é extemporâneo e tem DT_LCTO_EXT")
            idx = next((i for i, (a, b2) in enumerate(idx_data) if d and a and b2 and a <= d <= b2), None)
            lcto = dict(n=n, num=c[1], v=v, d=0, c=0, nd=0, nc=0, tipo=c[4], data=d, idx=idx)
        elif r == "I250":
            e.n_part += 1
            v = num(n, c, 3, "VL_DC")
            ct = e.contas.get(c[1])
            if not ct or ct["tipo"] != "A":
                rel.erro(n, r, "REGRA_CONTA_PARA_LANCAMENTO", f"conta {c[1]} {'é sintética' if ct else 'não está no plano de contas'}")
            elif lcto and lcto["tipo"] == "X" and ct["nat"] == "04":
                rel.erro(n, r, "REGRA_LANC_EXT_CONTA_RESULTADO", f"extemporâneo não pode usar conta de resultado ({c[1]})")
            if c[2] and c[2] not in e.ccustos:
                rel.erro(n, r, "REGRA_CCUS_NO_CENTRO_CUSTOS", f"centro de custos {c[2]} não está no I100")
            if not (c[6] or c[7]):
                rel.erro(n, r, "REGRA_HISTORICO_OBRIGATORIO", "partida sem histórico")
            if c[6] and c[6] not in e.hist:
                rel.erro(n, r, "REGRA_COD_HIS_PAD_NO_HISTORICO_PADRAO", f"histórico {c[6]} não está no I075")
            if c[8] and c[8] not in e.part:
                rel.aviso(n, r, "REGRA_CODIGO_PARTICIPANTE", f"participante {c[8]} não está no 0150")
            if c[4] not in ("D", "C"):
                rel.erro(n, r, "VALOR_INVALIDO", f"IND_DC = {c[4]!r}")
            if lcto:
                lado = "d" if c[4] == "D" else "c"
                lcto[lado] += v; lcto["n" + lado] += 1
                if lcto["idx"] is not None:
                    e.mov[lcto["idx"], c[1], c[2]][0 if lado == "d" else 1] += v
                if lcto["tipo"] == "E":
                    e.enc[lcto["data"], c[1], c[2]] += v if lado == "d" else -v
        elif r == "I350":
            d = data(n, c, 1, "DT_RES")
            if d in e.i350:
                rel.erro(n, r, "REGRA_DT_RES_DUPLICIDADE", f"data {c[1]} repetida")
            res = e.i350.setdefault(d, {})
        elif r == "I355":
            if (c[1], c[2]) in res:
                rel.erro(n, r, "REGRA_COD_CTA_DT_RES_DUPLICIDADE", f"conta {c[1]} repetida")
            res[c[1], c[2]] = sinal(num(n, c, 3, "VL_CTA"), c[4])
            ct = e.contas.get(c[1])
            if not ct or ct["nat"] != "04" or ct["tipo"] != "A":
                rel.erro(n, r, "REGRA_CONTA_RESULTADO", f"conta {c[1]} não é analítica de resultado (natureza 04)")
        elif r == "J005":
            demo = dict(n=n, ini=data(n, c, 1, "DT_INI"), fin=data(n, c, 2, "DT_FIN"), id=c[3], bp=[], dre=[])
            e.dem.append(demo)
            if c[3] not in ("1", "2"):
                rel.erro(n, r, "VALOR_INVALIDO", f"ID_DEM = {c[3]!r}")
            if c[3] == "2" and not c[4]:
                rel.erro(n, r, "REGRA_CAB_DEM_OBRIGATORIO", "demonstração consolidada exige cabeçalho")
        elif r in ("J100", "J150"):
            o = 0 if r == "J100" else 1
            lin = dict(n=n, cod=c[1 + o], tipo=c[2 + o], nivel=int(c[3 + o]) if c[3 + o].isdigit() else 0,
                       sup=c[4 + o], desc=c[6], ordem=c[1] if o else None,
                       grupo=c[5] if not o else c[11],
                       ini=sinal(num(n, c, 7, "VL_CTA_INI"), c[8]) if c[7] or not o else None,
                       fin=sinal(num(n, c, 9, "VL_CTA_FIN"), c[10]))
            demo["dre" if o else "bp"].append(lin)
            if lin["tipo"] not in ("T", "D"):
                rel.erro(n, r, "VALOR_INVALIDO", f"IND_COD_AGL = {lin['tipo']!r}")
            if lin["grupo"] not in (("A", "P") if not o else ("D", "R")):
                rel.erro(n, r, "VALOR_INVALIDO", f"grupo = {lin['grupo']!r}")
            if not lin["desc"]:
                rel.erro(n, r, "OBRIGATORIO", f"linha {lin['cod']} sem descrição")
        elif r == "J900":
            e.j900 = c; c.append(n)
        elif r == "J930":
            e.assin.append((n, c))
        elif r == "J935":
            if not (cpf_ok(c[1]) or cnpj_ok(c[1])):
                rel.erro(n, r, "REGRA_VALIDA_CNPJ", "CPF/CNPJ do auditor inválido")
            if len(c[1]) == 11 and not c[3]:
                rel.erro(n, r, "REGRA_COD_CVM_AUD_OBRIGATORIO", "auditor pessoa física exige registro na CVM")
        elif r == "9900":
            if c[1] in declarado:
                rel.erro(n, r, "REGRA_REG_BLC_DUPLICIDADE", f"total de {c[1]} repetido")
            declarado[c[1]] = (n, c[2])
        elif r.endswith("990") or r == "9999":
            totais[r] = (n, c[1])
    fecha()

    # ------------------------------------------------------------ contadores
    total = sum(e.contagem.values())
    for r in UNICOS:
        if e.contagem[r] != 1:
            rel.erro(0, r, "REGRA_OCORRENCIA_UNITARIA_ARQ", f"registro {r} deve aparecer 1 vez (aparece {e.contagem[r]})")
    for r, (n, q) in totais.items():
        real = total if r == "9999" else linhas_bloco[r[0]] - 0
        if r == "9990":
            real = linhas_bloco["9"]            # inclui 9999
        if not q.isdigit() or int(q) != real:
            rel.erro(n, r, "REGRA_QTD_LIN", f"declara {q} linhas; o arquivo tem {real}")
    for c, i, nome in ((e.i030, 4, "I030"), (e.j900, 5, "J900")):
        if c and (not c[i].isdigit() or int(c[i]) != total):
            rel.erro(c[-1], nome, "REGRA_IGUAL_QTD_LIN_REG9999", f"QTD_LIN {c[i]} difere do total {total}")
    for r, q in e.contagem.items():
        if r not in declarado:
            rel.erro(0, "9900", "REGRA_QTD_REG_BLC_OBRIGATORIO", f"falta o 9900 do registro {r}")
        elif declarado[r][1] != str(q):
            rel.erro(declarado[r][0], "9900", "REGRA_QTD_REG_BLC", f"{r}: declara {declarado[r][1]}, existem {q}")
    if e.i030 and e.j900:
        a, b, n = e.i030, e.j900, e.j900[-1]
        if a[2] != b[2]:
            rel.erro(n, "J900", "REGRA_IGUAL_NUM_ORD_REGI030", "número de ordem difere do I030")
        if a[3] != b[3]:
            rel.erro(n, "J900", "REGRA_VALIDA_CONTEUDO_NAT_LIVR", "natureza do livro difere do I030")
        if e.c0 and b[4] != e.c0[4]:
            rel.erro(n, "J900", "REGRA_IGUAL_NOME_REG0000", "nome difere do 0000")
        if e.c0 and (b[6], b[7]) != (e.c0[2], e.c0[3]):
            rel.erro(n, "J900", "REGRA_IGUAL_DT_INI/FIN_REG0000", "datas diferem do 0000")

    principal = not e.i010 or e.i010[1] in ("G", "R", "B")
    conferir_contas(e, rel, principal)
    if principal:
        conferir_saldos(e, rel)
        conferir_resultado(e, rel)
        conferir_demonstracoes(e, rel)
    conferir_assinantes(e, rel)
    if e.c0 and e.c0[15] == "1" and not e.contagem["J935"]:
        rel.erro(0, "J935", "AUDITOR", "empresa sujeita a auditoria independente (IND_GRANDE_PORTE = 1) exige J935")
    if e.c0 and e.c0[13] == "1" and not (e.contagem["J801"] and e.contagem["J932"]):
        rel.erro(0, "J801", "TERMO_VERIFICACAO", "ECD substituta exige o Termo de Verificação (J801) e seus signatários (J932)")
    return e


def conferir_contas(e, rel, principal):
    ref_obrig = bool(e.c0 and e.c0[22])
    for c in e.contas.values():
        n, cod = c["n"], c["cod"]
        if c["nivel"] < 1:
            rel.erro(n, "I050", "REGRA_MAIOR_QUE_UM", f"conta {cod}: nível inválido")
        if c["nivel"] == 1 and c["sup"]:
            rel.erro(n, "I050", "REGRA_CONTA_SUPERIOR_NAO_SE_APLICA", f"conta {cod} é nível 1 e não pode ter conta superior")
        if c["nivel"] > 1:
            s = e.contas.get(c["sup"])
            if not c["sup"]:
                rel.erro(n, "I050", "REGRA_COD_CTA_SUP_OBRIGATORIO", f"conta {cod} sem conta superior")
            elif not s or c["sup"] == cod:
                rel.erro(n, "I050", "REGRA_CTA_DE_NIVEL_SUPERIOR_INVALIDA", f"conta {cod}: superior {c['sup']} inexistente ou igual a ela")
            else:
                if s["tipo"] != "S":
                    rel.erro(n, "I050", "REGRA_CTA_DE_NIVEL_SUPERIOR_INVALIDA", f"conta {cod}: superior {c['sup']} não é sintética")
                if s["nivel"] != c["nivel"] - 1:
                    rel.erro(n, "I050", "REGRA_CTA_DE_NIVEL_SUPERIOR_INVALIDA", f"conta {cod} (nível {c['nivel']}): a superior {c['sup']} deve ser do nível imediatamente anterior, e é {s['nivel']}")
                if c["nivel"] > 2 and s["nat"] != c["nat"]:
                    rel.erro(n, "I050", "REGRA_NATUREZA_CONTA", f"conta {cod}: natureza {c['nat']} difere da superior ({s['nat']})")
        if principal and c["tipo"] == "A":
            if c["nat"] in ("01", "02", "03") and c["nivel"] < 4:
                rel.erro(n, "I050", "REGRA_VALIDA_NIVEL_CONTAS", f"conta analítica {cod} está no nível {c['nivel']}; o plano patrimonial precisa de 4 níveis ou mais")
            if ref_obrig and not c["ref"]:
                rel.erro(n, "I051", "REGRA_I051_OBRIGATORIO", f"conta {cod} - {c['nome']} sem conta referencial")


def conferir_saldos(e, rel):
    if e.c0 and getattr(e, "ini", None) and getattr(e, "fin", None):
        esperado = meses(e.ini, e.fin)
        tem = [(p["ini"], p["fin"]) for p in e.periodos]
        for a, b in esperado:
            if (a, b) not in tem:
                rel.erro(0, "I150", "REGRA_CONTINUIDADE_SALDOS_PERIODICOS", f"falta o período {a:%d/%m/%Y} a {b:%d/%m/%Y}")
        for p in e.periodos:
            if (p["ini"], p["fin"]) not in esperado:
                rel.erro(p["n"], "I150", "REGRA_DATA_MES", "período não corresponde a um mês do arquivo")
    ant = None
    for i, p in enumerate(e.periodos):
        s = p["saldos"]; n = p["n"]; mes = f"{p['fin']:%m/%Y}" if p["fin"] else "?"
        if not s:
            rel.erro(n, "I150", "REGRA_CONTINUIDADE_SALDOS_PERIODICOS", f"{mes} sem nenhum I155")
        for pos, nome in ((0, "saldos iniciais"), (3, "saldos finais")):
            t = sum(v[pos] for v in s.values())
            if t:
                rel.erro(n, "I155", "REGRA_VALIDACAO_SOMA_SALDO", f"{mes}: {nome} não fecham, diferença de {brl(t)} {'D' if t > 0 else 'C'}")
        d, c = sum(v[1] for v in s.values()), sum(v[2] for v in s.values())
        if d != c:
            rel.erro(n, "I155", "REGRA_VALIDACAO_DC_SALDOS", f"{mes}: débitos {brl(d)} e créditos {brl(c)}")
        for (cta, cc), v in s.items():
            ct = e.contas.get(cta)
            if not ct or ct["tipo"] != "A":
                rel.erro(v[4], "I155", "REGRA_CONTA_PARA_LANCAMENTO", f"conta {cta} {'é sintética' if ct else 'não está no plano de contas'}")
            if cc and cc not in e.ccustos:
                rel.erro(v[4], "I155", "REGRA_CCUS_NO_CENTRO_CUSTOS", f"centro de custos {cc} não está no I100")
            m = e.mov.get((i, cta, cc), (0, 0))
            for pos, nome in ((0, "DEB"), (1, "CRED")):
                if m[pos] != v[pos + 1]:
                    rel.erro(v[4], "I155", f"REGRA_VALIDACAO_VALOR_{nome}", f"{mes}, conta {cta}{'/' + cc if cc else ''}: I155 diz {brl(v[pos + 1])}, lançamentos somam {brl(m[pos])}")
        for (j, cta, cc), m in e.mov.items():
            if j == i and (cta, cc) not in s:
                rel.erro(n, "I155", "REGRA_VALIDACAO_VALOR_DEB/CRED", f"{mes}: conta {cta} tem lançamentos e não tem I155")
        if ant is not None:
            for k in set(ant) | set(s):
                a, b = ant.get(k, (0,) * 5)[3], s.get(k, (0,) * 5)[0]
                if a != b:
                    rel.erro(s.get(k, (0, 0, 0, 0, n))[4], "I155", "REGRA_VALIDACAO_SALDO_INI_DIF_FIN", f"{mes}, conta {k[0]}: saldo inicial {brl(b)} difere do final anterior {brl(a)}")
        ant = s
    if e.periodos and e.periodos[-1]["saldos"]:
        for (cta, _), v in e.periodos[-1]["saldos"].items():
            ct = e.contas.get(cta)
            if ct and v[3] and not RETIFICADORA.search(sem_acento(ct["nome"])):
                if ct["nat"] == "01" and v[3] < 0:
                    rel.revisar(v[4], "I155", "SALDO_INVERTIDO", f"ativo com saldo credor no fim: {cta} - {ct['nome']} ({brl(v[3])} C)")
                if ct["nat"] == "02" and v[3] > 0:
                    rel.revisar(v[4], "I155", "SALDO_INVERTIDO", f"passivo com saldo devedor no fim: {cta} - {ct['nome']} ({brl(v[3])} D)")


def conferir_resultado(e, rel):
    ex = getattr(e, "ex", None)
    if ex and getattr(e, "ini", None) and e.ini <= ex <= e.fin:
        if ex not in e.i350:
            rel.erro(0, "I350", "REGRA_ENCERRAMENTO_EXERCICIO", f"o exercício encerra em {ex:%d/%m/%Y} e não há I350 nessa data")
        if not any(d["fin"] == ex and d["bp"] and d["dre"] for d in e.dem):
            rel.erro(0, "J005", "REGRA_REGISTRO_OBRIGATORIO_J005_FIM_EXERCICIO", "falta balanço (J100) e DRE (J150) na data de encerramento")
        p = next((p for p in e.periodos if p["fin"] == ex), None)
        for (cta, cc), v in (p["saldos"] if p else {}).items():
            if v[3] and e.contas.get(cta, {}).get("nat") == "04":
                rel.erro(v[4], "I355", "REGRA_VALIDACAO_CONTA_RESULTADO", f"conta de resultado {cta} ficou com saldo {brl(v[3])} depois do encerramento")
    datas = {d for d, _, _ in e.enc}
    for d in datas - set(e.i350):
        rel.erro(0, "I350", "REGRA_I350_AUSENTE", f"há lançamentos de encerramento em {d} sem I350")
    for d, contas in e.i350.items():
        if d not in datas:
            rel.erro(0, "I355", "REGRA_REGISTRO_OBRIGATORIO_I350", f"I350 de {d} sem lançamento de encerramento (tipo E)")
        chaves = set(contas) | {(c, cc) for dd, c, cc in e.enc if dd == d and e.contas.get(c, {}).get("nat") == "04"}
        for k in chaves:
            if contas.get(k, 0) + e.enc.get((d, *k), 0):
                rel.erro(0, "I355", "REGRA_VALIDACAO_SALDO_CONTA", f"{d}, conta {k[0]}: saldo antes do encerramento {brl(contas.get(k, 0))} não bate com o lançamento E {brl(e.enc.get((d, *k), 0))}")


def agl_de(conta, cc):
    d = dict(conta["agl"])
    return d.get(cc, d.get(""))


def conferir_demonstracoes(e, rel):
    for dem in e.dem:
        for reg, linhas in (("J100", dem["bp"]), ("J150", dem["dre"])):
            if not linhas:
                rel.erro(dem["n"], reg, "REGRA_OBRIGATORIA_DEMONSTRACAO", f"J005 sem nenhum {reg}")
                continue
            por = {}
            for l in linhas:
                if l["cod"] in por:
                    rel.erro(l["n"], reg, "REGRA_COD_AGL_DUPLICIDADE", f"código {l['cod']} repetido")
                por[l["cod"]] = l
            filhos = collections.defaultdict(list)
            for l in linhas:
                if l["nivel"] == 1:
                    if l["tipo"] != "T":
                        rel.erro(l["n"], reg, "REGRA_VALIDA_NIVEL_AGL", f"{l['cod']}: nível 1 deve ser totalizador (T)")
                    if l["sup"]:
                        rel.erro(l["n"], reg, "REGRA_COD_AGL_NAO_SE_APLICA", f"{l['cod']}: nível 1 não tem código superior")
                    continue
                s = por.get(l["sup"])
                if not s or s["tipo"] != "T" or s["nivel"] >= l["nivel"]:
                    rel.erro(l["n"], reg, "REGRA_COD_AGL_DE_NIVEL_SUPERIOR_INVALIDO", f"{l['cod']}: superior {l['sup']!r} deve existir, ser T e ter nível menor")
                filhos[l["sup"]].append(l)
            for l in linhas:
                if l["tipo"] == "T":
                    for x in ("ini", "fin"):
                        if l[x] is not None:
                            t = sum(f[x] or 0 for f in filhos[l["cod"]])
                            if t != l[x]:
                                rel.erro(l["n"], reg, "REGRA_SOMA_DAS_PARCELAS" if reg == "J100" else "REGRA_SOMA_NIVEIS_DRE", f"{l['cod']}: total {'inicial' if x == 'ini' else 'final'} {brl(l[x])}, filhos somam {brl(t)}")
            det = {l["cod"]: l for l in linhas if l["tipo"] == "D"}
            tot = {l["cod"] for l in linhas if l["tipo"] == "T"}
            n1 = [l for l in linhas if l["nivel"] == 1]
            if reg == "J100":
                if sorted(l["grupo"] for l in n1) != ["A", "P"]:
                    rel.erro(dem["n"], reg, "REGRA_EXISTEM_2_NIVEIS_1", "o balanço precisa de exatamente 2 linhas de nível 1: uma A e uma P")
                else:
                    for x, nome in (("ini", "inicial"), ("fin", "final")):
                        if n1[0][x] + n1[1][x]:
                            rel.erro(dem["n"], reg, "REGRA_VALIDA_ATIVO_PASSIVO", f"saldo {nome}: ativo {brl(n1[0][x])} e passivo + PL {brl(n1[1][x])}")
            else:
                if len(n1) != 1:
                    rel.erro(dem["n"], reg, "REGRA_OCO_UNICA_NIVEL_1", f"a DRE precisa de exatamente 1 linha de nível 1 (há {len(n1)})")
                ordens = [l["ordem"] for l in linhas]
                if len(set(ordens)) != len(ordens):
                    rel.erro(dem["n"], reg, "REGRA_NU_ORDEM_DUPLICADO", "NU_ORDEM repetido")
            if not det:
                rel.erro(dem["n"], reg, "REGRA_EXISTE_IND_COD_AGLU_DETALHE", "nenhuma linha de detalhe (D)")
            if dem["id"] != "1":
                continue
            usados = collections.defaultdict(set)
            for ct in e.contas.values():
                for _, a in ct["agl"]:
                    usados[a].add(ct["nat"])
                    if a in tot:
                        rel.erro(ct["n"], "I052", "REGRA_AGLUTINACAO_EM_SINTETICA", f"conta {ct['cod']} aponta para {a}, que é totalizador")
            for a, l in det.items():
                if a not in usados:
                    rel.erro(l["n"], reg, "REGRA_OBRIGATORIO_I052", f"linha {a} sem nenhuma conta no I052")
                else:
                    ok = {"04"} if reg == "J150" else {"01"} if l["grupo"] == "A" else {"02", "03"}
                    if usados[a] - ok:
                        rel.erro(l["n"], reg, "REGRA_OBRIGATORIO_I052_MESMO_GRUPO", f"linha {a} recebe contas de natureza {sorted(usados[a] - ok)}")
            comparar_com_contas(e, rel, dem, reg, det)


def comparar_com_contas(e, rel, dem, reg, det):
    def acumula(pares):
        t = collections.defaultdict(int); fora = 0
        for (cta, cc), v in pares:
            ct = e.contas.get(cta)
            if not ct or (ct["nat"] == "04") != (reg == "J150") or ct["nat"] in ("05", "09"):
                continue
            a = agl_de(ct, cc)
            if a in det:
                t[a] += v
            elif v:
                fora += 1
                if fora <= 5:
                    rel.aviso(ct["n"], "I052", "CONTA_FORA_DA_DEMONSTRACAO", f"conta {cta} tem saldo {brl(v)} e não aparece no {reg}")
        return t
    if reg == "J100":
        for x, chave, pos, sev in (("fin", "fin", 3, rel.erro), ("ini", "ini", 0, rel.aviso)):
            p = next((p for p in e.periodos if p[chave] == dem[x]), None)
            if not p:
                continue
            t = acumula(((k, v[pos]) for k, v in p["saldos"].items()))
            for a, l in det.items():
                if t[a] != l[x]:
                    sev(l["n"], reg, f"REGRA_VALIDA_BALANCO_SALDO_{x.upper()}", f"linha {a}: demonstração {brl(l[x])}, contas somam {brl(t[a])}")
    else:
        datas = [d for d in e.i350 if d and dem["ini"] and dem["fin"] and dem["ini"] <= d <= dem["fin"]]
        soma = collections.defaultdict(int)
        for d in datas:
            for k, v in e.i350[d].items():
                soma[k] += v
        t = acumula(soma.items())
        sev = rel.erro if len(datas) == 1 else rel.aviso
        for a, l in det.items():
            if t[a] != l["fin"]:
                sev(l["n"], reg, "REGRA_VALIDA_SALDO_COM_DRE", f"linha {a}: demonstração {brl(l['fin'])}, contas somam {brl(t[a])}")


def conferir_assinantes(e, rel):
    cods = [c[4] for _, c in e.assin]
    if "900" not in cods or not any(x != "900" for x in cods):
        rel.erro(0, "J930", "REGRA_OBRIGATORIO_ASSIN_CONTADOR", "é preciso um contador (900) e mais um signatário com outra qualificação")
    resp = sum(1 for _, c in e.assin if c[11] == "S")
    if resp != 1:
        rel.erro(0, "J930", "REGRA_OBRIGATORIO_UM_RESP_LEGAL", f"deve haver um único responsável (IND_RESP_LEGAL = S); há {resp}")
    vistos = set()
    for n, c in e.assin:
        doc, cod = c[2], c[4]
        if (doc, cod) in vistos:
            rel.erro(n, "J930", "REGRA_DUPLICIDADE_ASSINANTE", f"{c[1]} repetido com o mesmo código")
        vistos.add((doc, cod))
        if not (cpf_ok(doc) if len(doc) == 11 else cnpj_ok(doc)):
            rel.erro(n, "J930", "REGRA_VALIDA_CPF/CNPJ", f"{c[1]}: CPF/CNPJ inválido")
        if cod not in COD_ASSIN:
            rel.erro(n, "J930", "VALOR_INVALIDO", f"código de assinante {cod!r}")
        if c[11] not in ("S", "N"):
            rel.erro(n, "J930", "VALOR_INVALIDO", "IND_RESP_LEGAL deve ser S ou N")
        if cod == "001" and len(doc) != 14:
            rel.erro(n, "J930", "ASSINANTE_ECNPJ", "o código 001 é a assinatura com e-CNPJ: informe o CNPJ")
        if cod == "900":
            if c[11] == "S":
                rel.erro(n, "J930", "REGRA_QUALIF_INV_RESP_LEGAL", "o contador não pode ser o responsável legal da assinatura")
            falta = [nome for i, nome in ((5, "CRC"), (6, "e-mail"), (7, "telefone"), (8, "UF do CRC")) if not c[i]]
            if falta:
                rel.erro(n, "J930", "REGRA_OBRIGATORIO_CONTADOR", "contador sem " + ", ".join(falta))
            if not (c[9] and c[10]):
                rel.aviso(n, "J930", "REGRA_ADVERTENCIA_CONTADOR", "contador sem certidão de regularidade do CRC (número e validade)")
        if c[8] and c[8] not in UF_IBGE:
            rel.erro(n, "J930", "REGRA_TABELA_UF", f"UF do CRC {c[8]!r} inválida")
        if c[9] and not re.fullmatch(r"[A-Z]{2}/\d{4}/\d+", c[9]):
            rel.aviso(n, "J930", "REGRA_VALIDA_FORMATO_SEQUENCIAL_CRC", f"certidão {c[9]!r} fora do formato UF/ano/número")


def imprimir(rel, limite=8):
    """Relatório agrupado por regra: curto mesmo com milhares de ocorrências."""
    g = collections.OrderedDict()
    for sev in ("ERRO", "AVISO", "REVISAR"):
        for i in rel.itens:
            if i["severidade"] == sev:
                g.setdefault((sev, i["registro"], i["regra"]), []).append(i)
    for (sev, reg, regra), its in g.items():
        print(f"\n[{sev}] {reg} {regra}: {len(its)} ocorrência(s)")
        for i in its[:limite]:
            print(f"   {'linha ' + str(i['linha']) + ': ' if i['linha'] else ''}{i['mensagem']}")
        if len(its) > limite:
            print(f"   ... e mais {len(its) - limite}")
    print(f"\nRESULTADO: {rel.n('ERRO')} erro(s), {rel.n('AVISO')} aviso(s), {rel.n('REVISAR')} item(ns) a revisar")
    if not rel.n("ERRO"):
        print("Pré-validação sem erros. Falta importar e validar no PGE da Receita, que é quem decide.")
