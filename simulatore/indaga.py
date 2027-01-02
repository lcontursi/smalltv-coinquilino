"""Prova le indagini sui guasti finti con Claude vero: trova la causa? quanto costa? quanto ci mette?

    python simulatore/indaga.py --chiave FILE [caso ...]

La chiave si legge dal file, o da ANTHROPIC_API_KEY. Ogni caso e' una chiamata a pagamento. La casa e' inventata.
"""
import argparse
import os
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [QUI, os.path.join(os.path.dirname(QUI), "apps", "coinquilino")]

from claude_code import IndagineClaudeCode  # noqa: E402
from guasti import CASI, CasaGuasta, giudica  # noqa: E402
from indagine import MODELLO, PREZZI, Indagine, NonRiuscita, chiama  # noqa: E402


def leggi_chiave(file=None):
    if not file:
        return os.environ.get("ANTHROPIC_API_KEY", "").strip()
    with open(file, encoding="utf-8-sig") as f:
        return f.read().strip()


def main():
    p = argparse.ArgumentParser(description="Le indagini sui guasti finti, con Claude vero")
    p.add_argument("casi", nargs="*", help=f"quali: {', '.join(CASI)}. Se mancano, tutti")
    p.add_argument("--chiave", metavar="FILE", help="un file, fuori dal progetto, con dentro solo la chiave")
    p.add_argument("--modello", default=MODELLO, choices=PREZZI)
    p.add_argument("--claude-code", action="store_true", help="le fa Claude Code su questo PC, senza riserva")
    a = p.parse_args()
    if sconosciuti := set(a.casi) - set(CASI):
        p.error(f"casi sconosciuti: {', '.join(sorted(sconosciuti))}")
    chiave = "" if a.claude_code else leggi_chiave(a.chiave)
    if not chiave and not a.claude_code:
        p.error("serve la chiave di Claude: --chiave FILE, oppure ANTHROPIC_API_KEY")
    totale = giuste = 0
    casi = a.casi or list(CASI)
    for caso in casi:
        i = (IndagineClaudeCode(CasaGuasta(caso), modello=a.modello) if a.claude_code else
             Indagine(CasaGuasta(caso), chiama(chiave), modello=a.modello))
        print(f"\n=== {caso}: {CASI[caso]['domanda']}", flush=True)
        try:
            e = i.chiedi(CASI[caso]["domanda"])
        except NonRiuscita as x:
            print(f"NON RIUSCITA: {x} ({i.costo:.4f} $)")
            totale += i.costo
            continue
        bene, manca = giudica(caso, e)
        giuste, totale = giuste + bene, totale + e["costo"]
        token = getattr(i, "token", "abbonamento")
        for q in e["letture"]:
            print(f"  {q['strumento']} {q['dati']} -> {q['caratteri']} caratteri{' ERRORE' if q['errore'] else ''}")
        print(f"{'GIUSTA' if bene else 'DA GUARDARE: ' + ', '.join(manca)} | {e['giri']} giri, {e['secondi']:.0f} s, "
              f"{e['costo']:.4f} $ | {token}\nBREVE: {e['breve']}\n{e['resoconto']}", flush=True)
    print(f"\n{giuste} su {len(casi)}, {totale:.4f} $ in tutto")


if __name__ == "__main__":
    main()
