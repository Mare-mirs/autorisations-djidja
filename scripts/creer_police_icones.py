"""Crée la police d'icônes réduite de l'application (`assets/fonts/materiel-icones.ttf`).

L'interface utilise une trentaine d'icônes tirées de Material Design Icons
(https://materialdesignicons.com, police sous licence SIL OFL 1.1). Au lieu
d'embarquer la police complète (1,2 Mo) via KivyMD, on n'en garde que les
dessins réellement utilisés (~15 Ko).

Pour la régénérer après avoir ajouté une icône :
    python scripts/creer_police_icones.py <materialdesignicons-webfont.ttf> <icon_definitions.py>

`icon_definitions.py` est la table nom -> code du dépôt KivyMD (version 1.1.1).
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent

# Icônes utilisées par l'interface (noms Material Design Icons)
ICONS = (
    # types de documents
    "coffin", "grave-stone", "party-popper", "layers-triple",
    # formulaires
    "calendar-month", "counter", "menu-down", "close",
    # actions
    "check-bold", "pencil", "content-copy", "share-variant", "broom", "refresh",
    "folder-open", "content-save", "backup-restore", "lock", "lock-open",
    # écrans
    "book-open-variant", "magnify", "delete-outline", "eye-outline",
    "file-document-outline", "phone", "alert", "information-outline",
    "chevron-left", "chevron-right",
)


def extraire_codes(chemin: Path) -> dict:
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Assign) and len(noeud.targets) == 1 \
                and isinstance(noeud.targets[0], ast.Name) and noeud.targets[0].id == "md_icons":
            return ast.literal_eval(noeud.value)
    raise SystemExit("Table md_icons introuvable dans " + str(chemin))


def main() -> None:
    from fontTools import subset

    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    police, definitions = Path(sys.argv[1]), Path(sys.argv[2])
    codes = extraire_codes(definitions)

    manquantes = [n for n in ICONS if n not in codes]
    if manquantes:
        raise SystemExit("Icônes inconnues : " + ", ".join(manquantes))

    sortie = RACINE / "assets" / "fonts" / "materiel-icones.ttf"
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = [1, 2, 3, 4, 6]
    options.drop_tables += ["DSIG"]
    sous_ensemble = subset.Subsetter(options)
    sous_ensemble.populate(unicodes=[ord(codes[n]) for n in ICONS])
    police_chargee = subset.load_font(str(police), options)
    sous_ensemble.subset(police_chargee)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    subset.save_font(police_chargee, str(sortie), options)

    print(f"Écrite : {sortie} ({sortie.stat().st_size // 1024} Ko, {len(ICONS)} icônes)")
    print("Codes (à coller dans interface/icones.py) :")
    for n in ICONS:
        print(f"    {n!r}: 0x{ord(codes[n]):05x},")


if __name__ == "__main__":
    main()
