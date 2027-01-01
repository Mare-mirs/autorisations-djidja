# QR code de vérification (proposition)

Branche à relire avant de la fusionner.

## Installer
1. Récupérer la branche : `git fetch && git checkout qr-code`
2. `pip install segno`, puis `pytest`
3. Publier `verification.html` sur une adresse **https**.
4. Mettre cette adresse dans `URL_VERIFICATION` (`autorisations/qr.py`).
5. Générer un document d'essai, copier le contenu de `cle_publique_qr.txt`
   entre guillemets dans `const CLES = [...]` de `verification.html`, republier.
6. Reconstruire l'APK, puis scanner un document imprimé.

Sur Android, `cle_publique_qr.txt` est dans le dossier privé de l'application :
il faut l'en extraire (par exemple avec une version de développement et `adb`),
ou ajouter un bouton « Partager la clé » (non inclus).

## Limites
- Le QR code est créé à la génération, donc **avant la signature** : « Document produit par l’application »
  veut dire « produit par l'application », pas « signé par le Maire ou le SE ».
- Les documents déjà délivrés n'ont pas de QR code.
- La page ne sait pas si une autorisation a été annulée.
- Un vrai QR code peut être recopié : toujours comparer avec le papier.
- Réinstaller l'application crée une nouvelle clé. Ajouter la nouvelle clé à la
  liste en gardant l'ancienne.
- Qui possède la clé privée peut fabriquer des QR valides : protéger le téléphone.
- Les informations sont lisibles dans le QR (pas le téléphone du demandeur).
- La signature est écrite en Python simple : à faire relire avant un usage officiel.
- L'APK n'a pas été construit ni testé sur téléphone.
