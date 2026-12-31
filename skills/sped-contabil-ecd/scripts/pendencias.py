"""O que já está pronto, o que falta e o que precisa de confirmação, numa lista só.

Funciona com a planilha pela metade: é a base do setup guiado. As confirmações ficam gravadas
na aba empresa, então a conversa pode parar e continuar depois.
"""
import collections
import datetime as dt
import re
import statistics

import gerar as G
from comum import ErroEntrada, UF_IBGE, brl, cnpj_ok, cpf_ok, meses, para_data, sem_acento, serial_excel, so_doc
from entrada import TITULOS, txt

SIM = ("s", "sim", "x", "1")


class Etapa:
    def __init__(self, nome, onde):
        self.nome, self.onde = nome, onde
        self.falta, self.confirmar, self.revisar, self.ok = [], [], [], []

    @property
    def bloqueia(self):
        return bool(self.falta or self.confirmar)


def agrupar(msgs, limite=12):
    """Junta mensagens iguais que só mudam de linha."""
    g = collections.OrderedDict()
    for m in msgs:
        r = re.search(r", linha (\d+)", m)
        g.setdefault(re.sub(r", linha \d+", "", m), []).append(r.group(1) if r else None)
    out = []
    for m, ls in g.items():
        ls = [x for x in ls if x]
        a, _, resto = m.partition(":")
        if a in ("centros_custo", "demonstracoes"):
            m = f"{TITULOS[a][0]}:{resto}"
        elif a in TITULOS:                  # a etapa já diz de qual aba se trata
            m = resto.strip()
        out.append(m + (f" (linha {ls[0]}{f' e mais {len(ls) - 1}' if len(ls) > 1 else ''})" if ls else ""))
    return out[:limite] + ([f"... e mais {len(out) - limite} tipo(s) de problema"] if len(out) > limite else [])


def confirmados(v):
    v = serial_excel(v)
    if isinstance(v, (dt.date, dt.datetime)):        # o Excel transforma 05/2026 em data
        return {(v.year, v.month)}
    s = str(v or "")
    return {(int(a), int(m)) for m, a in re.findall(r"(\d{1,2})/(\d{4})", s)} | {(int(a), int(m)) for a, m in re.findall(r"(\d{4})-(\d{2})", s)}


def avaliar(L, tem_anterior=False):
    emp = lambda c: "" if L.emp.get(c) is None else str(L.emp[c]).strip()
    por = L.erros.por
    todas = []

    def nova(nome, onde, chave=None):
        e = Etapa(nome, onde); todas.append(e)
        if chave:
            e.falta += agrupar(por.get(chave, []))
        return e

    # 1 ---------------------------------------------------------------- empresa
    e = nova("Empresa e período", "cartão do CNPJ, contrato social e termo de abertura do último livro", "empresa")
    cnpj = so_doc(L.emp.get("cnpj"), 14) if emp("cnpj") else ""
    for c, nome in (("nome", "nome empresarial"), ("cnpj", "CNPJ"), ("uf", "UF"), ("municipio", "município"), ("regime", "regime tributário"),
                    ("dt_ini", "início do período"), ("dt_fin", "fim do período"), ("dt_ex_social", "data de encerramento do exercício (quase sempre 31/12)")):
        if not emp(c):
            e.falta.append(nome)
    if cnpj and not cnpj_ok(cnpj):
        e.falta.append(f"CNPJ {cnpj} é inválido: conferir os dígitos")
    if emp("uf") and emp("uf").upper() not in UF_IBGE:
        e.falta.append(f"UF {emp('uf')} não existe")
    if not emp("nire"):
        e.revisar.append("sem NIRE: está certo só se a empresa não tem registro na Junta Comercial")
    if emp("num_ord") == "1" and L.ini:
        e.revisar.append("livro nº 1, mas há saldos anteriores: confirmar o número do último livro Diário")
    reg = sem_acento(emp("regime"))
    if "simples" in reg or "mei" in reg.split():
        e.confirmar.append("empresa do Simples em geral é dispensada da ECD. Confirmar com o contador que ela precisa ou quer entregar "
                           "e então trocar o regime para Simples - entrega voluntária")
        if re.search(r"volunt|aporte|obrig|confirm", reg):
            e.confirmar.pop()
    ref = sem_acento(emp("cod_plan_ref"))
    for chave, cod in (("real", "1"), ("presumido", "2")):
        if chave in reg and ref in ("1", "2") and ref != cod:
            e.falta.append(f"regime {emp('regime')} não combina com plano referencial {ref}")
    if not e.bloqueia:
        e.ok.append(f"{emp('nome')}, {emp('regime')}, {L.dt_ini:%d/%m/%Y} a {L.dt_fin:%d/%m/%Y}")

    # 2 ---------------------------------------------------------------- contas
    e = nova("Plano de contas", "exportação do plano de contas do sistema, ou a ECD do ano anterior", "contas")
    if not L.contas:
        e.falta.append("o plano de contas inteiro: código, nome, se é sintética ou analítica e a natureza (ativo, passivo, PL, resultado)")
    else:
        anal = [c for c in L.contas.values() if c["tipo"] == "A"]
        rasas = [c for c in anal if c["nat"] in ("01", "02", "03") and c["nivel"] < 4]
        if rasas:
            e.falta.append(f"{len(rasas)} conta(s) patrimonial(is) com menos de 4 níveis, que o PGE recusa: " + ", ".join(c["cod"] for c in rasas[:8]))
        for n, nome in (("01", "ativo"), ("04", "resultado")):
            if not any(c["nat"] == n for c in anal):
                e.falta.append(f"nenhuma conta analítica de {nome}")
        if not any(c["nat"] in ("02", "03") for c in anal):
            e.falta.append("nenhuma conta analítica de passivo ou patrimônio líquido")
        e.ok.append(f"{len(L.contas)} contas, {len(anal)} analíticas")

    # 3 ---------------------------------------------------------------- saldos
    e = nova("Saldos de abertura", "balancete de fechamento do período anterior, ou a ECD anterior", "saldos_iniciais")
    if L.ini:
        e.ok.append(f"{len(L.ini)} saldos, ativo e passivo {'fecham' if not sum(L.ini.values()) else 'NÃO fecham'}")
    elif tem_anterior:
        e.ok.append("vêm da ECD anterior")
    elif sem_acento(emp("sem_saldo_abertura")) in SIM or emp("ind_sit_ini_per") == "1":
        e.ok.append("confirmado: a empresa começa sem saldos")
    elif not e.falta:
        e.confirmar.append("não há nenhum saldo de abertura. A empresa foi aberta neste período? Se sim, marcar Começa sem saldos na aba Empresa. "
                           "Se não, faltam os saldos do último dia do período anterior")
    if L.ini and L.contas and any(L.contas.get(k[0], {}).get("nat") == "04" for k in L.ini) and L.dt_ini and (L.dt_ini.month, L.dt_ini.day) == (1, 1):
        e.revisar.append("há saldo de abertura em conta de receita ou despesa em 01/01: o ano anterior foi encerrado?")

    # 4 ---------------------------------------------------------------- lançamentos
    e = nova("Lançamentos", "livro Diário ou razão exportado do sistema em Excel ou CSV", "lancamentos")
    if not L.lctos:
        if not e.falta:
            e.falta.append("os lançamentos do período: data, conta, valor, débito ou crédito e histórico. Só o balancete não basta")
    else:
        e.ok.append(f"{len(L.lctos)} lançamentos de {L.lctos[0]['data']:%d/%m/%Y} a {L.lctos[-1]['data']:%d/%m/%Y}")
        if L.dt_ini and L.dt_fin:
            movimento(L, e, confirmados(L.emp.get("meses_sem_movimento")))

    # 5 ---------------------------------------------------------------- encerramento
    e = nova("Encerramento do resultado", "o contador sabe: costuma ser lucros ou prejuízos acumulados")
    if L.dt_ini and L.dt_fin and L.dt_ex and not L.dt_ini <= L.dt_ex <= L.dt_fin:
        e.ok.append("o exercício não encerra neste período")
    elif any(l["tipo"] == "E" for l in L.lctos):
        e.ok.append("os lançamentos de encerramento já vieram nos dados")
    elif not L.conta_res:
        cand = [f"{c['cod']} {c['nome']}" for c in L.contas.values() if c["tipo"] == "A" and c["nat"] == "03" and re.search("lucro|prejuizo|resultado", sem_acento(c["nome"]))]
        e.falta.append("a conta do patrimônio líquido que recebe o lucro ou prejuízo" + (f". Candidatas: {'; '.join(cand[:5])}" if cand else ""))
    elif L.contas and (L.contas.get(L.conta_res, {}).get("tipo") != "A" or L.contas[L.conta_res]["nat"] != "03"):
        e.falta.append(f"a conta {L.conta_res} não é analítica do patrimônio líquido: escolher outra")
    else:
        e.ok.append(f"resultado vai para {L.conta_res} {L.contas.get(L.conta_res, {}).get('nome', '')}, encerramento {emp('encerramento')}")

    # 6 ---------------------------------------------------------------- signatários
    e = nova("Assinaturas", "contador e responsável pela empresa; certidão no site do CRC", "signatarios")
    cont = [s for s in L.sig if txt(s, "cod_assin").zfill(3) == "900"]
    resp = [s for s in L.sig if txt(s, "responsavel")[:1].upper() == "S"]
    if not cont:
        e.falta.append("contador: nome, CPF, CRC, UF do CRC, e-mail e telefone")
    for s in cont:
        f = [n for c, n in (("nome", "nome"), ("cpf_cnpj", "CPF"), ("crc", "CRC"), ("uf_crc", "UF do CRC"), ("email", "e-mail"), ("fone", "telefone")) if not txt(s, c)]
        if f:
            e.falta.append("do contador: " + ", ".join(f))
        if not (txt(s, "certidao_crc") and txt(s, "validade_certidao")):
            e.revisar.append("sem a certidão de regularidade do contador no CRC (número e validade): o PGE dá aviso")
        else:
            try:
                v = para_data(s.get("validade_certidao"))
                if v < dt.date.today():
                    e.revisar.append(f"a certidão do contador no CRC venceu em {v:%d/%m/%Y}: pedir uma nova")
            except ErroEntrada:
                e.falta.append("validade da certidão do CRC não é uma data reconhecida")
        if s in resp:
            e.falta.append("o contador não pode ser o responsável pela empresa: indicar outra pessoa ou o e-CNPJ")
    if len(resp) != 1:
        e.falta.append("responsável pela empresa: o próprio CNPJ (assina com e-CNPJ, o mais simples) ou nome, CPF e cargo do administrador"
                       if not resp else f"há {len(resp)} responsáveis marcados e só pode haver um")
    for s in L.sig:
        c = txt(s, "cod_assin").zfill(3)
        doc = so_doc(s.get("cpf_cnpj"), 14 if c == "001" else 11)
        if doc and not (cpf_ok(doc) or cnpj_ok(doc)):
            e.falta.append(f"CPF/CNPJ inválido de {txt(s, 'nome') or 'um signatário'}")
    if not e.bloqueia:
        e.ok.append(f"{len(L.sig)} signatários")

    # 7 ---------------------------------------------------------------- referencial (não bloqueia)
    e = nova("Plano referencial", "ECD ou ECF anterior, ou tabela oficial no portal do SPED")
    if ref in ("nao", "n"):
        e.ok.append("decidido: não mapear agora (ficará para a ECF)")
    elif not ref:
        e.revisar.append("decidir se o mapeamento entra agora (adianta a ECF) ou fica para depois; escolher em Plano referencial, na aba Empresa")
    else:
        sem = [c for c in L.contas.values() if c["tipo"] == "A" and not c["ref"]]
        if sem:
            e.revisar.append(f"{len(sem)} conta(s) sem código referencial: " + ", ".join(c["cod"] for c in sem[:8]) + ("..." if len(sem) > 8 else ""))
        elif L.contas:
            e.ok.append(f"todas as contas mapeadas no plano {ref}")
    return todas


def movimento(L, e, conf):
    """Mês vazio exige confirmação; queda brusca e conta recorrente ausente só pedem revisão."""
    tot, contas = collections.Counter(), collections.defaultdict(set)
    for l in L.lctos:
        if l["tipo"] != "E":
            m = (l["data"].year, l["data"].month)
            tot[m] += sum(v for _, v, _, _ in l["part"] if v > 0)
            for k, _, _, _ in l["part"]:
                if L.contas.get(k[0], {}).get("nat") == "04":
                    contas[k[0]].add(m)
    ms = [(a.year, a.month) for a, _ in meses(L.dt_ini, L.dt_fin)]
    nome = lambda m: f"{m[1]:02d}/{m[0]}"
    vazios = [m for m in ms if not tot[m] and m not in conf]
    if vazios:
        e.confirmar.append(f"nenhum lançamento em {', '.join(map(nome, vazios))}. Ficou faltando na exportação ou a empresa não teve movimento? "
                           "Se não teve, informar os meses em Meses sem movimento, na aba Empresa")
    contra = [m for m in ms if tot[m] and m in conf]
    if contra:
        e.revisar.append(f"{', '.join(map(nome, contra))}: marcado como sem movimento, mas tem lançamentos")
    com = [m for m in ms if tot[m]]
    if len(com) >= 4:
        med = statistics.median(tot[m] for m in com)
        for m in com:
            if tot[m] < med * 0.4:
                e.revisar.append(f"{nome(m)} movimentou {brl(tot[m])}, bem abaixo do normal ({brl(int(med))}): está completo?")
        rec = []
        for c, t in contas.items():
            f = [m for m in com if m not in t]
            if f and len(t) >= 3 and len(t) >= 0.75 * len(com):
                rec.append(f"{L.contas[c]['nome']} ({c}) aparece em {len(t)} de {len(com)} meses e falta em {', '.join(map(nome, f))}: esqueceram de lançar?")
        e.revisar += rec[:8] + ([f"... e mais {len(rec) - 8} conta(s) recorrente(s) com mês faltando"] if len(rec) > 8 else [])


def imprimir(etapas):
    obrig = etapas[:-1]
    prontas = sum(not e.bloqueia for e in obrig)
    print(f"SITUAÇÃO: {prontas} de {len(obrig)} etapas obrigatórias prontas\n")
    for i, e in enumerate(etapas, 1):
        print(f"{i}. {e.nome}{' (opcional)' if e is etapas[-1] else ''}: {'FALTA' if e.falta else 'CONFIRMAR' if e.confirmar else 'A DECIDIR' if e is etapas[-1] and e.revisar else 'OK'}")
        for rot, ls in (("ok", e.ok), ("falta", e.falta), ("confirmar", e.confirmar), ("revisar", e.revisar)):
            for m in ls:
                print(f"     [{rot}] {m}")
        if e.falta:
            print(f"     [onde achar] {e.onde}")
    prox = next((e for e in etapas if e.bloqueia), None)
    print()
    if prox:
        print(f"PRÓXIMO PASSO: {prox.nome}. Pedir: {(prox.falta or prox.confirmar)[0]}")
        return 1
    print("PRONTO PARA GERAR." + (" Há itens a revisar com o usuário antes." if any(e.revisar for e in etapas) else ""))
    return 0
