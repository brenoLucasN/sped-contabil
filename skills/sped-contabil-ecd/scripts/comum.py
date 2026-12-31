"""Constantes e utilitários compartilhados (ECD, Leiaute 9)."""
import calendar
import datetime as dt
import re
import unicodedata
from decimal import Decimal, InvalidOperation

VERSAO_LC = "9.00"

# Quantidade de campos por registro (contando o REG). Tupla = tamanhos aceitos
# (o maior é o formato com moeda funcional, IDENT_MF = S).
CAMPOS = {
    "0000": (23,), "0001": (2,), "0007": (3,), "0020": (8,), "0035": (3,), "0150": (13,),
    "0180": (4,), "0990": (2,), "I001": (2,), "I010": (3,), "I012": (5,), "I015": (2,),
    "I030": (12,), "I050": (8,), "I051": (3,), "I052": (3,), "I053": (4,), "I075": (3,),
    "I100": (4,), "I150": (3,), "I155": (9, 15), "I157": (5, 7), "I200": (6, 7),
    "I250": (9, 11), "I300": (2,), "I310": (5, 7), "I350": (2,), "I355": (5, 7),
    "I990": (2,), "J001": (2,), "J005": (5,), "J100": (12,), "J150": (13,), "J210": (9,),
    "J215": (5,), "J900": (8,), "J930": (12,), "J932": (11,), "J935": (4,), "J990": (2,),
    "K001": (2,), "K990": (2,), "9001": (2,), "9900": (3,), "9990": (2,), "9999": (2,),
}
PAI = {
    "0180": "0150", "I015": "I012", "I051": "I050", "I052": "I050", "I053": "I050",
    "I155": "I150", "I157": "I155", "I250": "I200", "I310": "I300", "I355": "I350",
    "J100": "J005", "J150": "J005", "J210": "J005", "J215": "J210", "J800": "J005",
}
UNICOS = ("0000", "0001", "0990", "I001", "I010", "I030", "I990", "J001", "J900", "J990",
          "9001", "9990", "9999")

UF_IBGE = dict(RO="11", AC="12", AM="13", RR="14", PA="15", AP="16", TO="17", MA="21", PI="22",
               CE="23", RN="24", PB="25", PE="26", AL="27", SE="28", BA="29", MG="31", ES="32",
               RJ="33", SP="35", PR="41", SC="42", RS="43", MS="50", MT="51", GO="52", DF="53")

NATUREZA = {"01": "Ativo", "02": "Passivo", "03": "Patrimônio Líquido", "04": "Resultado",
            "05": "Compensação", "09": "Outras"}
NATUREZA_TEXTO = {
    "ativo": "01", "a": "01", "passivo": "02", "p": "02", "patrimonio liquido": "03", "pl": "03",
    "resultado": "04", "r": "04", "receita": "04", "despesa": "04", "custo": "04",
    "compensacao": "05", "outras": "09", "outros": "09",
}
COD_ASSIN = ("001 203 204 205 206 207 220 222 223 226 309 312 313 315 401 801 900 940 999").split()


class ErroEntrada(Exception):
    pass


# ---------------------------------------------------------------- valores
def fmt(cent):
    cent = abs(cent)
    return f"{cent // 100},{cent % 100:02d}"


def dc(cent, padrao="D"):
    return "D" if cent > 0 else "C" if cent < 0 else padrao


def brl(cent):
    s = f"{abs(cent) // 100:,}".replace(",", ".") + f",{abs(cent) % 100:02d}"
    return s


def para_centavos(v, onde=""):
    """Converte valor de planilha em centavos (int). Recusa o que for ambíguo."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return 0
    if isinstance(v, bool):
        raise ErroEntrada(f"{onde}: valor inválido {v!r}")
    if isinstance(v, (int, float, Decimal)):
        d = Decimal(repr(v)) if isinstance(v, float) else Decimal(v)
        q = d.quantize(Decimal("0.01"))
        # ruído binário de fórmula do Excel (ex.: 10.030000000000001) é aceito
        if abs(d - q) > Decimal("0.00001"):
            raise ErroEntrada(f"{onde}: valor {v} tem mais de 2 casas decimais; arredonde na origem")
        d = q
    else:
        s = v.strip().replace("R$", "").replace("\u00a0", "").replace(" ", "")
        if "," in s:
            if not re.fullmatch(r"-?(\d+|\d{1,3}(\.\d{3})+),\d{1,2}", s):
                raise ErroEntrada(f"{onde}: valor {v!r} não reconhecido")
            s = s.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):
            raise ErroEntrada(f"{onde}: valor {v!r} é ambíguo (milhar ou decimal?); use vírgula decimal")
        elif not re.fullmatch(r"-?\d+(\.\d{1,2})?", s):
            raise ErroEntrada(f"{onde}: valor {v!r} não reconhecido")
        try:
            d = Decimal(s)
        except InvalidOperation:
            raise ErroEntrada(f"{onde}: valor {v!r} não reconhecido")
    if d < 0:
        raise ErroEntrada(f"{onde}: valor negativo ({v}); use valor positivo e a coluna D/C")
    return int((d * 100).to_integral_value())


def serial_excel(v):
    """Data gravada em célula de texto volta do Excel como número de série."""
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 20000 <= v <= 80000:
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(v))
    return v


def para_data(v, onde="", obrig=True):
    v = serial_excel(v)
    if v is None or (isinstance(v, str) and not v.strip()):
        if obrig:
            raise ErroEntrada(f"{onde}: data não informada")
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v).strip().split(" ")[0].split("T")[0]
    if re.fullmatch(r"\d{7}", s):
        s = "0" + s
    for f in ("%d/%m/%Y", "%Y-%m-%d", "%d%m%Y", "%d-%m-%Y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    raise ErroEntrada(f"{onde}: data {v!r} não reconhecida (use dd/mm/aaaa)")


def dma(d):
    return d.strftime("%d%m%Y") if d else ""


def ler_dma(s):
    """ddmmaaaa -> date, ou None se inválida."""
    if not re.fullmatch(r"\d{8}", s or ""):
        return None
    try:
        return dt.date(int(s[4:]), int(s[2:4]), int(s[:2]))
    except ValueError:
        return None


def ler_valor(s):
    """Campo N com 2 decimais do arquivo -> centavos, ou None se malformado."""
    if not re.fullmatch(r"\d{1,17}(,\d{1,2})?", s or ""):
        return None
    i, _, f = s.partition(",")
    return int(i) * 100 + int((f + "00")[:2])


def meses(ini, fin):
    """Períodos mensais entre duas datas, respeitando início/fim quebrados."""
    out, a = [], ini
    while a <= fin:
        b = min(dt.date(a.year, a.month, calendar.monthrange(a.year, a.month)[1]), fin)
        out.append((a, b))
        a = b + dt.timedelta(days=1)
    return out


# ---------------------------------------------------------------- documentos
def _dv(vals, pesos):
    r = sum(a * b for a, b in zip(vals, pesos)) % 11
    return 0 if r < 2 else 11 - r


def cpf_ok(s):
    if not re.fullmatch(r"\d{11}", s or "") or len(set(s)) == 1:
        return False
    v = [int(c) for c in s]
    return v[9] == _dv(v[:9], range(10, 1, -1)) and v[10] == _dv(v[:10], range(11, 1, -1))


def cnpj_ok(s):
    """Aceita CNPJ numérico e alfanumérico (valor do caractere = ASCII - 48)."""
    if not re.fullmatch(r"[0-9A-Z]{12}\d{2}", s or "") or len(set(s)) == 1:
        return False
    v = [ord(c) - 48 for c in s]
    p = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return v[12] == _dv(v[:12], p) and v[13] == _dv(v[:13], [6] + p)


def so_doc(v, tam):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = re.sub(r"[^0-9A-Za-z]", "", str(v)).upper()
    return s.zfill(tam) if isinstance(v, int) else s


# ---------------------------------------------------------------- texto
_TROCAS = {"\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
           "\u2026": "...", "\u20ac": "EUR", "\u00a0": " ", "\u2022": "-"}


def limpar(v):
    """Texto seguro para o arquivo: sem pipe/controle e representável em ISO 8859-1."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = "".join(_TROCAS.get(c, c) for c in str(v)).replace("|", "/")
    s = re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", s)
    try:
        s.encode("latin-1")
    except UnicodeEncodeError:
        s = "".join(c if ord(c) < 256 else unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode()
                    for c in s)
    return re.sub(r" {2,}", " ", s).strip()


def sem_acento(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().strip().lower()


def codigo(v, onde=""):
    """Código de conta/centro de custo. Float é recusado: 1.10 vira 1.1 no Excel."""
    if v is None:
        return ""
    if isinstance(v, float):
        if v.is_integer():
            return str(int(v))
        raise ErroEntrada(f"{onde}: código {v} está como NÚMERO na planilha (1.10 vira 1.1). "
                          "Formate a coluna como Texto e redigite/reexporte")
    if isinstance(v, (dt.datetime, dt.date)):
        raise ErroEntrada(f"{onde}: código virou DATA na planilha ({v}). Formate a coluna como Texto")
    return limpar(v)
