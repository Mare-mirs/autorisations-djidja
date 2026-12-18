[app]
title = Autorisations Mairie Djidja
package.name = autorisationsmairiedjidja
package.domain = org.mairie.djidja
source.dir = .
source.include_exts = py,kv,png,jpg,ico,docx,json,txt,md,ttf,atlas
version = 0.1.1

# KivyMD 1.1.1 (API utilisée par main.py: Snackbar, MDFlatButton, OneLineListItem)
requirements = python3,kivy==2.2.1,kivymd==1.1.1,python-docx==1.1.2,lxml,pillow,typing_extensions,pyjnius,android

orientation = portrait
fullscreen = 0

# Compatibilité Android (nouveaux + anciens selon appareils)
# minapi 21 = Android 5.0 (large compat). target/ndk api modernes pour Play/nouveaux Android.
android.minapi = 21
android.api = 34
android.ndk_api = 21
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a

# Permissions (anciens Android). Android 10+ utilise scoped storage; l'app écrit dans le stockage privé.
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

# Autoriser requêtes HTTP cleartext non nécessaire (false)
android.enable_androidx = True

# Option utile si besoin de FileProvider pour partage (peut nécessiter ajout manifest template plus tard)
# android.add_resources =

[buildozer]
log_level = 2
warn_on_root = 1
