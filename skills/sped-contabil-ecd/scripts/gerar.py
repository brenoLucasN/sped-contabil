"""Monta a ECD (livro G, Leiaute 9) a partir da planilha de entrada."""
import collections
import datetime as dt

import entrada
from comum import (NATUREZA, NATUREZA_TEXTO, VERSAO_LC, ErroEntrada, brl, codigo, dc, dma, fmt, limpar, meses,
                   para_centavos, para_data, sem_acento, so_doc)
from entrada import cod, txt

QUALIF = {"001": "SIGNATÁRIO DA ECD COM E-CNPJ OU E-PJ", "203": "DIRETOR", "205": "ADMINISTRADOR", "309": "PROCURADOR",
          "801": "EMPRESARIO", "900": "CONTADOR/CONTABILISTA"}


class Erros(list):
    """Lista de problemas que também os separa por etapa do preenchimento."""
    etapa = "empresa"

    def __init__(self):
        super().__init__(); self.por = {}

    def append(self, m):
        self.por.setdefault(self.etapa, []).append(m); super().append(m)


class Livro:
    def __init__(self):
        self.contas = collections.OrderedDict(); self.ini = {}; self.lctos = []; self.cc = []; self.avisos = []


def carregar(caminho):
    d = entrada.ler(caminho); L = Livro(); L.erros = Erros()
    L.emp = {sem_acento(txt(x, "campo")): x.get("valor") for x in d["empresa"]}
    for c, p, _ in entrada.EMPRESA:
        if L.emp.get(c) in (None, ""):
            L.emp[c] = p
    for a, m in d["_problemas"]:
        L.erros.etapa = {"centros_custo": "contas", "demonstracoes": "contas"}.get(a, a); L.erros.append(m)
    L.erros.etapa = "empresa"

    def tenta(f, *a):
        try:
            return f(*a)
        except ErroEntrada as x:
            L.erros.append(str(x))

    # datas vazias são pendência (ver pendencias.py), não erro de preenchimento
    L.dt_ini, L.dt_fin, L.dt_ex = (tenta(para_data, L.emp[c], f"empresa, {c}", False) for c in ("dt_ini", "dt_fin", "dt_ex_social"))
    L.conta_res = tenta(codigo, L.emp["conta_resultado"], "empresa, conta_resultado") or ""
    if L.dt_ini and L.dt_fin and L.dt_ini > L.dt_fin:
        L.erros.append("empresa: dt_ini é posterior a dt_fin")
    L.erros.etapa = "contas"
    for x in d["contas"]:
        o = f"contas, linha {x['_l']}"
        c = tenta(cod, x, "codigo", "contas")
        if not c:
            L.erros.append(f"{o}: conta sem código"); continue
        nat = sem_acento(txt(x, "natureza")); nat = NATUREZA_TEXTO.get(nat, nat.zfill(2))
        tipo = txt(x, "tipo")[:1].upper()
        if nat not in NATUREZA:
            L.erros.append(f"{o}: natureza {x.get('natureza')!r} não reconhecida")
        if tipo not in ("S", "A"):
            L.erros.append(f"{o}: tipo deve ser S (sintética) ou A (analítica)")
        if c in L.contas:
            L.erros.append(f"{o}: conta {c} repetida")
        L.contas[c] = dict(cod=c, nome=txt(x, "nome"), nat=nat, tipo=tipo, sup=tenta(cod, x, "superior", "contas") or "",
                           ref=tenta(cod, x, "cod_ref", "contas") or "", agl=tenta(cod, x, "cod_agl", "contas") or "")
    niveis(L)
    for x in d["centros_custo"]:
        L.cc.append((tenta(cod, x, "codigo", "centros_custo"), txt(x, "nome")))
    ccs = {c for c, _ in L.cc}

    def chave(x, aba):
        c, k = tenta(cod, x, "conta", aba), tenta(cod, x, "centro_custo", aba) or ""
        if c is not None and L.contas and (c not in L.contas or L.contas[c]["tipo"] != "A"):
            L.erros.append(f"{aba}, linha {x['_l']}: conta {c!r} {'é sintética' if c in L.contas else 'não está no plano de contas'}")
        if k and k not in ccs:
            L.erros.append(f"{aba}, linha {x['_l']}: centro de custo {k!r} não cadastrado")
        return c, k

    def lado(x, aba):
        s = txt(x, "dc")[:1].upper()
        if s not in ("D", "C"):
            L.erros.append(f"{aba}, linha {x['_l']}: dc deve ser D ou C")
        return 1 if s == "D" else -1

    L.erros.etapa = "saldos_iniciais"
    for x in d["saldos_iniciais"]:
        k = chave(x, "saldos_iniciais")
        v = tenta(para_centavos, x.get("valor"), f"saldos_iniciais, linha {x['_l']}") or 0
        if v:
            if k in L.ini:
                L.erros.append(f"saldos_iniciais, linha {x['_l']}: conta {k[0]} repetida")
            L.ini[k] = v * lado(x, "saldos_iniciais")
    t = sum(L.ini.values())
    if t:
        L.erros.append(f"saldos iniciais não fecham: diferença de {brl(t)} {'devedora' if t > 0 else 'credora'}")

    L.erros.etapa = "lancamentos"
    g = collections.OrderedDict()
    for x in d["lancamentos"]:
        o = f"lancamentos, linha {x['_l']}"
        n = tenta(cod, x, "numero", "lancamentos")
        if not n:
            L.erros.append(f"{o}: lançamento sem número"); continue
        k = chave(x, "lancamentos")
        v = tenta(para_centavos, x.get("valor"), o)
        data = tenta(para_data, x.get("data"), o)
        ext = tenta(para_data, x.get("data_ext"), o, False)
        tipo = txt(x, "tipo")[:1].upper() or "N"
        if v == 0:
            L.erros.append(f"{o}: valor zero")
        if tipo not in ("N", "E", "X"):
            L.erros.append(f"{o}: tipo deve ser N, E ou X")
        if tipo == "X" and not ext:
            L.erros.append(f"{o}: lançamento extemporâneo exige data_ext")
        if not txt(x, "historico"):
            L.erros.append(f"{o}: sem histórico")
        if data and L.dt_ini and L.dt_fin and not L.dt_ini <= data <= L.dt_fin:
            L.erros.append(f"{o}: data {data:%d/%m/%Y} fora do período do arquivo")
        if v is None or data is None:
            continue
        l = g.setdefault(n, dict(num=n, data=data, tipo=tipo, ext=ext, part=[]))
        if (l["data"], l["tipo"]) != (data, tipo):
            L.erros.append(f"{o}: lançamento {n} com datas ou tipos diferentes entre as partidas")
        l["part"].append((k, v * lado(x, "lancamentos"), txt(x, "historico"), txt(x, "documento")))
    for l in g.values():
        s = sum(p[1] for p in l["part"])
        if s:
            L.erros.append(f"lançamento {l['num']} de {l['data']:%d/%m/%Y} não fecha: diferença de {brl(s)} {'a débito' if s > 0 else 'a crédito'}")
    L.lctos = sorted(g.values(), key=lambda l: (l["data"], l["tipo"] == "E"))
    L.sig = d["signatarios"]; L.dem = d["demonstracoes"]
    return L


def niveis(L):
    """Deduz conta superior pelo prefixo (1.1.01 -> 1.1) quando a coluna está vazia, e calcula o nível."""
    for c in L.contas.values():
        if not c["sup"] and "." in c["cod"]:
            p = c["cod"].rpartition(".")[0]
            while p and p not in L.contas:
                p = p.rpartition(".")[0]
            c["sup"] = p
    for c in L.contas.values():
        cadeia, x = [c["cod"]], c
        while x["sup"]:
            if x["sup"] not in L.contas:
                L.erros.append(f"conta {x['cod']}: superior {x['sup']!r} não está no plano"); break
            if x["sup"] in cadeia:
                L.erros.append(f"conta {c['cod']}: hierarquia em círculo"); break
            x = L.contas[x["sup"]]; cadeia.insert(0, x["cod"])
        c["cadeia"] = cadeia; c["nivel"] = len(cadeia)
        if c["sup"] and L.contas.get(c["sup"], {}).get("tipo") == "A":
            L.erros.append(f"conta {c['cod']}: superior {c['sup']} é analítica")


def saldo_ate(L, data, sem_enc_em=None):
    """Saldo por (conta, cc) ao fim do dia; sem_enc_em ignora os lançamentos E daquela data."""
    s = collections.defaultdict(int, L.ini)
    for l in L.lctos:
        if l["data"] <= data and not (l["tipo"] == "E" and l["data"] == sem_enc_em):
            for k, v, _, _ in l["part"]:
                s[k] += v
    return s


def encerrar(L, destino, datas):
    c = L.contas.get(destino)
    if not c or c["tipo"] != "A" or c["nat"] != "03":
        raise ErroEntrada(f"--encerrar: {destino!r} precisa ser conta analítica de Patrimônio Líquido")
    if any(l["tipo"] == "E" for l in L.lctos):
        raise ErroEntrada("--encerrar: a planilha já tem lançamentos de encerramento (tipo E)")
    nums = {l["num"] for l in L.lctos}
    for d in sorted(datas):
        s = saldo_ate(L, d)
        res = {k: v for k, v in s.items() if v and L.contas[k[0]]["nat"] == "04"}
        for suf, lado in (("R", -1), ("D", 1)):          # receitas (credoras) e despesas (devedoras)
            it = [(k, v) for k, v in res.items() if v * lado > 0]
            if not it:
                continue
            h = f"ENCERRAMENTO DAS CONTAS DE RESULTADO EM {d:%d/%m/%Y}"
            num = f"ENC{d:%Y%m%d}{suf}"
            if num in nums:
                raise ErroEntrada(f"--encerrar: já existe um lançamento {num}")
            L.lctos.append(dict(num=num, data=d, tipo="E", ext=None,
                                part=[(k, -v, h, "") for k, v in it] + [((destino, ""), sum(v for _, v in it), h, "")]))
        t = -sum(res.values())
        L.avisos.append(f"encerramento gerado em {d:%d/%m/%Y}: {'lucro' if t >= 0 else 'prejuízo'} de {brl(t)} levado à conta {destino}")
    L.lctos.sort(key=lambda l: (l["data"], l["tipo"] == "E"))


# ------------------------------------------------------------------ demonstrações
def arvore_auto(L, grupo, raiz, contas, N):
    """Uma única linha de nível 1; detalhe = conta do nível N (ou a própria analítica, se mais rasa)."""
    nos = collections.OrderedDict(); de = {}
    tops = {L.contas[c]["cadeia"][0] for c in contas}
    unico = len(tops) == 1 and L.contas[next(iter(tops))]["tipo"] == "S"
    if not unico:
        if raiz[0] in L.contas:
            raise ErroEntrada(f"código de conta {raiz[0]} conflita com o totalizador das demonstrações")
        nos[raiz[0]] = dict(sup="", desc=raiz[1], tipo="T", grupo=grupo)
    for c in L.contas:                      # mantém a ordem do plano
        if c not in contas:
            continue
        cad = L.contas[c]["cadeia"]
        cad = cad[:N] if len(cad) > N else cad
        for i, k in enumerate(cad):
            nos.setdefault(k, dict(sup=cad[i - 1] if i else ("" if unico else raiz[0]), desc=L.contas[k]["nome"],
                                   tipo="D" if i == len(cad) - 1 else "T", grupo=grupo))
        de[c] = cad[-1]
    return ordenar(nos), de


def ordenar(nos):
    filhos = collections.defaultdict(list)
    for k, n in nos.items():
        filhos[n["sup"]].append(k)
    out = collections.OrderedDict()

    def desce(k, nivel):
        nos[k]["nivel"] = nivel; out[k] = nos[k]
        for f in filhos[k]:
            desce(f, nivel + 1)
    for k in filhos[""]:
        desce(k, 1)
    if len(out) != len(nos):
        raise ErroEntrada("demonstracoes: há linhas cujo superior não existe: " + ", ".join(set(nos) - set(out)))
    return out


def arvore_manual(L, contas, tipo):
    nos = collections.OrderedDict()
    for x in L.dem:
        t = sem_acento(txt(x, "tipo")).upper()
        if (t == "DRE") == (tipo == "DRE"):
            c = cod(x, "cod_agl", "demonstracoes")
            nos[c] = dict(sup=cod(x, "superior", "demonstracoes"), desc=txt(x, "descricao"), tipo="D", grupo=t[:1])
            if t not in ("ATIVO", "PASSIVO", "DRE"):
                raise ErroEntrada(f"demonstracoes, linha {x['_l']}: tipo deve ser ATIVO, PASSIVO ou DRE")
    for n in nos.values():
        if n["sup"] in nos:
            nos[n["sup"]]["tipo"] = "T"
    de, erros = {}, []
    for c in contas:
        a = L.contas[c]["agl"]
        if a in nos and nos[a]["tipo"] == "D":
            de[c] = a
        else:
            erros.append(f"{c} - {L.contas[c]['nome']} (cod_agl {a!r})")
    if erros:
        raise ErroEntrada(f"{len(erros)} conta(s) com saldo sem linha de detalhe em demonstracoes:\n  - " + "\n  - ".join(erros[:40]))
    return ordenar(nos), de


def totais(nos, folhas):
    v = {k: folhas.get(k, 0) if n["tipo"] == "D" else 0 for k, n in nos.items()}
    for k in reversed(nos):                 # filhos vêm sempre depois do pai
        if nos[k]["sup"]:
            v[nos[k]["sup"]] += v[k]
    return v


def demonstracoes(L, dre_ant):
    """-> (linhas do bloco J, {conta: cod_agl})"""
    datas_e = sorted({l["data"] for l in L.lctos if l["tipo"] == "E" and l["data"] <= L.dt_ex})
    s0, s1 = L.ini, saldo_ate(L, L.dt_ex)
    N = int(str(L.emp["nivel_demonstracao"]))
    if N < 2:
        raise ErroEntrada("nivel_demonstracao deve ser 2 ou mais")
    nat = lambda k: L.contas[k[0]]["nat"]
    pat = {k for k in set(s0) | set(s1) if (s0.get(k) or s1.get(k)) and nat(k) in ("01", "02", "03")}
    res = collections.defaultdict(int)
    for d in datas_e:
        for k, v in saldo_ate(L, d, d).items():
            if v and nat(k) == "04":
                res[k] += v
    out = [["J005", dma(L.dt_ini), dma(L.dt_ex), "1", ""]]
    de = {}
    grupos = (("A", ("AGL.ATIVO", "ATIVO"), {k[0] for k in pat if nat(k) == "01"}),
              ("P", ("AGL.PASSIVO", "PASSIVO E PATRIMÔNIO LÍQUIDO"), {k[0] for k in pat if nat(k) in ("02", "03")}))
    nos = collections.OrderedDict()
    if L.dem:
        nos, de = arvore_manual(L, {k[0] for k in pat}, "BP")
    else:
        for g, raiz, cs in grupos:
            if not cs:
                raise ErroEntrada(f"não há contas com saldo para o lado {raiz[1]} do balanço")
            n, m = arvore_auto(L, g, raiz, cs, N)
            nos.update(n); de.update(m)
    f0, f1 = collections.defaultdict(int), collections.defaultdict(int)
    for k in pat:
        f0[de[k[0]]] += s0.get(k, 0); f1[de[k[0]]] += s1.get(k, 0)
    t0, t1 = totais(nos, f0), totais(nos, f1)
    for k, n in nos.items():
        p = "D" if n["grupo"] == "A" else "C"
        out.append(["J100", k, n["tipo"], str(n["nivel"]), n["sup"], n["grupo"], n["desc"],
                    fmt(t0[k]), dc(t0[k], p), fmt(t1[k]), dc(t1[k], p), ""])
    if res:
        cs = {k[0] for k in res}
        nos, m = arvore_manual(L, cs, "DRE") if L.dem else arvore_auto(L, "R", ("AGL.RESULTADO", "RESULTADO DO PERÍODO"), cs, N)
        de.update(m); f = collections.defaultdict(int)
        for k, v in res.items():
            f[m[k[0]]] += v
        t = totais(nos, f)
        for i, (k, n) in enumerate(nos.items(), 1):
            a = dre_ant.get(k)
            out.append(["J150", str(i), k, n["tipo"], str(n["nivel"]), n["sup"], n["desc"],
                        fmt(a) if a is not None else "", dc(a, "C") if a is not None else "",
                        fmt(t[k]), dc(t[k], "C"), "D" if t[k] > 0 else "R", ""])
    return out, de


# ------------------------------------------------------------------ arquivo
def montar(L, so_mov=False, dre_ant=None):
    E = L.emp
    if sem_acento(E["cod_plan_ref"]) in ("nao", "n"):
        E["cod_plan_ref"] = ""
    g = lambda c: limpar(E.get(c))
    cnpj, nire, nome = so_doc(E["cnpj"], 14), so_doc(E["nire"], 11) if E["nire"] else "", g("nome")
    usadas = {k[0] for k in L.ini} | {p[0][0] for l in L.lctos for p in l["part"]}
    b0 = [["0000", "LECD", dma(L.dt_ini), dma(L.dt_fin), nome, cnpj, g("uf").upper(), so_doc(E["ie"], 1) if E["ie"] else "",
           g("cod_mun"), g("im"), g("ind_sit_esp"), g("ind_sit_ini_per"), "1" if nire else "0", "0", "",
           g("ind_grande_porte"), "0", "", "N", "N", g("ind_centralizada"), g("ind_mudanc_pc"), g("cod_plan_ref")],
          ["0001", "0"], ["0007", "00", ""]]
    i_ = [["I001", "0"], ["I010", "G", VERSAO_LC],
          ["I030", "TERMO DE ABERTURA", g("num_ord"), g("nat_livr"), "#TOTAL", nome, nire, cnpj,
           dma(para_data(E["dt_arq"], "empresa, dt_arq", False)), "", g("municipio"), dma(L.dt_ex)]]
    tem_ex = L.dt_ini <= L.dt_ex <= L.dt_fin
    J, de = demonstracoes(L, dre_ant or {}) if tem_ex else ([], {})
    if not tem_ex:
        L.avisos.append("o exercício social não encerra neste período: arquivo sem demonstrações (bloco J só com termos)")

    manter = set(L.contas)
    if so_mov:
        manter = {a for c in usadas for a in L.contas[c]["cadeia"]}
    filhos = collections.defaultdict(list)
    for c in L.contas.values():
        if c["cod"] in manter:
            filhos[c["sup"]].append(c)

    pilha = list(reversed(filhos[""]))
    while pilha:                            # pai antes dos filhos
        c = pilha.pop()
        i_.append(["I050", dma(L.dt_ini), c["nat"], c["tipo"], str(c["nivel"]), c["cod"], c["sup"], c["nome"]])
        if c["tipo"] == "A":
            if c["ref"] and g("cod_plan_ref"):
                i_.append(["I051", "", c["ref"]])
            if c["cod"] in de:
                i_.append(["I052", "", de[c["cod"]]])
        pilha.extend(reversed(filhos[c["cod"]]))
    i_ += [["I100", dma(L.dt_ini), c, n] for c, n in L.cc]

    saldo = dict(L.ini); p = 0
    for a, b in meses(L.dt_ini, L.dt_fin):
        mov = collections.defaultdict(lambda: [0, 0])
        while p < len(L.lctos) and L.lctos[p]["data"] <= b:
            for k, v, _, _ in L.lctos[p]["part"]:
                mov[k][0 if v > 0 else 1] += abs(v)
            p += 1
        i_.append(["I150", dma(a), dma(b)])
        for k in sorted(set(saldo) | set(mov)):
            s, (d, c) = saldo.get(k, 0), mov.get(k, (0, 0))
            if s or d or c:
                f = s + d - c
                pad = dc(s, dc(f, "D"))
                i_.append(["I155", *k, fmt(s), dc(s, pad), fmt(d), fmt(c), fmt(f), dc(f, pad)])
                saldo[k] = f
    for l in L.lctos:
        i_.append(["I200", l["num"], dma(l["data"]), fmt(sum(v for _, v, _, _ in l["part"] if v > 0)), l["tipo"], dma(l["ext"])])
        for k, v, h, doc in l["part"]:
            i_.append(["I250", *k, fmt(v), dc(v), doc, "", h, ""])
    for d in sorted({l["data"] for l in L.lctos if l["tipo"] == "E"}):
        i_.append(["I350", dma(d)])
        for k, v in sorted(saldo_ate(L, d, d).items()):
            if v and L.contas[k[0]]["nat"] == "04":
                i_.append(["I355", *k, fmt(v), dc(v)])

    j = [["J001", "0"]] + J + [["J900", "TERMO DE ENCERRAMENTO", g("num_ord"), g("nat_livr"), nome, "#TOTAL", dma(L.dt_ini), dma(L.dt_fin)]]
    for x in L.sig:
        c = txt(x, "cod_assin").zfill(3)
        j.append(["J930", txt(x, "nome"), so_doc(x.get("cpf_cnpj"), 14 if c == "001" else 11),
                  txt(x, "qualificacao") or QUALIF.get(c, ""), c, txt(x, "crc"), txt(x, "email"),
                  so_doc(x.get("fone"), 1), txt(x, "uf_crc").upper(), txt(x, "certidao_crc"),
                  dma(para_data(x.get("validade_certidao"), "signatarios, validade_certidao", False)),
                  "S" if txt(x, "responsavel")[:1].upper() == "S" else "N"])
    b0.append(["0990", str(len(b0) + 1)]); i_.append(["I990", str(len(i_) + 1)]); j.append(["J990", str(len(j) + 1)])
    regs = b0 + i_ + j
    cont = collections.OrderedDict()
    for r in regs:
        cont[r[0]] = cont.get(r[0], 0) + 1
    tipos = list(cont) + ["9001", "9900", "9990", "9999"]
    cont.update({"9001": 1, "9900": len(tipos), "9990": 1, "9999": 1})
    total = len(regs) + len(tipos) + 3
    b9 = [["9001", "0"]] + [["9900", t, str(cont[t])] for t in tipos] + [["9990", str(len(tipos) + 3)], ["9999", str(total)]]
    for r in regs:
        if r[0] in ("I030", "J900"):
            r[r.index("#TOTAL")] = str(total)
    return regs + b9


def salvar(regs, caminho):
    with open(caminho, "wb") as f:
        for r in regs:
            f.write(("|" + "|".join(r) + "|\r\n").encode("latin-1"))
