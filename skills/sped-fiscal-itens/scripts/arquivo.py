"""Leitura e gravação da EFD ICMS/IPI, com a posição do código de item em cada registro."""
import collections
import datetime as dt
import re
import unicodedata

VERSAO_ANO = {2023: "017", 2024: "018", 2025: "019", 2026: "020", 2027: "021"}

# registro -> posições (REG = 1) dos campos que guardam código de item. Base: leiaute 020.
ITEM = {
    "0200": [2], "0210": [2], "0221": [2], "C170": [3], "C185": [3], "C186": [3], "C197": [4], "C321": [2], "C370": [3], "C425": [2],
    "C470": [2], "C495": [3], "C510": [3], "C597": [4], "C610": [3], "C810": [3], "C857": [4], "C870": [2], "C897": [4],
    "D110": [3], "D197": [4], "D510": [3], "D610": [3], "D737": [4], "E113": [8], "E240": [8], "E313": [9], "E531": [8],
    "G140": [3], "H010": [2], "K200": [3], "K210": [5], "K215": [2], "K220": [3, 4], "K230": [5], "K235": [3, 5], "K250": [3], "K255": [3, 5],
    "K260": [3], "K265": [2], "K270": [5], "K275": [2, 5], "K280": [3], "K291": [2], "K292": [2], "K301": [2], "K302": [2],
    "1105": [7], "1300": [2], "1370": [3], "1391": [18], "1400": [2], "1510": [3], "1923": [8],
}
# K235/K255/K275 têm, além do item, o insumo substituído (COD_INS_SUBST), que também é código do 0200.
UNIDADE = {
    "0200": 6, "0220": 2, "C170": 6, "C180": 4, "C181": 4, "C185": 8, "C186": 8, "C321": 4, "C330": 4, "C370": 5, "C380": 4, "C425": 4, "C430": 4,
    "C470": 5, "C480": 4, "C495": 6, "C510": 6, "C610": 5, "C810": 5, "C815": 4, "C870": 4, "C880": 4, "D510": 6, "D610": 5, "G140": 5, "H010": 3,
    "1110": 10, "1510": 6,
}
FILHOS_0200 = ["0205", "0206", "0210", "0220", "0221"]
TIPOS = {"00": "Mercadoria para revenda", "01": "Matéria-prima", "02": "Embalagem", "03": "Produto em processo", "04": "Produto acabado",
         "05": "Subproduto", "06": "Produto intermediário", "07": "Uso e consumo", "08": "Ativo imobilizado", "09": "Serviços",
         "10": "Outros insumos", "99": "Outras"}
ONDE = {"C170": "itens de notas", "H010": "inventário", "K200": "estoque", "K220": "movimentação interna", "K230": "produção", "K235": "consumo na produção",
        "0221": "embalagens", "C197": "ajustes de documento", "C185": "ressarcimento de ST"}


class Erro(Exception):
    pass


def k(cod):
    """Chave de comparação: a EFD não diferencia maiúsculas de minúsculas."""
    return (cod or "").strip().upper()


def data(s):
    try:
        return dt.date(int(s[4:]), int(s[2:4]), int(s[:2])) if re.fullmatch(r"\d{8}", s or "") else None
    except ValueError:
        return None


def dma(d):
    return d.strftime("%d%m%Y")


def num(s):
    """Número da EFD (vírgula decimal) -> float; vazio ou inválido -> None."""
    s = (s or "").strip()
    return float(s.replace(",", ".")) if re.fullmatch(r"\d+(,\d+)?", s) else None


def fmt(v, casas=6):
    s = f"{v:.{casas}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def limpo(v):
    s = re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", str(v or "")).replace("|", "/")
    for a, b in (("\u2013", "-"), ("\u2014", "-"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"')):
        s = s.replace(a, b)
    try:
        s.encode("latin-1")
    except UnicodeEncodeError:
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r" {2,}", " ", s).strip()[:255]


class Efd:
    def __init__(self, regs, assinada=False):
        self.regs = regs; self.assinada = assinada
        c = regs[0]
        if c[0] != "0000" or len(c) < 15:
            raise Erro("o arquivo não começa com um registro 0000 de EFD ICMS/IPI")
        if c[1] == "LECD":
            raise Erro("este arquivo é uma ECD (SPED Contábil): use a skill sped-contabil-ecd")
        if len(c) == 14 or not re.fullmatch(r"\d{3}", c[1]) or not data(c[3]):
            raise Erro("o 0000 não é de EFD ICMS/IPI (pode ser EFD-Contribuições, que tem outro leiaute)")
        self.versao, self.ini, self.fin = c[1], data(c[3]), data(c[4])
        self.nome, self.cnpj, self.uf = c[5], c[6] or c[7], c[8]
        if not self.ini or not self.fin:
            raise Erro("período inválido no registro 0000")

    def itens(self):
        """código (chave) -> dict(cod, reg, i, filhos=[registros])"""
        out, atual = collections.OrderedDict(), None
        for i, r in enumerate(self.regs):
            if r[0] == "0200":
                atual = dict(cod=r[1], reg=r, i=i, filhos=[])
                out.setdefault(k(r[1]), atual)
            elif r[0] in FILHOS_0200 and atual:
                atual["filhos"].append(r)
            elif r[0] > "0200" and r[0] not in FILHOS_0200:
                atual = None
        return out

    def usos(self, sem=("0200",)):
        """código (chave) -> Counter(registro)"""
        u = collections.defaultdict(collections.Counter)
        for r in self.regs:
            for p in ITEM.get(r[0], ()):
                if r[0] not in sem and len(r) >= p and r[p - 1].strip():
                    u[k(r[p - 1])][r[0]] += 1
        return u

    def recontar(self):
        """Refaz 9900 e todos os totalizadores."""
        corpo = [r for r in self.regs if r[0][0] != "9"]
        bloco = collections.Counter(r[0][0] for r in corpo)
        for r in corpo:
            if re.fullmatch(r"[0-9A-Z]990", r[0]):
                r[1] = str(bloco[r[0][0]])
        cont = collections.OrderedDict()
        for r in corpo:
            cont[r[0]] = cont.get(r[0], 0) + 1
        tipos = list(cont) + ["9001", "9900", "9990", "9999"]
        cont.update({"9001": 1, "9900": len(tipos), "9990": 1, "9999": 1})
        self.regs = corpo + [["9001", "0"]] + [["9900", t, str(cont[t])] for t in tipos] + \
            [["9990", str(len(tipos) + 3)], ["9999", str(len(corpo) + len(tipos) + 3)]]

    def gravar(self, caminho):
        with open(caminho, "wb") as f:
            for r in self.regs:
                f.write(("|" + "|".join(r) + "|\r\n").encode("latin-1", "replace"))


def ler(caminho):
    b = open(caminho, "rb").read()
    regs, assinada, utf8 = [], False, False
    if any(x > 127 for x in b[:2_000_000]):
        fim = b.find(b"|9999|")
        try:
            b[:fim if fim > 0 else None].decode("utf-8"); utf8 = True
        except UnicodeDecodeError:
            pass
    linhas = b.split(b"\n")
    for n, l in enumerate(linhas):
        l = l.rstrip(b"\r")
        if not l.strip():
            continue
        if not l.startswith(b"|"):
            if regs and regs[-1][0] == "9999":
                assinada = True; break
            raise Erro(f"linha {n + 1} não começa com |")
        t = l.decode("utf-8" if utf8 else "latin-1")
        regs.append(t.strip().strip("\r")[1:].rsplit("|", 1)[0].split("|") if t.rstrip().endswith("|") else t[1:].split("|"))
        if regs[-1][0] == "9999":
            assinada = any(x.strip() for x in linhas[n + 1:]); break
    if not regs:
        raise Erro("arquivo vazio")
    return Efd(regs, assinada)
