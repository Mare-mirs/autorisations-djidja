"""Autorisations Mairie de Djidja : générateur d'autorisations officielles.

Le paquet se lit en deux temps :

- les modules « métier » (`modeles`, `moteur`, `stockage`, `verification`,
  `sauvegarde`, `securite`, `noms_benin`) valident une saisie et produisent le
  document Word, sans jamais dépendre de l'interface ;
- `autorisations.interface` est l'application Kivy (Android et ordinateur).
"""
__version__ = "0.3.0"
