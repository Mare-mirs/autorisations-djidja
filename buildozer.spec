[app]
title = Autorisations Mairie Djidja
package.name = autorisationsmairiedjidja
package.domain = org.mairie.djidja
source.dir = .
source.include_exts = py,kv,png,jpg,ico,docx,json,txt,md,ttf,atlas
version = 0.4.0

requirements = python3,kivy==2.2.1,kivymd==1.1.1,python-docx==1.1.2,segno,lxml,pillow,typing_extensions,pyjnius,android

icon.filename = %(source.dir)s/assets/icone.png
presplash.filename = %(source.dir)s/assets/presplash.png
android.presplash_color = #0F4D2E

orientation = portrait
fullscreen = 0

android.minapi = 21
android.api = 33
android.ndk = 25b
android.ndk_api = 21
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.enable_androidx = True

p4a.branch = v2023.09.16

[buildozer]
log_level = 2
warn_on_root = 1
