#!/usr/bin/env python3
"""Controlla cookies.csv prima della pubblicazione.

Uso:  python3 scripts/validate.py [file.csv]
Esce con codice 1 se trova errori (il controllo su GitHub fallisce).
Gli avvisi non bloccano: servono a ricontrollare a occhio.
"""
import csv
import re
import sys

HEADER = ['match', 'name', 'domain', 'category', 'provider', 'description']
MATCHES = {'exact', 'prefix', 'contains', 'regex', 'domain'}
CATEGORIES = {'necessary', 'analytics', 'marketing'}
NAME_RE = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z/]{1,120}$")
DOMAIN_RE = re.compile(r'^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$')


def php_regex_to_python(pattern):
    """'/^_ga(_.*)?$/i' -> re compilato (approssima PCRE)."""
    m = re.match(r'^(.)(.*)\1([imsxu]*)$', pattern, re.S)
    if not m:
        raise ValueError('manca il delimitatore, es. /^_ga/')
    flags = 0
    for f in m.group(3):
        flags |= {'i': re.I, 'm': re.M, 's': re.S, 'x': re.X, 'u': 0}[f]
    return re.compile(m.group(2), flags)


def main(path):
    errors, warnings = [], []
    with open(path, newline='', encoding='utf-8') as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if header != HEADER:
            print(f'ERRORE: intestazione deve essere {",".join(HEADER)}')
            return 1
        rows = [(n, r) for n, r in enumerate(reader, start=2)]

    seen = {}
    exact_cat = {}
    prefixes = []
    for line, r in rows:
        where = f'riga {line}'
        if len(r) != len(HEADER):
            errors.append(f'{where}: {len(r)} colonne invece di {len(HEADER)}')
            continue
        match, name, domain, category, provider, _desc = (c.strip() for c in r)
        if r != [c.strip() for c in r]:
            errors.append(f'{where}: spazi all’inizio o alla fine di una cella')
        if match not in MATCHES:
            errors.append(f'{where}: match "{match}" non valido (usa {", ".join(sorted(MATCHES))})')
            continue
        if category not in CATEGORIES:
            errors.append(f'{where}: categoria "{category}" non valida (usa {", ".join(sorted(CATEGORIES))})')
        if not provider:
            warnings.append(f'{where}: provider vuoto')
        if domain and not DOMAIN_RE.match(domain):
            errors.append(f'{where}: dominio "{domain}" non valido (minuscolo, senza http:// né punto iniziale)')

        if match == 'domain':
            if name:
                errors.append(f'{where}: con match=domain il nome va lasciato vuoto')
            if not domain:
                errors.append(f'{where}: con match=domain serve il dominio')
        elif not name:
            errors.append(f'{where}: nome vuoto')
        elif match == 'regex':
            try:
                php_regex_to_python(name)
            except (ValueError, re.error) as exc:
                errors.append(f'{where}: regex non valida: {exc}')
        elif not NAME_RE.match(name):
            errors.append(f'{where}: nome "{name}" contiene caratteri non ammessi in un cookie')

        if match == 'prefix' and len(name) < 3:
            warnings.append(f'{where}: prefisso "{name}" molto corto, rischia di prendere cookie di altri')
        if match == 'exact' and re.search(r'[0-9a-f]{16,}', name.lower()):
            warnings.append(f'{where}: "{name}" sembra contenere un codice univoco del sito: forse va usato come prefix')

        key = (match, name.lower(), domain.lower())
        if key in seen:
            errors.append(f'{where}: doppione della riga {seen[key]}')
        else:
            seen[key] = line

        if match == 'exact':
            prev = exact_cat.get(name.lower())
            if prev and prev[0] != category:
                errors.append(f'{where}: "{name}" è già {prev[0]} alla riga {prev[1]}, qui è {category}')
            exact_cat.setdefault(name.lower(), (category, line))
        if match == 'prefix':
            prefixes.append((name.lower(), category, line))

    # un nome esatto coperto da un prefisso di altra categoria: lecito, ma da guardare
    for name, (cat, line) in exact_cat.items():
        for p, pcat, pline in prefixes:
            if name.startswith(p) and pcat != cat:
                warnings.append(f'riga {line}: "{name}" ({cat}) inizia anche con il prefisso "{p}" ({pcat}, riga {pline})')

    for w in warnings:
        print('avviso:', w)
    for e in errors:
        print('ERRORE:', e)
    print(f'{len(rows)} regole, {len(errors)} errori, {len(warnings)} avvisi')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'cookies.csv'))
