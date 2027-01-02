# QR code de vérification

Le téléphone **responsable** garde la clé principale et valide les autres appareils.
La page de vérification ne reçoit que la clé principale **publique**, une seule fois.

## Mise en route (téléphone responsable)
1. Menu → **Appareils et QR code** → **Devenir responsable**.
2. **Copie de secours** (10 chiffres minimum) : la garder hors du téléphone, code à part.
3. **Partager la clé principale (publique)** et la coller dans `const CLES` de la page.

## Ajouter un appareil
1. Sur le nouvel appareil : **Demander la validation**, envoyer le fichier au responsable.
2. Responsable : **Valider un appareil**, comparer le code affiché, **AUTORISER**, renvoyer le fichier.
3. Nouvel appareil : **Ouvrir la validation reçue**.

## Bloquer un appareil perdu
Ajouter son code dans `const BLOQUES` de la page, par exemple `["A1B2-C3D4"]`.
Tous les documents de cet appareil sont alors refusés.

## Limites
- Les documents créés avant la validation restent « non validés » : les refaire.
- Le QR code est créé avant la signature : il prouve que le document vient d'un
  appareil validé, pas que le Maire ou le SE a signé.
- La page ne sait pas si une autorisation a été annulée.
- Un vrai QR code peut être recopié : toujours comparer avec le papier.
- Qui obtient la clé principale peut valider n'importe quel appareil.
- La signature est écrite en Python simple : à faire relire avant un usage officiel.
