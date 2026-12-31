"""Conferência das regras de item e da estrutura da EFD. NÃO substitui o PVA."""
import collections
import re

from arquivo import FILHOS_0200, ITEM, ONDE, TIPOS, UNIDADE, VERSAO_ANO, data, k, num

# UF em que a obrigatoriedade do 0221 foi confirmada na norma ou em página da própria SEFAZ.
UF_0221 = {"AM": "Resolução GSEFAZ 16/2014, art. 11-B", "MS": "Resolução SEFAZ/MS 3.353/2023"}
GENERICAS = re.compile(r"^(diversos?|divers[ao]s? (entradas|saidas|mercadorias|produtos)|mercadorias?( para revenda)?|produtos?|outros|generico|item|teste)$", re.I)


def validar(e, exigir_0221=None):
    """-> lista de dict(sev, reg, regra, msg, cod)"""
    out = []
    add = lambda sev, reg, regra, msg, cod="": out.append(dict(sev=sev, reg=reg, regra=regra, msg=msg, cod=cod))
    itens, usos = e.itens(), e.usos()
    esperado = VERSAO_ANO.get(e.fin.year)
    if esperado is None:
        add("AVISO", "0000", "LEIAUTE_DESCONHECIDO", f"período de {e.fin.year}: esta skill conhece os leiautes de 2023 a 2027")
    elif e.versao != esperado:
        add("ERRO", "0000", "COD_VER", f"leiaute {e.versao} no arquivo; {e.fin.year} usa o {esperado}")
    if e.versao == "021" and any(r[0] == "C180" for r in e.regs):
        add("AVISO", "C180", "CAMPO_NOVO_021", "o leiaute 021 incluiu COD_PROD no C180, que esta skill não confere")

    # 0190
    un = collections.Counter(k(r[1]) for r in e.regs if r[0] == "0190")
    usadas = {k(r[UNIDADE[r[0]] - 1]) for r in e.regs if r[0] in UNIDADE and len(r) >= UNIDADE[r[0]] and r[UNIDADE[r[0]] - 1].strip()}
    for u, n in un.items():
        if n > 1:
            add("ERRO", "0190", "UNIDADE_DUPLICADA", f"unidade {u} aparece {n} vezes")
        if u not in usadas:
            add("ERRO", "0190", "UNIDADE_SEM_USO", f"unidade {u} não é usada em nenhum registro")
    for u in sorted(usadas - set(un)):
        add("ERRO", "0190", "UNIDADE_SEM_0190", f"unidade {u} é usada e não está no 0190")

    # 0200
    dup = collections.Counter(k(r[1]) for r in e.regs if r[0] == "0200")
    for c, n in dup.items():
        if n > 1:
            add("ERRO", "0200", "CODIGO_DUPLICADO", f"item {c} cadastrado {n} vezes", c)
    for c, u in usos.items():
        if c not in itens:
            add("ERRO", "0200", "ITEM_SEM_0200", f"item {c} é usado em {onde(u)} e não está no 0200", c)
    for c, it in itens.items():
        r = it["reg"] + [""] * 13; tem = {f[0] for f in it["filhos"]}
        if not usos.get(c) and not tem & {"0205", "0220", "0221"}:
            add("ERRO", "0200", "ITEM_SEM_USO", f"item {c} não é usado em nenhum registro", c)
        if r[4].strip():
            add("ERRO", "0200", "COD_ANT_ITEM", f"item {c}: o código anterior vai no 0205, não no campo 05 do 0200", c)
        if r[6] not in TIPOS:
            add("ERRO", "0200", "TIPO_ITEM", f"item {c}: tipo {r[6]!r} inválido", c)
        if not r[2].strip():
            add("ERRO", "0200", "DESCRICAO", f"item {c} sem descrição", c)
        elif GENERICAS.match(r[2].strip()) and r[6] not in ("07", "08"):
            add("ERRO", "0200", "DESCRICAO_GENERICA", f"item {c}: descrição genérica ({r[2]})", c)
        filhos(e, it, r, itens, un, add)

    # unidade do documento x unidade de estoque
    for r in e.regs:
        if r[0] in ("C170", "H010") and len(r) >= UNIDADE[r[0]]:
            it = itens.get(k(r[ITEM[r[0]][0] - 1])); u = k(r[UNIDADE[r[0]] - 1])
            if it and u and u != k(it["reg"][5]) and it["reg"][6] != "07" and not any(f[0] == "0220" and k(f[1]) == u for f in it["filhos"]):
                add("ERRO", "0220", "FALTA_CONVERSAO", f"item {it['cod']}: usado em {u}, estoque em {it['reg'][5]}, sem fator no 0220", k(it["cod"]))
    out[:] = [dict(t) for t in dict.fromkeys(tuple(x.items()) for x in out)]

    # repetições
    ch, chv = None, set()
    for r in e.regs:
        if r[0] == "C100":
            ch = r; chv = set()
            if len(r) > 4 and r[4] == "55" and r[2] == "0":
                pass
        elif r[0] == "C170":
            if r[1] in chv:
                add("ERRO", "C170", "NUM_ITEM_REPETIDO", f"nota {ch[7]}: item nº {r[1]} repetido")
            chv.add(r[1])
    rep = collections.Counter((r[0], r[1], k(r[2]), *r[4:6]) for r in e.regs if r[0] == "K200")
    h5 = None; hr = collections.Counter()
    for r in e.regs:
        if r[0] == "H005":
            h5 = tuple(r[1:4:2])
        elif r[0] == "H010":
            hr[("H010", h5, k(r[1]), *r[6:9])] += 1
    for chave, n in (rep + hr).items():
        if n > 1:
            add("ERRO", chave[0], "ITEM_REPETIDO", f"item {chave[2]} aparece {n} vezes no mesmo {'estoque' if chave[0] == 'K200' else 'inventário'}", chave[2])
    for r in e.regs:
        if r[0] == "K220" and len(r) > 3 and k(r[2]) == k(r[3]):
            add("ERRO", "K220", "ORIGEM_IGUAL_DESTINO", f"item {r[2]}: origem e destino iguais na movimentação interna", k(r[2]))

    # 0221
    rev = [it for it in itens.values() if it["reg"][6] == "00" and not any(f[0] == "0221" for f in it["filhos"])]
    if rev and e.fin.year >= 2024:
        obrig = exigir_0221 if exigir_0221 is not None else e.uf in UF_0221
        ex = ", ".join(i["cod"] for i in rev[:6]) + ("..." if len(rev) > 6 else "")
        if obrig:
            add("ERRO", "0221", "FALTA_0221", f"{len(rev)} item(ns) de revenda sem 0221, exigido em {e.uf} ({UF_0221.get(e.uf, 'informado pelo usuário')}): {ex}")
        else:
            add("REVISAR", "0221", "FALTA_0221", f"{len(rev)} item(ns) de revenda sem 0221. Conferir na SEFAZ/{e.uf} se é exigido: {ex}")
    contadores(e, add)
    return out


def filhos(e, it, r, itens, un, add):
    c = k(it["cod"]); vistos = collections.Counter(); per = []
    for f in it["filhos"]:
        if f[0] == "0220":
            vistos["0220", k(f[1])] += 1
            if not num(f[2]):
                add("ERRO", "0220", "FATOR", f"item {c}: fator de conversão {f[2]!r} deve ser maior que zero", c)
        elif f[0] == "0221":
            f = f + [""] * 3; a = k(f[1]); q = num(f[2]); vistos["0221", a] += 1
            if r[6] != "00":
                add("ERRO", "0221", "TIPO_ITEM", f"item {c}: 0221 só vale para revenda (tipo 00), e ele é {r[6]}", c)
            alvo = itens.get(a)
            if not alvo:
                add("ERRO", "0221", "ATOMICO_SEM_0200", f"item {c}: menor unidade {f[1]} não está no 0200", c)
            elif alvo["reg"][6] != "00" or [k(x[1]) for x in alvo["filhos"] if x[0] == "0221"] != [a]:
                add("ERRO", "0221", "ATOMICO_INVALIDO", f"item {c}: a menor unidade {f[1]} precisa ser de revenda e ter um único 0221 apontando para ela mesma", c)
            if q is None or q < 1 or (a == c and q != 1):
                add("ERRO", "0221", "QTD_CONTIDA", f"item {c}: quantidade {f[2]!r} inválida{' (para ele mesmo deve ser 1)' if a == c else ''}", c)
        elif f[0] == "0205":
            f = f + [""] * 5; a, b = data(f[2]), data(f[3]); campo = 2 if f[1].strip() else 5
            if bool(f[1].strip()) == bool(f[4].strip()):
                add("ERRO", "0205", "CAMPOS_EXCLUDENTES", f"item {c}: informar a descrição anterior OU o código anterior, um registro para cada", c)
            if not a or not b or a > b:
                add("ERRO", "0205", "PERIODO", f"item {c}: datas da alteração inválidas", c)
            else:
                if b >= e.fin:
                    add("ERRO", "0205", "PERIODO", f"item {c}: o fim do uso anterior ({b:%d/%m/%Y}) deve ser antes do fim do arquivo", c)
                if any(p == campo and a <= y and x <= b for p, x, y in per):
                    add("ERRO", "0205", "PERIODO_SOBREPOSTO", f"item {c}: períodos sobrepostos no 0205", c)
                per.append((campo, a, b))
            if k(f[4]) == c:
                add("ERRO", "0205", "CODIGO_IGUAL", f"item {c}: código anterior igual ao atual", c)
    for (reg, x), n in vistos.items():
        if n > 1:
            add("ERRO", reg, "FILHO_DUPLICADO", f"item {c}: {reg} repetido para {x}", c)


def contadores(e, add):
    bl = collections.Counter(r[0][0] for r in e.regs); cont = collections.Counter(r[0] for r in e.regs); dec = {}
    for r in e.regs:
        if r[0] == "9999" and r[1] != str(len(e.regs)):
            add("ERRO", "9999", "TOTAL_LINHAS", f"declara {r[1]} linhas; existem {len(e.regs)}")
        elif re.fullmatch(r"[0-9A-Z]990", r[0]) and r[1] != str(bl[r[0][0]]):
            add("ERRO", r[0], "TOTAL_BLOCO", f"declara {r[1]} linhas; existem {bl[r[0][0]]}")
        elif r[0] == "9900":
            dec[r[1]] = r[2]
    for t, n in cont.items():
        if dec.get(t) != str(n):
            add("ERRO", "9900", "TOTAL_REGISTRO", f"{t}: declara {dec.get(t, 'nada')}, existem {n}")
    for a in ("9999", "9990", "0990"):
        if not cont[a]:
            add("ERRO", a, "ESTRUTURA", f"falta o registro {a}")


def onde(cont):
    return ", ".join(f"{ONDE.get(r, r)} ({n})" for r, n in cont.most_common(4))


def imprimir(lst, limite=8):
    g = collections.OrderedDict()
    for s in ("ERRO", "AVISO", "REVISAR"):
        for x in lst:
            if x["sev"] == s:
                g.setdefault((s, x["reg"], x["regra"]), []).append(x["msg"])
    for (s, r, t), m in g.items():
        print(f"\n[{s}] {r} {t}: {len(m)}")
        for x in m[:limite]:
            print("   " + x)
        if len(m) > limite:
            print(f"   ... e mais {len(m) - limite}")
    n = collections.Counter(x["sev"] for x in lst)
    print(f"\nRESULTADO: {n['ERRO']} erro(s), {n['AVISO']} aviso(s), {n['REVISAR']} a revisar")
    if not n["ERRO"]:
        print("Sem erros nas regras de item conferidas aqui. Falta validar no PVA, que é quem decide.")
    return n["ERRO"]
