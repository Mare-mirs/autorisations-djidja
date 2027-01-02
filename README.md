# Version Android — Autorisations Mairie de Djidja

Version Android (Kivy/KivyMD) du générateur d'autorisations.

## Structure (propre / modulaire)

- `main.py` : point de départ de l'application.
- `autorisations/interface/` : écrans, dialogues et style (**pas de logique Word**).
- `autorisations/modeles.py` : **textes officiels, champs, signataires, références** (à modifier en priorité).
- `autorisations/moteur.py` : validation + génération du document Word + création du `.json`.
- `autorisations/stockage.py` : lecture/écriture des métadonnées `.json` (pour recharger/corriger).
- `autorisations/partage.py` : partage du fichier sur Android (intent / fallback copie).
- `autorisations/config.py` : chemins/plateforme, ressource `entete.docx`, dossier de sortie.
- `ressources/entete.docx` : modèle Word officiel (en-tête).
- `buildozer.spec` : configuration de construction de l'APK.

## Fonctionnalités
- 3 autorisations + mode "Les trois ensemble"
- Validation des champs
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
- `target api = 33` (Android récents)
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

## QR code et filigrane (version 0.5.0, en essai)

Chaque autorisation générée porte un QR code. Le Maire ou le Secrétaire Exécutif
(ou son délégué) signe comme d'habitude : le QR code ne remplace pas la signature.

Les images ci-dessous viennent d'un essai avec des données **fictives**.

### 1. Le document

Le QR code est placé sous les ampliations, et le logo de la commune apparaît en filigrane.
Le téléphone responsable valide les autres appareils (Menu → Appareils et QR code) : voir LISEZMOI_QR.md.

<img src="docs/images/autorisation-qr.png" alt="Spécimen d'autorisation de retrait de corps avec QR code" width="420">

### 2. QR code reconnu

Le scan ouvre la page de vérification. Il faut comparer les informations affichées
avec le papier, car un vrai QR code peut être recopié sur un autre document.

<img src="docs/images/verification-valide.png" alt="Page de vérification affichant un document reconnu" width="300">

### 3. QR code non reconnu

Si les données ou la signature du QR code ont été modifiées, la page le refuse.

<img src="docs/images/verification-refusee.png" alt="Page de vérification refusant un QR code" width="300">

### Avant utilisation

Le QR code est créé avant la signature : il prouve que le document vient de
l'application, pas qu'il a été signé.

La page `verification.html` doit encore être mise en ligne et configurée : voir
[LISEZMOI_QR.md](LISEZMOI_QR.md). L'annulation d'une autorisation n'est pas gérée.
