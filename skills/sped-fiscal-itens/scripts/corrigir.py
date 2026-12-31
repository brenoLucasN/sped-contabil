"""Aplica na EFD só o que foi decidido na planilha. O que não dá para aplicar com segurança fica de fora, com o motivo."""
import datetime as dt
import re

from arquivo import FILHOS_0200, ITEM, TIPOS, Erro, data, dma, fmt, k, limpo, num
from conferir import ACOES, DIFERENTES, EMBALAGEM, MUDOU, SISTEMA, TROCAR, UNID
from validar import validar

NOMES_UN = {"UN": "UNIDADE", "CX": "CAIXA", "KG": "QUILOGRAMA", "LT": "LITRO", "L": "LITRO", "MT": "METRO", "M": "METRO", "PC": "PECA", "PCT": "PACOTE", "FD": "FARDO", "DZ": "DUZIA", "SC": "SACO", "G": "GRAMA", "ML": "MILILITRO", "PAR": "PAR", "M2": "METRO QUADRADO", "M3": "METRO CUBICO", "TON": "TONELADA"}


class Recusa(Exception):
    pass


class Corretor:
    def __init__(self, efd, plan):
        self.e = efd; self.plan = plan; self.log = []; self.feito = []; self.nao = []; self.sistema = []; self.pend = 0
        self.ref = {k(str(x["cod"])): x for x in plan["ite"]}

    # ---------------------------------------------------------- bloco 0
    def pos(self, limite):
        return max(i for i, r in enumerate(self.e.regs) if r[0][0] == "0" and r[0] <= limite and r[0] != "0990") + 1

    def un0190(self, u):
        if not u:
            raise Recusa("falta a unidade")
        if not any(r[0] == "0190" and k(r[1]) == k(u) for r in self.e.regs):
            self.e.regs.insert(self.pos("0190"), ["0190", u, NOMES_UN.get(k(u), f"UNIDADE {u}")]); self.anota("0190", "inclusão", "", u, "unidade usada por item incluído")

    def criar(self, cod, d, tipo=None):
        """Inclui um 0200. d: desc, un, ncm, gtin."""
        tipo = tipo or str(d.get("tipo") or "")[:2]
        if tipo not in TIPOS:
            raise Recusa(f"para cadastrar {cod} no 0200 falta o tipo do item")
        desc = limpo(d.get("desc"))
        if not desc:
            raise Recusa(f"para cadastrar {cod} no 0200 falta a descrição")
        un = limpo(d.get("un")).upper(); ncm = re.sub(r"\D", "", str(d.get("ncm") or ""))
        self.un0190(un)
        r = ["0200", limpo(cod), desc, str(d.get("gtin") or ""), "", un, tipo, ncm if tipo not in ("09",) else "", "", ncm[:2], "", "", ""]
        self.e.regs.insert(self.pos("0221"), r); self.anota("0200", "inclusão", "", cod, "item cadastrado")
        return r

    def garantir(self, cod, tipo=None):
        it = self.e.itens().get(k(cod))
        if it:
            return it
        d = self.ref.get(k(cod))
        if not d:
            raise Recusa(f"o código {cod} não existe no cadastro nem no 0200")
        self.criar(d["cod"], d, tipo)
        return self.e.itens()[k(cod)]

    def filho(self, cod, novo):
        """Insere filho do 0200 respeitando a ordem 0205, 0206, 0210, 0220, 0221."""
        it = self.e.itens()[k(cod)]; i = it["i"] + 1
        while i < len(self.e.regs) and self.e.regs[i][0] in FILHOS_0200 and self.e.regs[i][0] <= novo[0]:
            i += 1
        self.e.regs.insert(i, novo); self.anota(novo[0], "inclusão", "", "|".join(novo[1:]), f"filho do item {cod}")

    def anota(self, reg, campo, de, para, motivo):
        self.log.append((reg, campo, de, para, motivo))

    # ---------------------------------------------------------- ações
    def unidade(self, d):
        c, u, q = str(d["certo"] or d["cod"]), limpo(d["un"]).upper(), numero(d["qtd"])
        if not q:
            raise Recusa("falta o fator de conversão")
        it = self.garantir(c)
        if k(it["reg"][5]) == k(u):
            raise Recusa(f"a unidade {u} já é a de estoque")
        for f in it["filhos"]:
            if f[0] == "0220" and k(f[1]) == k(u):
                if abs((num(f[2]) or 0) - q) < 1e-9:
                    raise Recusa("essa conversão já existe")
                raise Recusa(f"já existe um 0220 de {u} com outro fator ({f[2]}); o fator não pode mudar para a mesma unidade")
        self.un0190(u); self.filho(c, ["0220", u, fmt(q), ""])
        return f"1 {u} = {fmt(q)} {it['reg'][5]}"

    def atomico(self, cod):
        """Garante que cod é uma menor unidade válida."""
        it = self.garantir(cod)
        if it["reg"][6] != "00":
            raise Recusa(f"{cod} é do tipo {it['reg'][6]}: o 0221 só vale para mercadoria de revenda (00)")
        a = [k(f[1]) for f in it["filhos"] if f[0] == "0221"]
        if a and a != [k(cod)]:
            raise Recusa(f"{cod} já aponta para outro item no 0221, então não é a menor unidade")
        if not a:
            self.filho(cod, ["0221", it["cod"], "1"])
        return it["cod"]

    def embalagem(self, d):
        if self.e.fin.year < 2023:
            raise Recusa("o 0221 só existe a partir de 2023")
        c, b, q = str(d["cod"]), str(d["certo"] or d.get("alvo") or ""), numero(d["qtd"])
        if not b or not q or q < 1:
            raise Recusa("informe o item de dentro e a quantidade (1 ou mais)")
        if k(b) == k(c):
            if q != 1:
                raise Recusa("para o próprio item a quantidade é 1")
            self.atomico(c); return "é a própria menor unidade"
        b = self.atomico(b); it = self.e.itens().get(k(c))
        if not it:
            self.criar(c, {**d, "tipo": "00"}, "00"); it = self.e.itens()[k(c)]
        if it["reg"][6] != "00":
            raise Recusa(f"{c} é do tipo {it['reg'][6]}: o 0221 só vale para revenda (00)")
        if any(f[0] == "0221" and k(f[1]) in (k(b), k(c)) for f in it["filhos"]):
            raise Recusa("já existe um 0221 para esse par")
        self.filho(c, ["0221", b, fmt(q)])
        return f"1 {c} contém {fmt(q)} de {b}"

    def trocar(self, d):
        a, b = str(d["cod"]), str(d["certo"] or "")
        if not b or k(a) == k(b):
            raise Recusa("falta o código certo")
        its = self.e.itens(); A, B = its.get(k(a)), its.get(k(b)); usos = self.e.usos().get(k(a), {})
        if not B and k(b) not in self.ref:
            raise Recusa(f"o código {b} não existe no cadastro nem no 0200")
        if A and not B:                          # basta renomear o cadastro
            novo = self.ref.get(k(b), {}).get("cod") or b
            self.anota("0200", "COD_ITEM", A["reg"][1], novo, "troca de código"); A["reg"][1] = str(novo)
        else:
            B = B or self.garantir(b)
            if A:
                if k(A["reg"][5]) != k(B["reg"][5]) and set(usos) - {"C170", "C197", "0221"}:
                    raise Recusa(f"{a} é controlado em {A['reg'][5]} e {b} em {B['reg'][5]}: as quantidades não podem ser juntadas sem conversão")
                self.juntar_filhos(A, B)
        alvo = self.e.itens()[k(b)]["cod"]; n = 0
        for r in self.e.regs:
            for p in ITEM.get(r[0], ()):
                if r[0] != "0200" and len(r) >= p and k(r[p - 1]) == k(a):
                    self.anota(r[0], f"campo {p:02d}", r[p - 1], alvo, "troca de código"); r[p - 1] = alvo; n += 1
        self.somar()
        if not n and not A:
            raise Recusa("esse código não aparece na EFD, só nas notas: use outra decisão")
        return f"{n} registro(s) passaram a usar {alvo}"

    def juntar_filhos(self, A, B):
        regs = self.e.regs; ids = {id(f) for f in A["filhos"]} | {id(A["reg"])}
        mesma = k(A["reg"][5]) == k(B["reg"][5]); mover = []
        for f in A["filhos"]:
            igual = [g for g in B["filhos"] if g[0] == f[0] and (f[0] != "0220" or k(g[1]) == k(f[1]))]
            if f[0] == "0205":
                mover.append(f)
            elif f[0] == "0220":
                if not mesma:
                    continue
                if igual and num(igual[0][2]) != num(f[2]):
                    raise Recusa(f"os dois códigos convertem {f[1]} com fatores diferentes")
                if not igual:
                    mover.append(f)
        self.e.regs = [r for r in regs if id(r) not in ids]
        self.anota("0200", "exclusão", A["cod"], "", f"unificado com {B['cod']}")
        for f in mover:
            self.filho(B["cod"], f)

    def mudou(self, d):
        a, b = str(d["cod"]), str(d["certo"] or ""); i, f = dia(d["ini"]), dia(d["fim"])
        if not b or k(a) == k(b):
            raise Recusa("falta o código atual em Código certo")
        if not i or not f or i > f:
            raise Recusa("informe de quando até quando o código antigo foi usado")
        if f >= self.e.fin:
            raise Recusa(f"o fim do uso do código antigo precisa ser antes de {self.e.fin:%d/%m/%Y}")
        its = self.e.itens()
        if k(a) in its or self.e.usos().get(k(a)):
            self.trocar(d)
        B = self.garantir(b)
        for x in B["filhos"]:
            if x[0] == "0205" and len(x) > 4 and x[4].strip() and data(x[2]) and i <= data(x[3]) and data(x[2]) <= f:
                raise Recusa(f"já existe um 0205 de código nesse período ({x[4]})")
        self.filho(B["cod"], ["0205", "", dma(i), dma(f), limpo(a)])
        return f"{a} virou {B['cod']}; o antigo valeu de {i:%d/%m/%Y} a {f:%d/%m/%Y}"

    def diferentes(self, d):
        c = str(d["cod"])
        if k(c) in self.e.itens():
            return "mantido como item próprio"
        if not self.e.usos().get(k(c)):
            return "item próprio, sem uso nos registros desta EFD: nada a incluir"
        self.criar(c, d, str(d.get("tipo_item") or "")[:2])
        return "cadastrado no 0200"

    def somar(self):
        """Depois de juntar dois códigos, soma linhas repetidas de estoque (K200) e inventário (H010)."""
        vis, tira = {}, set(); h5 = None; R = self.e.regs
        for i, r in enumerate(R):
            if r[0] == "H005":
                h5 = i
            if r[0] == "K200":
                ch = ("K200", r[1], k(r[2]), *r[4:6])
            elif r[0] == "H010":
                ch = ("H010", h5, k(r[1]), *r[6:10])
            else:
                continue
            if ch not in vis:
                vis[ch] = i; continue
            p = R[vis[ch]]
            if r[0] == "K200":
                p[3] = fmt(num(p[3]) + num(r[3])); self.anota("K200", "QTD", "", p[3], f"soma dos dois códigos em {r[2]}")
            else:
                if k(p[2]) != k(r[2]):
                    raise Recusa(f"os dois códigos estão no inventário em unidades diferentes ({p[2]} e {r[2]})")
                if any(j + 1 < len(R) and R[j + 1][0] in ("H020", "H030") for j in (vis[ch], i)):
                    raise Recusa("os dois códigos estão no inventário com detalhes de imposto (H020/H030): some no sistema de origem")
                q, v = num(p[3]) + num(r[3]), num(p[5]) + num(r[5])
                p[3], p[5] = fmt(q), f"{v:.2f}".replace(".", ","); p[4] = fmt(v / q) if q else p[4]
                if len(p) > 10 and (p[10] or r[10]):
                    p[10] = f"{(num(p[10]) or 0) + (num(r[10]) or 0):.2f}".replace(".", ",")
                self.anota("H010", "QTD e VL_ITEM", "", f"{p[3]} / {p[5]}", f"soma dos dois códigos em {r[1]}")
            tira.add(i)
        self.e.regs = [r for i, r in enumerate(R) if i not in tira]

    # ---------------------------------------------------------- execução
    def proprios(self):
        """Itens confirmados como a própria menor unidade: todos de uma vez, porque costumam ser milhares."""
        quer = {k(str(d["cod"])): d for d in self.plan["ato"] if str(d.get("ok") or "").strip().lower()[:1] == "s" and k(str(d["alvo"])) == k(str(d["cod"])) and numero(d["qtd"]) == 1}
        if not quer or self.e.fin.year < 2023:
            return
        inclui = {}
        for c, it in self.e.itens().items():
            if c in quer and it["reg"][6] == "00":
                quer[c]["_feito"] = True
                if not any(f[0] == "0221" for f in it["filhos"]):
                    inclui[id((it["filhos"] or [it["reg"]])[-1])] = it["cod"]
        novo = []
        for r in self.e.regs:
            novo.append(r)
            if id(r) in inclui:
                c = inclui[id(r)]; novo.append(["0221", c, "1"]); self.anota("0221", "inclusão", "", f"{c}|1", f"filho do item {c}")
        self.e.regs = novo; self.antes = erros(self.e)
        if inclui:
            self.feito.append(f"{len(inclui)} item(ns): menor unidade (0221). Cada um aponta para ele mesmo, com quantidade 1")

    def limpar(self):
        """0190 que deixou de ser usado sai do arquivo (o PVA recusa unidade sem uso)."""
        sobra = {x["msg"].split()[1] for x in validar(self.e) if x["regra"] == "UNIDADE_SEM_USO"} - self.sobra0
        for u in sobra:
            self.anota("0190", "exclusão", u, "", "unidade sem uso"); self.e.regs = [r for r in self.e.regs if not (r[0] == "0190" and k(r[1]) == u)]

    def tentar(self, nome, f, d, rot):
        copia, nlog = [list(r) for r in self.e.regs], len(self.log); antes = self.antes
        try:
            t = f(d); depois = erros(self.e)
            novos = {x for x in depois - antes if x[1] != "UNIDADE_SEM_USO"}
            if novos:
                raise Recusa("criaria erro novo: " + "; ".join(sorted(x[2] for x in novos))[:300])
            self.antes = depois; self.feito.append(f"{rot}: {nome}. {t}")
        except Recusa as x:
            self.e.regs = copia; del self.log[nlog:]
            self.nao.append(f"{rot}: {nome}. {x}")

    def aplicar(self):
        self.sobra0 = {x["msg"].split()[1] for x in validar(self.e) if x["regra"] == "UNIDADE_SEM_USO"}
        self.antes = erros(self.e)
        acoes = {UNID: self.unidade, DIFERENTES: self.diferentes, EMBALAGEM: self.embalagem, TROCAR: self.trocar, MUDOU: self.mudou}
        dec = []
        for d in self.plan["div"]:
            a = str(d.get("decisao") or "").strip()
            if not a:
                self.pend += bool(str(d.get("cod") or "")); continue
            if a not in ACOES:
                self.nao.append(f"linha {d['_l']}: decisão {a!r} não reconhecida"); continue
            if a == SISTEMA:
                self.sistema.append(f"{d['cod']} ({d['desc']}): usar {d['certo'] or 'um código só'} no sistema daqui para frente"); continue
            dec.append((ACOES.index(a) if a != UNID else -1, a, d))
        # unidade antes de tudo: a conversão pode ser condição para a troca passar
        for _, a, d in sorted(dec, key=lambda x: ([UNID, DIFERENTES, EMBALAGEM, TROCAR, MUDOU].index(x[1]), x[2]["_l"])):
            self.tentar(a, acoes[a], d, f"{d['cod']}")
        self.proprios()
        for d in self.plan["ato"]:
            if d.get("_feito"):
                continue
            if str(d.get("ok") or "").strip().lower()[:1] == "s":
                d = dict(d, certo=d["alvo"], tipo="00")
                if k(str(d["cod"])) not in self.e.itens():
                    continue                     # saiu na unificação de códigos
                it = self.e.itens()[k(str(d["cod"]))]
                if k(str(d["alvo"])) == k(str(d["cod"])) and [k(f[1]) for f in it["filhos"] if f[0] == "0221"] == [k(str(d["cod"]))]:
                    continue                     # já entrou como menor unidade de outra embalagem
                self.tentar("menor unidade (0221)", self.embalagem, d, str(d["cod"]))
            elif not str(d.get("ok") or "").strip():
                self.pend += 1
        self.limpar(); self.e.recontar()


def erros(e):
    return {(x["reg"], x["regra"], x["msg"]) for x in validar(e) if x["sev"] == "ERRO" and x["regra"] not in ("FALTA_0221", "TOTAL_LINHAS", "TOTAL_BLOCO", "TOTAL_REGISTRO")}


def numero(v):
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or "").strip().replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def dia(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", str(v or "").strip())
    try:
        return dt.date(int(m[3]), int(m[2]), int(m[1])) if m else None
    except ValueError:
        return None
