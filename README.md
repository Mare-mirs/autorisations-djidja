# Version Android — Autorisations Mairie de Djidja

Version Android (Kivy/KivyMD) du générateur d'autorisations.

## Structure (propre / modulaire)

- `main.py` : UI (écran, menus, champs, actions). **Ne contient pas la logique Word.**
- `ui.kv` : layout KivyMD (séparé du Python).
- `modeles.py` : **textes officiels, champs, signataires, références** (à modifier en priorité).
- `moteur.py` : validation + génération du document Word + création du `.json`.
- `stockage.py` : lecture/écriture des métadonnées `.json` (pour recharger/corriger).
- `partage.py` : partage du fichier sur Android (intent / fallback copie).
- `config.py` : chemins/plateforme (Android/desktop), ressource `entete.docx`, dossier sorties.
- `ressources/entete.docx` : modèle Word officiel (en-tête).
- `buildozer.spec` : configuration build APK.

## Fonctionnalités
- 3 autorisations + mode "Les trois ensemble"
- Validation des champs
- Suggestions de saisie fournies par le clavier du téléphone ; aucune suggestion de nom intégrée n’est affichée dans les champs.
- Génération **Word (.docx)** avec l'en-tête officiel
- Sauvegarde `.json` à côté du `.docx` pour **rouvrir et corriger** sans ressaisir
- Partage Android (best effort)

## Correction / reprise d'un document
1. Ouvrir l'app
2. Cliquer l'icône dossier / "Ouvrir un document"
3. Sélectionner le `.docx` ou le `.json` généré
4. Corriger les champs
5. Générer à nouveau (un nouveau fichier est créé)

> Les anciens fichiers sans `.json` ne peuvent pas être re-remplis automatiquement.

## Compatibilité Android (cible)
- `minapi = 21` (Android 5.0+ visé)
- `target api = 34` (Android récents)
- `android.ndk_api = 21`
- Archs : `arm64-v8a` + `armeabi-v7a`

## Build APK (WSL/Linux recommandé)
```bash
python3 -m pip install --user --upgrade buildozer cython virtualenv
cd /mnt/c/Users/<TON_UTILISATEUR>/Desktop/version-android
buildozer -v android debug
```
APK dans `bin/`.

## Limites
- PDF non généré sur Android (Word généré).
- Le partage dépend du build Android (FileProvider). En fallback, copie dans `Download/AutorisationsMairieDjidja`.
