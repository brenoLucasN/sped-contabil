#!/usr/bin/env python3
"""SPED Fiscal (EFD ICMS/IPI): códigos de item.

  python efd.py exemplo PASTA
  python efd.py conferir conferencia.xlsx [--efd EFD.txt] [--xml PASTA_OU_ZIP] [--cadastro produtos.csv] [--cnpj CNPJ]
  python efd.py corrigir EFD.txt conferencia.xlsx EFD_corrigida.txt [--retificadora]
  python efd.py validar EFD.txt [--exigir-0221]
"""
import argparse
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arquivo
import notas as N
import planilha
from arquivo import Erro
from conferir import Conferencia
from corrigir import Corretor
from validar import imprimir, validar


def cmd_conferir(a):
    if os.path.exists(a.saida):
        raise Erro(f"{a.saida} já existe; escolha outro nome para não perder decisões já tomadas")
    if not a.efd and not a.xml:
        raise Erro("informe a EFD, os XML das notas ou os dois")
    if not a.efd and not a.cadastro:
        raise Erro("sem a EFD, é preciso o cadastro de produtos para comparar com as notas")
    e = arquivo.ler(a.efd) if a.efd else None
    ns, av = N.ler_xml(a.xml) if a.xml else ([], [])
    cad = N.ler_cadastro(a.cadastro) if a.cadastro else []
    cnpj = re.sub(r"[^0-9A-Za-z]", "", a.cnpj or "").upper() or (e.cnpj if e else N.cnpj_provavel(ns))
    if e:
        fora = [n for n in ns if n["data"] and not e.ini <= n["data"] <= e.fin]
        if fora:
            av.append(f"{len(fora)} nota(s) com data fora do período da EFD também foram comparadas")
    c = Conferencia(e, ns, cad, cnpj)
    if c.alheias:
        av.append(f"{c.alheias} nota(s) não são desse CNPJ ({cnpj}) e foram ignoradas")
    if c.explicados:
        av.append(f"{len(c.explicados)} código(s) já estão explicados na EFD por 0205 ou 0221: {', '.join(c.explicados[:6])}")
    if c.so_vendidos:
        av.append(f"{c.so_vendidos} código(s) vendidos não aparecem no 0200. É normal em nota própria, mas sem o cadastro de produtos não dá para conferir se estão certos")
    planilha.gravar(a.saida, c)
    for x in av:
        print("AVISO:", x)
    print(f"CNPJ {cnpj}. Planilha criada: {a.saida}")
    tipos = {}
    for x in c.achados:
        tipos.setdefault((x["sev"], x["tipo"]), []).append(x)
    for (s, t), l in sorted(tipos.items(), key=lambda x: (x[0][0] != "ERRO", x[0][1])):
        print(f"\n[{s}] {t}: {len(l)}")
        for x in l[:a.limite]:
            print(f"   {x['cod']} {x['desc'][:40]} -> {x['alvo'] or '?'} {x['alvo_desc'][:30]} | {x['conf'] or '-'} | {x['motivo']} | sugestão: {x['acao'] or 'decidir'}{f" x{x['qtd']:g}" if x['qtd'] else ''}")
        if len(l) > a.limite:
            print(f"   ... e mais {len(l) - a.limite}")
    if c.atomicos:
        emb = [x for x in c.atomicos if x["qtd"] != 1]
        print(f"\nItens de revenda sem 0221: {len(c.atomicos)} ({len(emb)} parecem embalagem)")
    n = sum(1 for x in c.regras if x["sev"] == "ERRO")
    print(f"\nTOTAL: {len(c.achados)} divergência(s), {n} erro(s) de regra na EFD")


def cmd_corrigir(a):
    if os.path.abspath(a.efd) == os.path.abspath(a.saida) or os.path.exists(a.saida):
        raise Erro("o arquivo de saída já existe; o original nunca é sobrescrito")
    e = arquivo.ler(a.efd); c = Corretor(e, planilha.ler(a.planilha))
    antes = sum(1 for x in validar(e) if x["sev"] == "ERRO")
    c.aplicar()
    for t, l in (("APLICADO", c.feito), ("NÃO APLICADO", c.nao), ("ACERTAR NO SISTEMA", c.sistema)):
        if l:
            print(f"\n{t}: {len(l)}")
            for x in l[:40]:
                print("   " + x)
            if len(l) > 40:
                print(f"   ... e mais {len(l) - 40}")
    if not c.feito:
        raise Erro("nenhuma decisão para aplicar na EFD; nada foi gravado")
    if a.retificadora:
        e.regs[0][2] = "1"; c.anota("0000", "COD_FIN", "0", "1", "arquivo retificador")
    e.gravar(a.saida)
    rel = os.path.splitext(a.saida)[0] + "_alteracoes.csv"
    with open(rel, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(["Registro", "Campo", "De", "Para", "Motivo"]); w.writerows(c.log)
    print(f"\nArquivo gravado: {a.saida}\nCada alteração está em {rel} ({len(c.log)} linhas)")
    if e.assinada:
        print("O original estava assinado: a assinatura não vale para o corrigido, que precisa ser assinado de novo.")
    if c.pend:
        print(f"Sem decisão na planilha: {c.pend} linha(s)")
    print(f"Erros de regra: {antes} antes"); n = imprimir(validar(arquivo.ler(a.saida)))
    return 1 if n else 0


def cmd_validar(a):
    e = arquivo.ler(a.arquivo)
    print(f"{e.nome} | CNPJ {e.cnpj} | {e.uf} | {e.ini:%d/%m/%Y} a {e.fin:%d/%m/%Y} | leiaute {e.versao} | {len(e.regs)} linhas, {len(e.itens())} itens")
    return 1 if imprimir(validar(e, True if a.exigir_0221 else None)) else 0


def cmd_exemplo(a):
    from exemplo import criar
    criar(a.pasta); print(f"Exemplo fictício criado em {a.pasta}: EFD.txt, produtos.csv e a pasta xml")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("exemplo"); x.add_argument("pasta"); x.set_defaults(f=cmd_exemplo)
    x = s.add_parser("conferir"); x.add_argument("saida"); x.add_argument("--efd"); x.add_argument("--xml"); x.add_argument("--cadastro"); x.add_argument("--cnpj"); x.add_argument("--limite", type=int, default=12); x.set_defaults(f=cmd_conferir)
    x = s.add_parser("corrigir"); x.add_argument("efd"); x.add_argument("planilha"); x.add_argument("saida"); x.add_argument("--retificadora", action="store_true"); x.set_defaults(f=cmd_corrigir)
    x = s.add_parser("validar"); x.add_argument("arquivo"); x.add_argument("--exigir-0221", action="store_true"); x.set_defaults(f=cmd_validar)
    a = p.parse_args()
    try:
        sys.exit(a.f(a) or 0)
    except (Erro, FileNotFoundError, NotADirectoryError) as x:
        print(f"PAROU: {x}", file=sys.stderr); sys.exit(2)


if __name__ == "__main__":
    main()
