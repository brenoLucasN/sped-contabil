"""Leitura dos XML de NF-e/NFC-e e do cadastro de produtos."""
import collections
import csv
import datetime as dt
import io
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from arquivo import Erro, limpo


def norma(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def gtin_ok(s):
    s = (s or "").strip()
    if not re.fullmatch(r"\d{8}|\d{12,14}", s) or not int(s):
        return ""
    d = [int(x) for x in s.zfill(14)]
    return s if (10 - sum(x * (3 if i % 2 == 0 else 1) for i, x in enumerate(d[:13])) % 10) % 10 == d[13] else ""


def _arquivos(caminho):
    if os.path.isdir(caminho):
        for raiz, _, fs in os.walk(caminho):
            for f in sorted(fs):
                p = os.path.join(raiz, f)
                if f.lower().endswith(".xml"):
                    yield p, open(p, "rb").read()
                elif f.lower().endswith(".zip"):
                    yield from _zip(p)
    elif caminho.lower().endswith(".zip"):
        yield from _zip(caminho)
    else:
        yield caminho, open(caminho, "rb").read()


def _zip(p):
    with zipfile.ZipFile(p) as z:
        for i in z.infolist():
            if i.filename.lower().endswith(".xml") and i.file_size < 20_000_000:
                yield f"{p}:{i.filename}", z.read(i)


def _t(no, nome):
    x = no.find(f"{{*}}{nome}") if no is not None else None
    return (x.text or "").strip() if x is not None else ""


def _f(s):
    try:
        return float(s)
    except ValueError:
        return 0.0


def ler_xml(caminho):
    """-> (notas, avisos). Notas canceladas (evento 110111 na mesma pasta) ficam de fora."""
    notas, canc, ruins, outros = {}, set(), [], 0
    for nome, b in _arquivos(caminho):
        if b"<!DOCTYPE" in b[:2000] or b"<!ENTITY" in b:
            ruins.append(nome); continue
        try:
            raiz = ET.fromstring(b)
        except ET.ParseError:
            ruins.append(nome); continue
        inf = raiz if raiz.tag.endswith("}infNFe") else raiz.find(".//{*}infNFe")
        if inf is None:
            for ev in raiz.iter():
                if ev.tag.endswith("infEvento") and _t(ev, "tpEvento") in ("110111", "110112"):
                    canc.add(_t(ev, "chNFe"))
            outros += 1; continue
        ide, emit, dest = inf.find("{*}ide"), inf.find("{*}emit"), inf.find("{*}dest")
        d = (_t(ide, "dhEmi") or _t(ide, "dEmi"))[:10]
        chave = re.sub(r"^NFe", "", inf.get("Id", "")) or nome
        n = dict(chave=chave, numero=_t(ide, "nNF"), modelo=_t(ide, "mod"), data=dt.date.fromisoformat(d) if re.fullmatch(r"\d{4}-\d\d-\d\d", d) else None,
                 emit=_t(emit, "CNPJ") or _t(emit, "CPF"), emit_nome=_t(emit, "xNome"), dest=_t(dest, "CNPJ") or _t(dest, "CPF"), itens=[])
        for det in inf.findall("{*}det"):
            p = det.find("{*}prod")
            n["itens"].append(dict(n=det.get("nItem", ""), cod=limpo(_t(p, "cProd")), desc=limpo(_t(p, "xProd")), ncm=_t(p, "NCM"), gtin=gtin_ok(_t(p, "cEAN")),
                                   gtin_trib=gtin_ok(_t(p, "cEANTrib")), un=limpo(_t(p, "uCom")), q=_f(_t(p, "qCom")), un_trib=limpo(_t(p, "uTrib")), q_trib=_f(_t(p, "qTrib")), cfop=_t(p, "CFOP")))
        notas[chave] = n
    av = []
    c = [x for x in notas if x in canc]
    for x in c:
        del notas[x]
    if c:
        av.append(f"{len(c)} nota(s) cancelada(s) ignorada(s)")
    if ruins:
        av.append(f"{len(ruins)} arquivo(s) XML ilegível(is): {', '.join(map(os.path.basename, ruins[:5]))}")
    return list(notas.values()), av


def cnpj_provavel(notas):
    c = collections.Counter(x for n in notas for x in {n["emit"], n["dest"]} if x)
    if not c:
        return ""
    top = c.most_common(2)
    if len(top) > 1 and top[0][1] == top[1][1]:
        raise Erro("não dá para saber qual CNPJ é o da empresa só pelos XML: informe --cnpj")
    return top[0][0]


_ALIAS = {x: x for x in ("cod", "desc", "un", "ncm", "gtin", "tipo")}
_ALIAS.update({a: "cod" for a in ("codigo", "cod", "codigo do produto", "cod produto", "codigo produto", "cod item", "codigo do item", "sku", "referencia")})
_ALIAS.update({a: "desc" for a in ("descricao", "nome", "produto", "descricao do produto", "nome do produto")})
_ALIAS.update({a: "un" for a in ("unidade", "un", "und", "unid", "unidade de estoque", "unidade estoque")})
_ALIAS.update({a: "gtin" for a in ("gtin", "ean", "codigo de barras", "cod barras", "cod barra", "codigo barras", "gtin ean")})
_ALIAS.update({a: "tipo" for a in ("tipo", "tipo item", "tipo do item")})


def ler_cadastro(caminho):
    """CSV ou XLSX com ao menos código e descrição -> lista de itens."""
    if caminho.lower().endswith((".xlsx", ".xlsm")):
        import openpyxl
        ws = openpyxl.load_workbook(caminho, read_only=True, data_only=True).worksheets[0]
        linhas = list(ws.iter_rows(values_only=True))
    else:
        b = open(caminho, "rb").read()
        try:
            t = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = b.decode("cp1252")
        p = t.split("\n", 1)[0]
        linhas = list(csv.reader(io.StringIO(t), delimiter=max(";,\t", key=p.count)))
    for i, l in enumerate(linhas[:15]):
        m = {}
        for j, c in enumerate(l):
            a = _ALIAS.get(norma(c))
            if a and a not in m.values():
                m[j] = a
        if {"cod", "desc"} <= set(m.values()):
            break
    else:
        raise Erro(f"não achei as colunas de código e descrição em {os.path.basename(caminho)}")
    out = []
    for n, l in enumerate(linhas[i + 1:], i + 2):
        d = {a: l[j] for j, a in m.items() if j < len(l)}
        c = d.get("cod")
        if c in (None, ""):
            continue
        if isinstance(c, float) and not c.is_integer():
            raise Erro(f"cadastro, linha {n}: código {c} está como número (1.10 vira 1.1); formate a coluna como Texto e exporte de novo")
        s = lambda v: "" if v is None else limpo(int(v) if isinstance(v, float) and v.is_integer() else v)
        tp = re.match(r"\d{1,2}", s(d.get("tipo")))
        out.append(dict(cod=s(c), desc=s(d.get("desc")), un=s(d.get("un")).upper(), ncm=re.sub(r"\D", "", s(d.get("ncm"))), gtin=gtin_ok(s(d.get("gtin"))),
                        tipo=tp.group(0).zfill(2) if tp else ""))
    return out
