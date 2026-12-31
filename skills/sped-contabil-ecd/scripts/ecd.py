#!/usr/bin/env python3
"""SPED Contábil (ECD, Leiaute 9): modelo, aproveitar, preencher, pendencias, gerar, validar, resumo.

  python ecd.py modelo entrada.xlsx [--exemplo]
  python ecd.py aproveitar ECD_anterior.txt entrada.xlsx
  python ecd.py preencher entrada.xlsx PASTA_CSV [--acrescentar]
  python ecd.py pendencias entrada.xlsx
  python ecd.py gerar entrada.xlsx ECD.txt [--encerrar CONTA_PL] [--trimestral] [--so-movimentadas] [--anterior ECD_anterior.txt]
  python ecd.py validar ECD.txt [--json saida.json]
  python ecd.py resumo ECD.txt
"""
import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entrada
import gerar as G
from comum import ErroEntrada, brl, ler_dma
import painel
import pendencias as P
from validar import Rel, analisar, imprimir


def cmd_modelo(a):
    novo(a.saida)
    if a.exemplo:
        from exemplo import dados
        entrada.gravar(a.saida, dados())
    else:
        entrada.gravar(a.saida, {"empresa": entrada.empresa_padrao()})
    andamento(a.saida)
    print(f"Planilha criada: {a.saida}")
    if not a.exemplo:
        print("Próximo passo: preencher o que já se sabe e rodar 'pendencias' para ver o que falta.")


def andamento(caminho):
    """Avalia as etapas e atualiza a aba Início."""
    L = G.carregar(caminho); et = P.avaliar(L)
    aviso = painel.atualizar(caminho, et, L)
    if aviso:
        print("AVISO:", aviso)
    return et


def novo(caminho):
    if os.path.exists(caminho):
        raise ErroEntrada(f"{caminho} já existe; escolha outro nome para não sobrescrever")


def cmd_aproveitar(a):
    """ECD do ano anterior -> planilha do ano seguinte (plano, mapeamento, saldos e signatários prontos)."""
    novo(a.saida)
    rel = Rel(); e = analisar(a.arquivo, rel)
    if not (e.c0 and e.i030 and e.periodos):
        raise ErroEntrada("arquivo sem 0000, I030 ou saldos: não dá para aproveitar")
    c, t = e.c0, e.i030
    ini = e.fin + dt.timedelta(days=1); fim = dt.date(ini.year, 12, 31)
    try:
        ex = e.ex.replace(year=ini.year)
    except ValueError:                       # 29/02
        ex = dt.date(ini.year, 2, 28)
    arq = ler_dma(t[8])
    emp = dict(nome=c[4], cnpj=c[5], uf=c[6], ie=c[7], cod_mun=c[8], im=c[9], nire=t[6], municipio=t[10],
               dt_arq=f"{arq:%d/%m/%Y}" if arq else "", dt_ini=f"{ini:%d/%m/%Y}", dt_fin=f"{fim:%d/%m/%Y}",
               dt_ex_social=f"{ex:%d/%m/%Y}", num_ord=str(int(t[2]) + 1), nat_livr=t[3], cod_plan_ref=c[22],
               ind_grande_porte=c[15], ind_centralizada=c[20],
               regime={"1": "Lucro Real", "2": "Lucro Presumido"}.get(c[22], ""))
    pl = {c for _, c, _ in e.enc if e.contas.get(c, {}).get("nat") == "03"}
    if len(pl) == 1:                         # a mesma conta que recebeu o resultado no ano anterior
        emp["conta_resultado"] = pl.pop()
    if len(e.i350) > 1:
        emp["encerramento"] = "trimestral"
    contas = [(x["cod"], x["nome"], x["nat"], x["tipo"], x["sup"], x["ref"][0][1] if x["ref"] else "", "") for x in e.contas.values()]
    sal = [(k[0], k[1], abs(v[3]) / 100, "D" if v[3] > 0 else "C") for k, v in e.periodos[-1]["saldos"].items() if v[3]]
    sig = []
    for _, s in e.assin:
        v = ler_dma(s[10])
        sig.append((s[1], s[2], s[4], s[3], s[5], s[8], s[6], s[7], s[9], v, s[11]))
    entrada.gravar(a.saida, dict(empresa=entrada.empresa_padrao(emp), contas=contas, saldos_iniciais=sal,
                                 centros_custo=list(e.ccustos.items()), signatarios=sig))
    andamento(a.saida)
    print(f"Planilha criada: {a.saida}\n  {len(contas)} contas, {len(sal)} saldos de abertura em {ini:%d/%m/%Y}, livro nº {emp['num_ord']}")
    if sum(v[3] for v in e.periodos[-1]["saldos"].values()):
        print("  ATENÇÃO: os saldos finais da ECD anterior não fecham")
    multi = [x["cod"] for x in e.contas.values() if len(x["ref"]) > 1]
    if multi:
        print(f"  ATENÇÃO: {len(multi)} conta(s) tinham mais de uma conta referencial por centro de custo; ficou só a primeira: {', '.join(multi[:10])}")
    for r, nome in (("0150", "participantes"), ("I053", "subcontas"), ("I075", "históricos padronizados"), ("J210", "DLPA/DMPL"),
                    ("J800", "anexos/notas explicativas"), ("J935", "auditores"), ("0020", "filiais descentralizadas"), ("0007", None)):
        if nome and e.contagem[r]:
            print(f"  ATENÇÃO: a ECD anterior tem {nome} ({r}), que a planilha não carrega")
    if any(x[0] != "00" for x in e.inscr):
        print("  ATENÇÃO: a ECD anterior tem inscrição em outra entidade (0007), que a planilha não carrega")
    print("  Confirme se regime, signatários e certidão do CRC continuam valendo. Depois rode 'pendencias'.")


def cmd_preencher(a):
    """Leva CSVs já convertidos para a planilha. Substitui a aba, ou acrescenta com --acrescentar."""
    import openpyxl
    novos, atual = entrada.ler(a.pasta), entrada.ler(a.entrada)
    if novos["_problemas"]:
        raise ErroEntrada("nada foi gravado:\n  - " + "\n  - ".join(m for _, m in novos["_problemas"][:30]))
    abas = [t for t in entrada.ABAS if novos[t]]
    if not abas:
        raise ErroEntrada(f"nenhum CSV com dados em {a.pasta} (nomes aceitos: {', '.join(entrada.ABAS)})")
    wb = openpyxl.load_workbook(a.entrada); antiga = entrada.INICIO not in wb.sheetnames
    fx = painel.formulas_do_usuario(wb)
    if fx:
        raise ErroEntrada(f"há fórmulas nos dados da planilha ({', '.join(fx[:5])}); cole como valores antes, para não perder o resultado")
    for t in abas:
        if t == "empresa":                   # campo a campo: só muda o que veio
            v = {x["campo"]: x["valor"] for x in atual[t]} | {x["campo"]: x["valor"] for x in novos[t]}
            atual[t] = [dict(campo=k, valor=y) for k, y in v.items()]
        elif a.acrescentar:
            if t == "lancamentos":
                rep = {str(x.get("numero")) for x in atual[t]} & {str(x.get("numero")) for x in novos[t]}
                if rep:
                    raise ErroEntrada(f"{len(rep)} número(s) de lançamento já existem na planilha ({', '.join(sorted(rep)[:8])}). "
                                      "São repetidos, ou a numeração recomeça a cada mês? Nada foi gravado")
            atual[t] += novos[t]
        else:
            atual[t] = novos[t]
    so = None if antiga else set(abas) | ({"saldos_iniciais", "lancamentos"} if "contas" in abas else set())
    entrada.gravar(a.entrada, atual, so)
    et = andamento(a.entrada)
    print("Planilha atualizada: " + ", ".join(f"{entrada.TITULOS[t][0]} ({len(novos[t])} linha(s){' acrescentadas' if a.acrescentar and t != 'empresa' else ''})" for t in abas) + "\n")
    P.imprimir(et)


def cmd_pendencias(a):
    return P.imprimir(andamento(a.entrada))


def cmd_gerar(a):
    L = G.carregar(a.entrada); dre = {}
    if a.encerrar:
        L.conta_res = a.encerrar
    et = P.avaliar(L, bool(a.anterior))
    if any(e.bloqueia for e in et):
        P.imprimir(et)
        raise ErroEntrada("arquivo NÃO gerado: resolva as pendências acima")
    if a.anterior:
        e = analisar(a.anterior, Rel())
        ant = {k: v[3] for k, v in e.periodos[-1]["saldos"].items() if v[3]}
        if not L.ini:
            fora = [k[0] for k in ant if k[0] not in L.contas or L.contas[k[0]]["tipo"] != "A"]
            if fora:
                raise ErroEntrada("contas com saldo na ECD anterior que não estão no plano atual: " + ", ".join(fora[:20]))
            L.ini = ant; L.avisos.append(f"saldos iniciais vindos da ECD anterior ({len(ant)} contas)")
        else:
            dif = [(k, ant.get(k, 0), L.ini.get(k, 0)) for k in sorted(set(ant) | set(L.ini)) if ant.get(k, 0) != L.ini.get(k, 0)]
            if dif:
                raise ErroEntrada(f"{len(dif)} conta(s) com abertura diferente do fechamento da ECD anterior:\n  - " +
                                  "\n  - ".join(f"{k[0]}: anterior {brl(x)} {'D' if x > 0 else 'C'}, atual {brl(y)} {'D' if y > 0 else 'C'}" for k, x, y in dif[:30]))
        if e.dem:
            dre = {l["cod"]: l["fin"] for l in e.dem[-1]["dre"]}
    tem_e = any(l["tipo"] == "E" for l in L.lctos)
    if a.encerrar or (L.conta_res and not tem_e and L.dt_ini <= L.dt_ex <= L.dt_fin):
        datas = {L.dt_ex}
        if a.trimestral or str(L.emp["encerramento"]).strip().lower().startswith("t"):
            datas |= {b for _, b in G.meses(L.dt_ini, L.dt_fin) if b.month % 3 == 0}
        G.encerrar(L, L.conta_res, {d for d in datas if L.dt_ini <= d <= L.dt_fin})
    regs = G.montar(L, a.so_movimentadas, dre)
    G.salvar(regs, a.saida)
    print(f"Arquivo gerado: {a.saida} ({len(regs)} linhas, {len(L.lctos)} lançamentos)")
    for x in L.avisos:
        print("  -", x)
    rel = Rel(); analisar(a.saida, rel); imprimir(rel)
    return 1 if rel.n("ERRO") else 0


def cmd_validar(a):
    rel = Rel(); e = analisar(a.arquivo, rel)
    if e.c0:
        print(f"{e.c0[4]} | CNPJ {e.c0[5]} | {e.c0[2]} a {e.c0[3]} | {sum(e.contagem.values())} linhas, {e.n_lcto} lançamentos, {len(e.contas)} contas")
    imprimir(rel, a.limite)
    if a.json:
        json.dump(rel.itens, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"Lista completa em {a.json}")
    return 1 if rel.n("ERRO") else 0


def cmd_resumo(a):
    e = analisar(a.arquivo, Rel()); c = e.c0
    if not c:
        raise ErroEntrada("arquivo sem registro 0000")
    print(f"{c[4]} | CNPJ {c[5]} | {c[2]} a {c[3]} | {'SUBSTITUTA' if c[13] == '1' else 'original'} | plano referencial {c[22] or 'não informado'}")
    if e.i030:
        print(f"Livro {e.i030[3]} nº {e.i030[2]}")
    print(f"{len(e.contas)} contas ({sum(1 for x in e.contas.values() if x['tipo'] == 'A')} analíticas), {e.n_lcto} lançamentos, {e.n_part} partidas")
    print("\nMovimento mensal")
    for p in e.periodos:
        print(f"  {p['fin']:%m/%Y}  débitos {brl(sum(v[1] for v in p['saldos'].values())):>18}  créditos {brl(sum(v[2] for v in p['saldos'].values())):>18}")
    for d in e.dem:
        for t, ls in (("BALANÇO PATRIMONIAL (final)", d["bp"]), ("DRE", d["dre"])):
            print(f"\n{t} em {d['fin']:%d/%m/%Y}")
            for l in ls:
                print(f"  {'  ' * l['nivel']}{l['desc'][:46]:<{60 - 2 * l['nivel']}}{brl(l['fin']):>18} {'D' if l['fin'] > 0 else 'C'}")
    print("\nSignatários: " + "; ".join(f"{s[1]} ({s[3]}{', responsável' if s[11] == 'S' else ''})" for _, s in e.assin))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("modelo"); x.add_argument("saida"); x.add_argument("--exemplo", action="store_true"); x.set_defaults(f=cmd_modelo)
    x = s.add_parser("aproveitar"); x.add_argument("arquivo"); x.add_argument("saida"); x.set_defaults(f=cmd_aproveitar)
    x = s.add_parser("preencher"); x.add_argument("entrada"); x.add_argument("pasta"); x.add_argument("--acrescentar", action="store_true"); x.set_defaults(f=cmd_preencher)
    x = s.add_parser("pendencias"); x.add_argument("entrada"); x.set_defaults(f=cmd_pendencias)
    x = s.add_parser("gerar"); x.add_argument("entrada"); x.add_argument("saida"); x.add_argument("--encerrar", metavar="CONTA_PL")
    x.add_argument("--trimestral", action="store_true"); x.add_argument("--so-movimentadas", action="store_true")
    x.add_argument("--anterior", metavar="ECD"); x.set_defaults(f=cmd_gerar)
    x = s.add_parser("validar"); x.add_argument("arquivo"); x.add_argument("--json"); x.add_argument("--limite", type=int, default=8); x.set_defaults(f=cmd_validar)
    x = s.add_parser("resumo"); x.add_argument("arquivo"); x.set_defaults(f=cmd_resumo)
    a = p.parse_args()
    try:
        sys.exit(a.f(a) or 0)
    except (ErroEntrada, FileNotFoundError) as e:
        print(f"PAROU: {e}", file=sys.stderr); sys.exit(2)


if __name__ == "__main__":
    main()
