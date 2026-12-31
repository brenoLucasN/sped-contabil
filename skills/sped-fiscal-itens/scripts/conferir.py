"""Cruza EFD, XML e cadastro e aponta códigos de item divergentes, com sugestão e motivo."""
import collections
import difflib
import re

from arquivo import UNIDADE, k, num
from notas import norma
from validar import onde, validar

TROCAR, MUDOU, EMBALAGEM, UNID, DIFERENTES, SISTEMA = (
    "Trocar o código", "O código mudou (0205)", "É embalagem ou kit (0221)", "Só muda a unidade (0220)", "São produtos diferentes", "Corrigir só no sistema")
ACOES = [TROCAR, MUDOU, EMBALAGEM, UNID, DIFERENTES, SISTEMA]
PACOTE = re.compile(r"\b(?:cx|caixa|fd|fardo|pct|pack|pacote|dz|display|c/|com)\s*\.?\s*(?:c/|com)?\s*(\d{1,4})\b|\b(\d{1,3})\s*x\s*\d+\s*(?:ml|g|kg|l|un)\b|\bc/\s*(\d{1,4})\b", re.I)


def so(c):
    """Código sem zeros à esquerda e sem pontuação."""
    return re.sub(r"[^A-Z0-9]", "", k(c)).lstrip("0")


def parecido(a, b):
    a, b = norma(a), norma(b)
    if not a or not b:
        return 0
    ta, tb = set(a.split()), set(b.split())
    return max(difflib.SequenceMatcher(None, a, b).ratio(), len(ta & tb) / len(ta | tb))


def pacote(desc):
    m = PACOTE.search(desc or "")
    n = int(next(x for x in m.groups() if x)) if m else 0
    return n if n > 1 else 0


class Conferencia:
    def __init__(self, efd, notas, cad, cnpj):
        self.efd, self.notas, self.cad, self.cnpj = efd, notas, cad, cnpj
        self.achados, self.atomicos, self.fornec = [], [], []
        self.itens = efd.itens() if efd else {}
        self.usos = efd.usos() if efd else {}
        # cadastro é a referência; sem ele, vale o 0200
        self.bons = {}
        for it in self.itens.values():
            r = it["reg"] + [""] * 13
            self.bons[k(it["cod"])] = dict(cod=it["cod"], desc=r[2], gtin=r[3], un=r[5], tipo=r[6], ncm=r[7])
        if cad:
            de = self.bons; self.bons = {}
            for c in cad:
                v = de.get(k(c["cod"]), {})
                self.bons.setdefault(k(c["cod"]), {x: c.get(x) or v.get(x, "") for x in ("cod", "desc", "gtin", "un", "tipo", "ncm")})
        self.indexar(); self.ler_notas()
        self.fora(); self.duplicados(); self.mesmo_codigo(); self.unidades(); self.fornecedores(); self.revenda()
        self.regras = validar(efd) if efd else []

    def indexar(self):
        self.p_gtin, self.p_so, self.p_ncm = (collections.defaultdict(list) for _ in range(3))
        for c in self.bons.values():
            if c["gtin"]:
                self.p_gtin[c["gtin"].lstrip("0")].append(c)
            self.p_so[so(c["cod"])].append(c)
            self.p_ncm[c["ncm"][:8]].append(c)

    def ler_notas(self):
        """vend: códigos nas notas emitidas pela empresa. comp: itens de fornecedor, com o código usado na EFD."""
        self.vend, self.comp, self.alheias = {}, [], 0
        c170, ch = {}, None
        for r in (self.efd.regs if self.efd else []):
            if r[0] == "C100":
                ch = r[8] if len(r) > 8 else ""
            elif r[0] == "C170" and ch:
                c170[ch, (r[1] or "0").lstrip("0")] = r
        for n in self.notas:
            if n["emit"] == self.cnpj:
                for i in n["itens"]:
                    v = self.vend.setdefault(k(i["cod"]), dict(cod=i["cod"], descs=collections.Counter(), ncm=i["ncm"], gtin="", gtin_trib="", un=collections.Counter(), razao=set(), datas=[], notas=[]))
                    v["descs"][i["desc"]] += 1; v["un"][i["un"].upper()] += 1; v["notas"].append(n["numero"])
                    v["gtin"] = v["gtin"] or i["gtin"]; v["gtin_trib"] = v["gtin_trib"] or i["gtin_trib"]
                    if n["data"]:
                        v["datas"].append(n["data"])
                    if i["q"] and i["q_trib"] / i["q"] > 1.0001:
                        v["razao"].add(round(i["q_trib"] / i["q"], 6))
            elif n["dest"] == self.cnpj:
                for i in n["itens"]:
                    r = c170.get((n["chave"], i["n"].lstrip("0")))
                    self.comp.append(dict(i, forn=n["emit"], forn_nome=n["emit_nome"], nota=n["numero"], data=n["data"], usado=r[2] if r else ""))
            else:
                self.alheias += 1

    def add(self, sev, tipo, cod, desc, local, alvo=None, conf="", motivo="", acao="", qtd="", ini=None, fim=None):
        self.achados.append(dict(sev=sev, tipo=tipo, cod=cod, desc=desc, local=local, alvo=alvo["cod"] if alvo else "", alvo_desc=alvo["desc"] if alvo else "",
                                 conf=conf, motivo=motivo, acao=acao, qtd=qtd, ini=ini, fim=fim))

    def casar(self, cod, desc, ncm, gtin, gtin_trib="", razao=()):
        """-> (item do cadastro, confiança, motivo, quantidade se for embalagem)"""
        me = k(cod)
        def um(lst):
            u = {k(c["cod"]): c for c in lst if k(c["cod"]) != me}
            return next(iter(u.values())) if len(u) == 1 else None
        q = next(iter(razao)) if len(razao) == 1 else 0
        c = um(self.p_gtin.get(gtin.lstrip("0"), [])) if gtin else None
        if c:
            return c, "Alta", f"mesmo código de barras ({gtin})", 0
        c = um(self.p_gtin.get(gtin_trib.lstrip("0"), [])) if gtin_trib else None
        if c:
            n = q or pacote(desc)
            return c, "Alta" if n else "Média", f"a unidade dentro da embalagem tem o código de barras desse item ({gtin_trib})", n or "?"
        c = um(self.p_so.get(so(cod), [])) if so(cod) else None
        if c and (parecido(desc, c["desc"]) >= .5 or not desc):
            return c, "Alta" if parecido(desc, c["desc"]) >= .75 else "Média", "mesmo código, só muda zero à esquerda ou pontuação", 0
        cand = sorted(((parecido(desc, c["desc"]), c["cod"], c) for c in (self.p_ncm.get(ncm[:8], []) if ncm else self.bons.values()) if k(c["cod"]) != me), key=lambda x: (-x[0], x[1]))[:2] if desc else []
        if cand and cand[0][0] >= .7 and (len(cand) == 1 or cand[0][0] - cand[1][0] >= .1):
            n = pacote(desc) if not pacote(cand[0][2]["desc"]) else 0
            return cand[0][2], "Média" if cand[0][0] >= .88 else "Baixa", f"descrição parecida ({cand[0][0]:.0%}){' e mesmo NCM' if ncm else ''}", n
        return None, "", "", 0

    def fora(self):
        """Códigos usados que não existem no cadastro."""
        cods = {c for c in self.vend if c not in self.bons} | {c for c in self.usos if c not in self.bons}
        if self.cad:
            cods |= {c for c in self.itens if c not in self.bons}
        # já explicados na própria EFD: embalagem com 0221, ou código antigo no 0205
        ok = {c for c, it in self.itens.items() if any(f[0] == "0221" for f in it["filhos"])}
        ok |= {k(f[4]) for it in self.itens.values() for f in it["filhos"] if f[0] == "0205" and len(f) > 4 and f[4].strip()}
        self.explicados = sorted(cods & ok); cods -= ok; self.so_vendidos = 0
        de_forn = {}
        for i in self.comp:
            if i["usado"] and k(i["usado"]) == k(i["cod"]):
                de_forn.setdefault(k(i["cod"]), i)
        ref = "cadastro" if self.cad else "0200"
        for c in sorted(cods):
            v, f, it = self.vend.get(c), de_forn.get(c), self.itens.get(c)
            if v:
                desc, ncm, g, gt, rz = v["descs"].most_common(1)[0][0], v["ncm"], v["gtin"], v["gtin_trib"], v["razao"]; cod = v["cod"]
            elif f:
                desc, ncm, g, gt, rz, cod = f["desc"], f["ncm"], f["gtin"], f["gtin_trib"], (), f["cod"]
            else:
                r = (it["reg"] if it else ["", c]) + [""] * 13
                desc, ncm, g, gt, rz, cod = r[2], r[7], r[3], "", (), r[1]
            locais = ([f"notas emitidas: {resumo(v['notas'])}"] if v else []) + ([f"EFD: {onde(self.usos[c])}"] if self.usos.get(c) else ["EFD: só no 0200"] if it else [])
            alvo, conf, mot, n = self.casar(cod, desc, ncm, g, gt, rz)
            if not self.cad and v and not alvo and not self.usos.get(c):
                self.so_vendidos += 1           # normal: a nota própria não leva o item para a EFD
                continue
            sev = "ERRO" if self.efd and self.usos.get(c) and not it else "DECIDIR"
            if f and not v:
                self.add(sev, "Código do fornecedor na EFD", cod, desc, "; ".join(locais) + f"; fornecedor {f['forn_nome']}", alvo, conf,
                         (mot + ". " if mot else "") + "A entrada foi escriturada com o código do fornecedor", TROCAR)
                continue
            acao, ini, fim = "", None, None
            if n:
                acao = EMBALAGEM
            elif alvo and v:
                d2 = (self.vend.get(k(alvo["cod"])) or {}).get("datas")
                if v["datas"] and d2 and max(v["datas"]) < min(d2):
                    acao, ini, fim = MUDOU, min(v["datas"]), max(v["datas"])
                    mot += f". O antigo parou em {fim:%d/%m/%Y} e o novo começou em {min(d2):%d/%m/%Y}"
                else:
                    acao = SISTEMA; mot += ". A nota já emitida não muda; o sistema precisa passar a usar um código só"
            elif alvo:
                acao = TROCAR
            elif v or it:
                mot = "nenhum item parecido foi encontrado"
            self.add(sev, f"Código fora do {ref}", cod, desc, "; ".join(locais), alvo, conf, mot, acao, "" if n in (0, "?") else n, ini, fim)

    def duplicados(self):
        """O mesmo produto cadastrado com dois códigos."""
        vistos = set()
        def par(a, b, conf, mot):
            ch = frozenset((k(a["cod"]), k(b["cod"])))
            if len(ch) == 2 and ch not in vistos:
                vistos.add(ch)
                usa = lambda c: bool(self.usos.get(k(c["cod"]))) + (k(c["cod"]) in self.vend)
                x, y = (a, b) if usa(a) <= usa(b) else (b, a)
                n = pacote(x["desc"]) if not pacote(y["desc"]) else 0
                self.add("DECIDIR", "Mesmo produto com dois códigos", x["cod"], x["desc"], "cadastro", y, conf, mot, EMBALAGEM if n else "", n or "")
        for g, l in self.p_gtin.items():
            for b in l[1:]:
                par(l[0], b, "Alta", f"mesmo código de barras ({g})")
        for s, l in self.p_so.items():
            for b in l[1:]:
                if s and parecido(l[0]["desc"], b["desc"]) >= .5:
                    par(l[0], b, "Alta", "códigos iguais, só muda zero à esquerda ou pontuação")
        d = collections.defaultdict(list)
        for c in self.bons.values():
            if norma(c["desc"]):
                d[norma(c["desc"]), c["ncm"]].append(c)
        for l in d.values():
            for b in l[1:]:
                par(l[0], b, "Média", "mesma descrição e mesmo NCM")

    def mesmo_codigo(self):
        """O mesmo código em produtos diferentes: a nota diz uma coisa e o cadastro, outra."""
        for c, v in sorted(self.vend.items()):
            b = self.bons.get(c)
            if not b:
                continue
            desc = v["descs"].most_common(1)[0][0]; p = parecido(desc, b["desc"])
            if v["gtin"] and b["gtin"] and v["gtin"].lstrip("0") != b["gtin"].lstrip("0") and v["gtin_trib"].lstrip("0") != b["gtin"].lstrip("0") and p < .6 or \
                    p < .35 or (v["ncm"] and b["ncm"] and v["ncm"] != b["ncm"] and p < .6):
                self.add("DECIDIR", "Mesmo código em produtos diferentes", v["cod"], desc, f"notas emitidas: {resumo(v['notas'])}", b, "Média" if p < .35 or v["ncm"] != b["ncm"] else "Baixa",
                         f"na nota é outra coisa (NCM {v['ncm']}; no cadastro {b['ncm'] or 'sem NCM'}). Um código não pode ser reaproveitado", SISTEMA)

    def unidades(self):
        """Vendido em uma unidade e controlado em outra, sem fator de conversão."""
        for c, v in sorted(self.vend.items()):
            b, it = self.bons.get(c), self.itens.get(c)
            if not b or not b["un"]:
                continue
            tem = {k(f[1]) for f in it["filhos"] if f[0] == "0220"} if it else set()
            for u in v["un"]:
                if u and k(u) != k(b["un"]) and k(u) not in tem:
                    q = next(iter(v["razao"])) if len(v["razao"]) == 1 else ""
                    self.add("DECIDIR", "Unidade diferente, sem conversão", v["cod"], b["desc"], f"vendido em {u}, estoque em {b['un']}; notas: {resumo(v['notas'])}", b, "Alta", f"falta dizer quantos {b['un']} há em 1 {u}", UNID, q)
        vistos = {(k(a["cod"]), a["acao"]) for a in self.achados}; razao = collections.defaultdict(set)
        for i in self.comp:                     # a nota do fornecedor costuma trazer a unidade tributável
            if i["usado"] and i["q"] and i["q_trib"] / i["q"] > 1.0001:
                razao[k(i["usado"]), k(i["un"])].add(round(i["q_trib"] / i["q"], 6))
        for r in (self.efd.regs if self.efd else []):
            if r[0] in ("C170", "H010"):
                p = 3 if r[0] == "C170" else 2; c = k(r[p - 1]); it = self.itens.get(c); u = r[UNIDADE[r[0]] - 1]
                if it and it["reg"][6] != "07" and u and k(u) != k(it["reg"][5]) and (c, UNID) not in vistos and not any(f[0] == "0220" and k(f[1]) == k(u) for f in it["filhos"]):
                    vistos.add((c, UNID)); rz = razao[c, k(u)]
                    self.add("ERRO", "Unidade diferente, sem conversão", it["cod"], it["reg"][2], f"EFD ({r[0]}) em {u}, estoque em {it['reg'][5]}", dict(cod=it["cod"], desc=it["reg"][2]), "Alta", f"falta dizer quantos {it['reg'][5]} há em 1 {u}" + (f". Pela nota do fornecedor, seriam {next(iter(rz)):g}" if len(rz) == 1 else ""), UNID, next(iter(rz)) if len(rz) == 1 else "")

    def fornecedores(self):
        """De-para fornecedor -> código próprio, e códigos do fornecedor lançados em dois itens."""
        d = collections.defaultdict(collections.Counter); inf = {}
        for i in self.comp:
            ch = (i["forn"], k(i["cod"])); inf.setdefault(ch, i)
            if i["usado"]:
                d[ch][i["usado"]] += 1
        for ch, i in inf.items():
            us = d.get(ch, {}); sug = ""
            if not us:
                a, conf, mot, _ = self.casar("", i["desc"], i["ncm"], i["gtin"], i["gtin_trib"]); sug = f"{a['cod']} ({conf}: {mot})" if a else ""
            self.fornec.append(dict(forn=i["forn"], nome=i["forn_nome"], cod=i["cod"], desc=i["desc"], usado=", ".join(us), sug=sug))
            if len({k(u) for u in us}) > 1:
                self.add("DECIDIR", "Item do fornecedor lançado em dois códigos", ", ".join(us), i["desc"], f"fornecedor {i['forn_nome']}, código {i['cod']}", None, "", "o mesmo produto do fornecedor entrou com códigos diferentes", "")

    def revenda(self):
        """Itens de revenda sem 0221, com sinal de embalagem quando houver."""
        fam = [c for c in self.bons.values() if not pacote(c["desc"])]
        for it in self.itens.values():
            r = it["reg"] + [""] * 13
            if r[6] != "00" or any(f[0] == "0221" for f in it["filhos"]) or any(k(a["cod"]) == k(it["cod"]) and a["acao"] in (EMBALAGEM, TROCAR) for a in self.achados):
                continue
            v = self.vend.get(k(it["cod"])); n = pacote(r[2]) or (next(iter(v["razao"])) if v and len(v["razao"]) == 1 and v["gtin_trib"] != v["gtin"] else 0)
            if n:
                base = PACOTE.sub(" ", r[2])
                c = sorted(((parecido(base, c["desc"]), c["cod"], c) for c in fam if k(c["cod"]) != k(it["cod"]) and c["ncm"] == r[7]), key=lambda x: (-x[0], x[1]))[:1]
                a = c[0][2] if c and c[0][0] >= .5 else None
                self.atomicos.append(dict(cod=it["cod"], desc=r[2], alvo=a["cod"] if a else "", alvo_desc=a["desc"] if a else "", qtd=n, sinal="Parece embalagem: confira a menor unidade e a quantidade"))
            else:
                self.atomicos.append(dict(cod=it["cod"], desc=r[2], alvo=it["cod"], alvo_desc=r[2], qtd=1, sinal="Parece ser a própria menor unidade"))


def resumo(l):
    l = list(dict.fromkeys(l))
    return ", ".join(l[:4]) + (f" e mais {len(l) - 4}" if len(l) > 4 else "")
