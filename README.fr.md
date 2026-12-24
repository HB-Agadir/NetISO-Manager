# NetISO Manager

<img src="icon.png" alt="NetISO Manager" width="128">

[English](README.md) | Français

**Gérez et jouez à votre bibliothèque de jeux Xbox 360 stockée sur votre PC, par votre réseau local.** Agrandissez l'espace de votre console sans remplir son disque dur interne. Pour les consoles RGH/JTAG et le tableau de bord Aurora.

Vos jeux restent sur le PC. Ils apparaissent dans Aurora comme des jeux installés, avec leurs jaquettes, et se lancent par le réseau. Ou cliquez sur **Jouer** dans l'application : le jeu démarre sur la télé.

**[Télécharger la dernière version](https://github.com/HB-Agadir/NetISO-Manager/releases/latest)** · Gratuit et open source (GPL-3.0) · [Soutenir le projet sur Ko-fi](https://ko-fi.com/x360remap)

**La vidéo de 2 minutes (en anglais) :**

[![Voir la vidéo de NetISO Manager sur YouTube](https://i.ytimg.com/vi/OpM56HxGazg/maxresdefault.jpg)](https://www.youtube.com/watch?v=OpM56HxGazg)

![La page jeux : votre bibliothèque sur une étagère, Jouer et les actions](docs/screenshots/2.2.0/games.png)

## Ce que vous pouvez faire

**Jouer depuis le PC**
- Fichiers ISO, dossiers de jeu extraits, jeux Games on Demand et XBLA, depuis n'importe quel dossier du PC. Rien n'est converti ni copié sur la console.
- Une tuile par jeu dans Aurora, avec sa jaquette. Les jeux à plusieurs disques ont une seule tuile et un choix de disque.
- **Jouer** dans l'application : le jeu démarre sur la console, lu depuis le PC.
- Environ deux fois la vitesse de lecture du NetISO d'origine (8,9 Mo/s mesurés contre 4,1).
- Votre bibliothèque sur une étagère, avec six styles animés, ou en grille ou en liste.

![Les six styles de l'étagère](docs/screenshots/2.2.0/shelf-styles.png)

**Voir et entretenir la console**

![La page console : stockage, plugins, mises à jour et DLC](docs/screenshots/2.2.0/console.png)

- L'espace libre du disque dur et de chaque clé ou disque USB.
- Les plugins DashLaunch, chargés ou non, et un éditeur de `launch.ini`, avec une sauvegarde avant chaque enregistrement.
- **NetISOHub :** une seule case DashLaunch qui charge autant de plugins que vous voulez.
- Les mises à jour qu'Aurora a téléchargées mais pas activées, et les DLC de chaque jeu.
- Installer un jeu sur la console en Games on Demand, sur le disque dur ou un disque USB.
- Sauvegarder tous les DLC de la console sur le PC, chaque fichier vérifié.

![L'éditeur de plugins, dans la page console](docs/screenshots/2.2.0/plugin-editor.png)

**Émulateurs et applications**

![L'aide à l'installation des émulateurs et des applications](docs/screenshots/2.2.0/emulators.png)

- Pas un magasin : l'application connaît une liste de projets de la scène, d'où viennent leurs fichiers et où ils vont sur la console. La plupart s'installent en un clic, depuis la page officielle de l'auteur, avec vérification avant la copie.
- Donnez-lui une archive déjà téléchargée : elle dit ce que c'est et met une application au bon endroit.
- Envoie vos propres jeux dans le dossier que lit l'émulateur. Aucun jeu, BIOS ni clé n'est fourni.

**Capturer**
- Captures d'écran de l'image exacte de la console (PNG 1280x720), clips avec le son, petit aperçu en direct et son en direct sur le PC.

**Pensé pour être simple**
- Une première installation guidée en cinq étapes, chacune cochée seulement quand elle marche vraiment. « Tester mon installation » dit quoi corriger.

![La première installation guidée](docs/screenshots/2.2.0/first-installation.png)

- Trouve la console sur le réseau et suit l'adresse du PC quand la box la change.
- Lance un jeu sur le PC dans l'émulateur Xenia (non fourni) en un clic.
- Interface en français, en anglais, en arabe et en portugais du Brésil.
- Accès à Internet : la recherche de nouvelle version et les émulateurs et applications sur GitHub, le catalogue de la Homebrew App Store de xenosworks, et les jaquettes et mises à jour sur XboxUnity. Rien sur vous n'est envoyé.

## Télécharger

Prenez `NetISOManager-<version>-x64.msi` sur la [page des versions](https://github.com/HB-Agadir/NetISO-Manager/releases/latest). Il installe l'application, le plugin console et le guide. Une fois installée, l'application propose elle-même les versions suivantes.

Windows peut afficher « éditeur inconnu » car l'installateur n'est pas signé : cliquez sur « Informations complémentaires », puis « Exécuter quand même ».

Le guide s'ouvre depuis l'application. Il est aussi dans [docs/Guide_fr.html](docs/Guide_fr.html), [docs/Guide_en.html](docs/Guide_en.html) et [docs/Guide_pt.html](docs/Guide_pt.html).

## Prérequis

- Une Xbox 360 RGH ou JTAG avec DashLaunch et Aurora 0.7b.
- Un PC Windows 64 bits sur le même réseau que la console, en câble si possible.
- Vos propres ISO ou dossiers de jeu, issus de jeux que vous possédez.
- Pour lancer depuis les sources : Python 3 et PySide6 (`pip install PySide6-Essentials`).

## Démarrage rapide

L'application vous guide dans ces étapes à sa première ouverture.

1. Installez et ouvrez NetISO Manager.
2. Ajoutez les dossiers qui contiennent vos jeux.
3. Entrez l'adresse IP de la console (ou cliquez sur Chercher), avec Aurora ouvert sur la console.
4. Dans la page console, cliquez sur « Installer le plugin sur la console » puis éteignez complètement la console et rallumez-la : quitter Aurora ne recharge pas les plugins. À faire une seule fois.
5. Cliquez sur « Synchroniser avec Aurora ».
6. Dans Aurora, ajoutez `Hdd1:\NetISO` aux chemins de scan des jeux avec une profondeur d'au moins 2, puis lancez un scan. À faire une seule fois.
7. Lancez un jeu depuis Aurora, ou cliquez sur Jouer dans l'application.

Gardez l'application ouverte pendant que vous jouez : c'est elle qui sert les jeux. PC éteint, les jeux installés sur la console marchent toujours ; les tuiles du PC restent visibles mais ne se lancent pas.

### Configurer la console à la main

Si vous préférez ne pas utiliser le bouton d'installation : copiez `app/plugin/NetISO.xex` sur la console (par exemple `Hdd1:\Apps\`), créez à côté `NetISO.xex.txt` qui contient seulement l'adresse IP du PC, et ajoutez le plugin dans une case libre de la section `[Plugins]` de `launch.ini` :

```
plugin4 = Hdd:\Apps\NetISO.xex
```

## Fonctionnement

Le plugin `NetISO.xex` sait présenter un jeu stocké sur le PC comme un disque dans le lecteur. NetISO Manager fait le reste :

- chaque tuile est un petit lanceur (`stub/`) qui porte le Title ID du jeu, ce qui permet à Aurora de le reconnaître ;
- au lancement, il demande au plugin de monter le jeu, attend que le disque soit lisible, puis le démarre ;
- le serveur intégré (`app/netiso_server.py`) parle le protocole du serveur NetISO d'origine, et présente les dossiers, les Games on Demand et les paquets XBLA comme des disques, à la volée.

Les détails techniques, y compris les obstacles rencontrés, sont dans [docs/NOTES_TECHNIQUES.md](docs/NOTES_TECHNIQUES.md). Ce qui change à chaque version est dans [CHANGELOG.md](CHANGELOG.md) (en anglais).

## Limites connues

- Le port TCP 4323 est imposé par le plugin. Si un autre programme l'occupe (un antivirus par exemple), le serveur ne peut pas démarrer.
- La vitesse est limitée par le port Ethernet 100 Mbit/s de la console.
- L'aperçu en direct est petit (320x180, 15 images par seconde) : il sert à voir l'écran depuis le PC, pas à jouer.
- Une mise à jour téléchargée par Aurora doit être activée dans Aurora. La console peut quand même refuser de l'appliquer : sur la console de test, la mise à jour 17 de Call of Duty: Advanced Warfare a été ignorée, depuis le PC comme depuis le disque dur.
- Le disque d'un jeu à plusieurs disques se choisit au lancement. Changer de disque sans quitter le jeu n'est pas possible.
- Testé sur une seule console : Trinity, tableau de bord 17559, Aurora 0.7b.2.

## Compiler

`app/stub.xex` est fourni compilé. Pour recompiler le lanceur : Visual Studio avec le SDK Xbox 360, configuration `Release Retail | Xbox 360`, et la bibliothèque xkelib. Adaptez le chemin de xkelib dans `stub/stub.vcxproj` (propriété `XkelibDir`).

`build_msi.bat` crée `dist\NetISOManager-<version>-x64.msi` avec PyInstaller et WiX 5. L'installateur met l'application dans `Program Files`, crée les raccourcis et ajoute une règle de pare-feu limitée à ce programme, au port TCP 4323, aux réseaux privés et au sous-réseau local. `build_exe.bat` produit à la place un seul exécutable portable.

## Tests

```
python -m unittest discover -s app/tests
```

## Soutenir le projet

NetISO Manager est gratuit et le restera. S'il vous est utile, vous pouvez soutenir son développement : **[ko-fi.com/x360remap](https://ko-fi.com/x360remap)**

Du même auteur : [X360Remap](https://github.com/HB-Agadir/X360Remap).

## Remerciements

NetISO Manager rend plus simple le travail d'autres personnes. Il n'existerait pas sans eux.

- **cOz**, auteur du plugin NetISO et de DashLaunch. C'est son plugin qui fait croire à la console qu'un disque est dans le lecteur : tout le reste repose dessus. Merci aussi à ceux qu'il remercie lui-même dans son fichier d'origine : SpkLeader, Swizzy, Phoenix, vgcrepairs, Team Xecuter, RF1911 et tydye.
- **ConfusionRS**, pour la distribution de NetISO adaptée à Aurora 0.7b, qui a fait connaître et fonctionner cette méthode sur les consoles d'aujourd'hui.
- **tuxuser**, pour `netiso-srv`, le serveur libre dont le code a servi de référence pour le protocole.
- **muradbu**, pour le projet `netiso`, qui a montré l'idée d'un lanceur par jeu reconnu par Aurora.
- **Team Phoenix**, pour Aurora, son système de scripts et son serveur web, utilisés ici pour nettoyer la liste des jeux, lire les mises à jour et lancer les jeux.
- **iliazeus**, pour [iso2god-rs](https://github.com/iliazeus/iso2god-rs) (licence MIT) : l'installation en Games on Demand le suit octet pour octet. Sa licence est fournie dans `app/plugin/`.
- **XboxUnity**, pour les jaquettes et la liste des mises à jour.
- **xenosworks**, pour le catalogue signé de la [Homebrew App Store](https://github.com/xenosworks/homebrew-app-store) (licence MIT), lu par la page des émulateurs et applications, et les auteurs de tous les projets qui y figurent.
- L'équipe **Xenia**, pour l'émulateur que l'application peut lancer, et pour sa documentation des formats graphiques de la console, utilisée par les captures et les clips.
- **Warranty Voider (zeroKilo)** et **SaveEditors**, pour XEXLoaderWV, et l'équipe **Ghidra** : les outils qui ont permis de comprendre comment parler au plugin.
- Les auteurs de **xkelib**, utilisée pour compiler le lanceur et les modules console.
- **Qt for Python (PySide6)**, **PyInstaller** et **WiX**, pour la fenêtre, l'exécutable et l'installateur.
- La communauté **ConsoleMods**, pour sa documentation.

NetISO Manager n'est affilié à aucun d'eux.

**À propos du plugin fourni.** `app/plugin/NetISO.xex` est le NetISO 1.0 de cOz, inclus exactement tel qu'il l'a publié, avec son fichier d'origine (`app/plugin/NetISO-README-cOz.txt`). Il est fourni pour une seule raison : le lanceur ne marche qu'avec cette version précise, et demander aux débutants de trouver le bon fichier ailleurs était le principal obstacle pour commencer. Il reste entièrement son travail. Si cOz ou toute personne qui en détient les droits préfère qu'il ne soit pas distribué ici, ouvrez une issue et il sera retiré.

## Licence

NetISO Manager est publié sous la licence GNU GPL version 3 : voir le fichier `LICENSE`. Vous pouvez l'utiliser, le modifier et le redistribuer, à condition de garder cette licence et de publier vos sources.
