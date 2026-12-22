#!/usr/bin/env python3
"""Importa in cookies.csv gli export caricati nella cartella nuovi/.

Lo esegue GitHub da solo (vedi .github/workflows/importa.yml) quando carichi un CSV in nuovi/.
- le righe nuove vanno in fondo a cookies.csv;
- quelle già presenti con la stessa categoria vengono saltate;
- quelle già presenti con un'altra categoria finiscono in nuovi/conflitti-<file>.csv: decidi tu;
- l'export importato viene cancellato.
"""
import csv
import glob
import os

HEADER = ['match', 'name', 'domain', 'category', 'provider', 'description']
LIB = 'cookies.csv'


def key(r):
    return (r['match'].strip(), r['name'].strip().lower(), r['domain'].strip().lower())


def summary(text):
    print(text)
    path = os.environ.get('GITHUB_STEP_SUMMARY')
    if path:
        with open(path, 'a', encoding='utf-8') as fh:
            fh.write(text + '\n')


def main():
    with open(LIB, newline='', encoding='utf-8') as fh:
        known = {key(r): r for r in csv.DictReader(fh)}

    files = sorted(f for f in glob.glob('nuovi/*.csv') if not os.path.basename(f).startswith('conflitti-'))
    if not files:
        summary('Nessun export da importare.')
        return 0

    added = []
    for path in files:
        with open(path, newline='', encoding='utf-8-sig') as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames != HEADER:
                summary(f'**{path}**: colonne sbagliate, servono `{",".join(HEADER)}`. File lasciato dov’è.')
                continue
            rows = [{k: (r.get(k) or '').strip() for k in HEADER} for r in reader]

        new, same, conflicts = [], 0, []
        for r in rows:
            k = key(r)
            if k in known:
                if known[k]['category'] == r['category']:
                    same += 1
                else:
                    conflicts.append(dict(r, description=f'in libreria è {known[k]["category"]}'))
                continue
            known[k] = r
            new.append(r)

        summary(f'### {os.path.basename(path)}\nAggiunte **{len(new)}**, già presenti {same}, in conflitto {len(conflicts)}.')
        for r in new:
            summary(f'- `{r["name"] or r["domain"]}` ({r["match"]}) → {r["category"]} · {r["provider"]}')
        if conflicts:
            out = os.path.join('nuovi', 'conflitti-' + os.path.basename(path))
            with open(out, 'w', newline='', encoding='utf-8') as fh:
                w = csv.DictWriter(fh, fieldnames=HEADER, lineterminator='\n')
                w.writeheader()
                w.writerows(conflicts)
            summary(f'Conflitti salvati in `{out}`: correggi a mano cookies.csv se serve, poi cancella il file.')
        added.extend(new)
        os.remove(path)

    if added:
        with open(LIB, 'a', newline='', encoding='utf-8') as fh:
            csv.DictWriter(fh, fieldnames=HEADER, lineterminator='\n').writerows(added)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
