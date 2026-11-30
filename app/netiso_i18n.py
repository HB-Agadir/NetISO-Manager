"""Interface texts in French, English and Arabic."""

LANGUAGES = {"fr": "Français", "en": "English", "ar": "العربية"}

_TEXTS = {
    # window
    "folders_frame": ("1. Dossiers contenant vos jeux (ISO ou dossiers de jeu)",
                      "1. Folders containing your games (ISOs or game folders)",
                      "1. المجلدات التي تحتوي على ألعابك (ملفات ISO أو مجلدات ألعاب)"),
    "add_folder": ("Ajouter un dossier...", "Add folder...", "إضافة مجلد..."),
    "remove": ("Retirer", "Remove", "إزالة"),
    "recursive": ("Inclure les sous-dossiers", "Include subfolders", "تضمين المجلدات الفرعية"),
    "refresh": ("Actualiser", "Refresh", "تحديث"),
    "auto_detect": ("Détecter les nouveaux jeux", "Detect new games", "اكتشاف الألعاب الجديدة"),
    "language": ("Langue", "Language", "اللغة"),
    "games_frame": ("2. Jeux détectés", "2. Detected games", "2. الألعاب المكتشفة"),
    "counts": ("{games} jeu(x)   ·   {isos} ISO   ·   {folders} dossier(s) de jeu",
               "{games} game(s)   ·   {isos} ISO   ·   {folders} game folder(s)",
               "{games} لعبة   ·   {isos} ISO   ·   {folders} مجلد ألعاب"),
    "counts_states": ("   ·   {netiso} en NetISO, {console} sur la console",
                      "   ·   {netiso} through NetISO, {console} on the console",
                      "   ·   {netiso} عبر NetISO، {console} على الجهاز"),
    "col_game": ("Jeu", "Game", "اللعبة"),
    "col_state": ("État", "Status", "الحالة"),
    "col_title": ("Title ID", "Title ID", "Title ID"),
    "col_disc": ("Disque", "Disc", "القرص"),
    "role_install": ("installation", "install", "تثبيت"),
    "role_extra": ("contenu", "add-on", "محتوى"),
    "col_size": ("Taille", "Size", "الحجم"),
    "col_folder": ("Fichier", "File", "الملف"),
    "disc_of": ("{disc} sur {count}", "{disc} of {count}", "{disc} من {count}"),
    "next_disc": ("Changer de disque", "Switch disc", "تغيير القرص"),
    "group_discs": ("Une seule tuile par jeu multi-disques", "One tile per multi-disc game",
                    "اختصار واحد للعبة متعددة الأقراص"),
    "disc_selected": ("{name} : le disque {disc} sera lancé", "{name}: disc {disc} will be launched",
                      "{name}: سيتم تشغيل القرص {disc}"),
    "disc_in_use": ("{name} est en cours de jeu : le changement s'appliquera au prochain lancement.",
                    "{name} is being played: the change applies at the next launch.",
                    "{name} قيد اللعب: سيطبق التغيير عند التشغيل القادم."),
    "select_multi_disc": ("Sélectionnez un jeu qui a plusieurs disques.",
                          "Select a game that has several discs.",
                          "اختر لعبة تحتوي على عدة أقراص."),
    "now_playing": ("En cours", "Now playing", "قيد التشغيل"),
    "nothing_playing": ("aucun jeu", "no game", "لا توجد لعبة"),
    "playing_value": ("{name} (disque {disc}) · {rate:.1f} Mo/s",
                      "{name} (disc {disc}) · {rate:.1f} MB/s",
                      "{name} (القرص {disc}) · {rate:.1f} MB/s"),
    "fast_read": ("Chargements rapides (environ 2 fois plus vite)", "Fast loading (about twice as fast)",
                  "تحميل سريع (أسرع بمرتين تقريبا)"),
    "start_with_windows": ("Démarrer avec Windows", "Start with Windows", "التشغيل مع Windows"),
    "view_live": ("En direct", "Live", "مباشر"),
    "view_preset_small15": ("320×180 à 15 i/s (défaut)", "320x180 at 15 fps (default)", "320×180 بمعدل 15 (افتراضي)"),
    "view_preset_small30": ("320×180 à 30 i/s (à tester)", "320x180 at 30 fps (to be tested)", "320×180 بمعدل 30 (للاختبار)"),
    "view_preset_normal": ("426×240 à 15 i/s", "426x240 at 15 fps", "426×240 بمعدل 15"),
    "view_preset_high": ("640×360 à 10 i/s", "640x360 at 10 fps", "640×360 بمعدل 10"),
    "view_preset_cost": ("Coût pour le jeu : {busy} ms par seconde de lecture sur la console ; réseau : {mb} Mo/s",
                         "Cost to the game: {busy} ms per second of reading on the console; network: {mb} MB/s",
                         "كلفة على اللعبة: {busy} ملي ثانية في الثانية؛ الشبكة: {mb} ميغابايت/ث"),
    "view_live_status": ("En direct : {fps} images/s ({size})", "Live: {fps} frames/s ({size})", "مباشر: {fps} إطار/ث ({size})"),
    "view_play_pc": ("Jouer sur le PC : image et son en direct.", "Play on the PC: live picture and sound.", "اللعب على الحاسوب: صورة وصوت مباشران."),
    "view_netiso_hint": ("Un jeu passe par NetISO sur le même réseau 100 Mbit que la vue en direct : si le jeu rame, baisse le préréglage ou coupe le direct.",
                         "A game is streamed through NetISO over the same 100 Mbit link as the live view: if the game stutters, lower the preset or switch the live view off.",
                         "لعبة تعمل عبر NetISO على نفس شبكة 100 ميغابت: إذا تقطعت اللعبة فاخفض الإعداد أو أوقف المباشر."),
    "view_live_down": ("Vue en direct indisponible depuis plus de 8 s ({reason}) : la vue d'Aurora est utilisée, nouvel essai en continu.",
                       "Live view unavailable for over 8 s ({reason}): using Aurora's view, retrying.",
                       "العرض المباشر غير متاح منذ أكثر من 8 ثوان ({reason}): استخدام عرض Aurora."),
    "view_live_recovered": ("Vue en direct : reconnectée.", "Live view: reconnected.", "العرض المباشر: أُعيد الاتصال."),
    "view_live_connected": ("Vue en direct : console connectée ({host}).", "Live view: console connected ({host}).", "العرض المباشر: تم الاتصال ({host})."),
    "view_live_failed": ("Vue en direct impossible : {error}", "Live view failed: {error}", "تعذر العرض المباشر: {error}"),
    "view_button": ("Voir l'écran de la console", "Show the console's screen", "عرض شاشة الجهاز"),
    "view_title": ("Écran de la console", "Console screen", "شاشة الجهاز"),
    "view_connecting": ("Connexion à la console...", "Connecting to the console...",
                        "جاري الاتصال بالجهاز..."),
    "view_status": ("{title}   ·   une image toutes les {seconds:.0f} s environ",
                    "{title}   ·   one image about every {seconds:.0f} s",
                    "{title}   ·   صورة كل {seconds:.0f} ثانية تقريبا"),
    "view_in_aurora": ("Dans Aurora", "In Aurora", "في Aurora"),
    "view_in_game": ("En jeu (Title ID {titleid})", "In game (Title ID {titleid})",
                     "في لعبة (Title ID {titleid})"),
    "view_unauthorized": (
        "La console refuse l'utilisateur ou le mot de passe web d'Aurora. Vérifiez-les dans la "
        "zone Console (réglages d'Aurora, serveur HTTP). Ceux d'origine sont xboxhttp / xboxhttp : "
        "laissez les deux champs vides pour les utiliser.",
        "The console rejects Aurora's web user or password. Check them in the Console area "
        "(Aurora settings, HTTP server). The factory ones are xboxhttp / xboxhttp: leave both "
        "fields empty to use them.",
        "الجهاز يرفض مستخدم أو كلمة مرور ويب Aurora. تحقق منهما في منطقة الجهاز "
        "(إعدادات Aurora، خادم HTTP). بيانات المصنع هي xboxhttp / xboxhttp: اترك الحقلين فارغين "
        "لاستعمالها."),
    "test_button": ("Tester ma configuration", "Test my setup", "اختبار الإعدادات"),
    "report_button": ("Copier un rapport de diagnostic", "Copy a diagnostic report",
                      "نسخ تقرير التشخيص"),
    "find_button": ("Chercher", "Find", "بحث"),
    "record_section": ("Réglages de l'enregistrement", "Recording settings", "إعدادات التسجيل"),
    "clip_q_light": ("Léger 320×180, 15 i/s", "Light 320x180, 15 fps", "خفيف 320×180، 15 إطارا/ث"),
    "clip_q_normal": ("Normal 426×240, 15 i/s", "Normal 426x240, 15 fps", "عادي 426×240، 15 إطارا/ث"),
    "clip_q_high": ("Haut 640×360, 10 i/s", "High 640x360, 10 fps", "عالٍ 640×360، 10 إطارات/ث"),
    "record_start": ("Démarrer l'enregistrement", "Start recording", "بدء التسجيل"),
    "record_stop": ("Arrêter l'enregistrement", "Stop recording", "إيقاف التسجيل"),
    "record_requested_start": ("Enregistrement demandé à la console (le jeu doit tourner depuis 15 s).",
                               "Recording requested from the console (the game must have run for 15 s).",
                               "تم طلب التسجيل من الجهاز (يجب أن تعمل اللعبة منذ 15 ثانية)."),
    "record_requested_stop": ("Arrêt demandé. Le clip arrive quand Aurora sera de retour.",
                              "Stop requested. The clip comes when Aurora is back.",
                              "تم طلب الإيقاف. يصل المقطع عند عودة Aurora."),
    "record_failed": ("Console injoignable par XBDM : {error}. La console doit être allumée.",
                      "Console not reachable through XBDM: {error}. The console must be on.",
                      "تعذر الوصول للجهاز عبر XBDM: {error}. يجب أن يكون الجهاز مشغلا."),
    "record_started_console": ("Enregistrement en cours sur la console.", "Recording on the console.", "التسجيل جار على الجهاز."),
    "record_saved": ("Clip terminé : {info}", "Clip finished: {info}", "انتهى المقطع: {info}"),
    "audio_mute": ("Muet", "Mute", "كتم"),
    "audio_settings": ("Réglages du son", "Sound settings", "إعدادات الصوت"),
    "audio_device": ("Sortie audio", "Output", "مخرج الصوت"),
    "audio_default_output": ("Sortie par défaut de Windows ({name})", "Windows default output ({name})", "مخرج ويندوز الافتراضي ({name})"),
    "audio_latency": ("Latence", "Latency", "التأخير"),
    "audio_latency_low": ("Latence : basse", "Latency: low", "التأخير: منخفض"),
    "audio_latency_normal": ("Latence : normale", "Latency: normal", "التأخير: عادي"),
    "audio_autostart": ("Démarrer le son avec le Manager", "Start the sound with the Manager", "بدء الصوت مع البرنامج"),
    "audio_prefs_next": ("Réglage du son pris en compte à la prochaine reconnexion.", "Sound setting used at the next reconnection.", "سيُطبق إعداد الصوت عند إعادة الاتصال."),
    "audio_prefs_now": ("Sortie audio changée : {name}.", "Sound output changed: {name}.", "تم تغيير مخرج الصوت: {name}."),
    "audio_down": ("Son en direct : pas de signal de la console depuis plus de 10 s ({reason}). Nouvel essai en continu.",
                   "Live sound: no signal from the console for over 10 s ({reason}). Retrying.",
                   "الصوت المباشر: لا إشارة من الجهاز منذ أكثر من 10 ثوان ({reason}). إعادة المحاولة."),
    "audio_recovered": ("Son en direct : reconnecté.", "Live sound: reconnected.", "الصوت المباشر: أُعيد الاتصال."),
    "audio_device_missing": ("Sortie audio choisie introuvable : sortie par défaut de Windows utilisée ({name}).",
                             "The chosen output is gone: using the Windows default ({name}).",
                             "المخرج المختار غير موجود: استخدام المخرج الافتراضي ({name})."),
    "audio_old_output": ("Sortie audio rapide indisponible ({error}) : ancienne sortie utilisée, sortie par défaut seulement.",
                         "Fast output unavailable ({error}): using the old output, default device only.",
                         "المخرج السريع غير متاح ({error}): استخدام المخرج القديم."),
    "audio_crackles": ("Le son hache : choisis « Latence : normale » dans les réglages du son.",
                       "The sound crackles: pick \"Latency: normal\" in the sound settings.",
                       "الصوت متقطع: اختر التأخير العادي في إعدادات الصوت."),
    "audio_live": ("Son en direct", "Live sound", "الصوت المباشر"),
    "audio_volume": ("Volume", "Volume", "مستوى الصوت"),
    "audio_started": ("Son en direct activé : en attente de la console.", "Live sound on: waiting for the console.", "الصوت المباشر مفعل: في انتظار الجهاز."),
    "audio_connected": ("Son en direct : console connectée ({host}).", "Live sound: console connected ({host}).", "الصوت المباشر: تم الاتصال بالجهاز ({host})."),
    "audio_ended": ("Son en direct arrêté : {error}", "Live sound stopped: {error}", "توقف الصوت المباشر: {error}"),
    "audio_failed": ("Son en direct impossible : {error}", "Live sound failed: {error}", "تعذر الصوت المباشر: {error}"),
    "purge_button": ("Vider les clips de la console", "Empty the console's clips", "إفراغ مقاطع الجهاز"),
    "purge_confirm": ("{count} clip(s) sur la console, {mb} Mo en tout.\n{safe} déjà sur le PC (téléchargés et convertis), {missing} pas encore récupéré(s).\n\nSeuls les clips déjà sur le PC seront supprimés, sauf si tu coches la case.",
                      "{count} clip(s) on the console, {mb} MB in all.\n{safe} already on the PC (downloaded and converted), {missing} not fetched yet.\n\nOnly the clips already on the PC are deleted, unless you tick the box.",
                      "{count} مقطع على الجهاز، {mb} ميغابايت.\n{safe} موجود على الحاسوب، {missing} لم يُجلب بعد.\n\nتُحذف فقط المقاطع الموجودة على الحاسوب ما لم تحدد الخانة."),
    "purge_unfetched": ("aussi ceux pas encore récupérés", "also those not fetched yet", "وأيضا غير المجلوبة بعد"),
    "purge_delete": ("Supprimer", "Delete", "حذف"),
    "purge_none": ("Aucun clip à supprimer sur la console.", "No clip to delete on the console.", "لا مقاطع للحذف على الجهاز."),
    "purge_nothing": ("Rien à supprimer : aucun clip n'est encore sur le PC. Coche « aussi ceux pas encore récupérés » pour les supprimer quand même.",
                      "Nothing to delete: no clip is on the PC yet. Tick the box to delete them anyway.",
                      "لا شيء للحذف: لا مقاطع على الحاسوب بعد."),
    "purge_recording": ("Un enregistrement est en cours : rien n'est supprimé.", "A recording is running: nothing is deleted.", "التسجيل جار: لا شيء يُحذف."),
    "purge_busy": ("Un transfert de clips est en cours, réessaie dans un instant.", "A clip transfer is running, try again in a moment.", "هناك نقل جار، حاول بعد قليل."),
    "purge_done": ("{deleted} clip(s) supprimé(s) ({mb} Mo libérés), {kept} gardé(s).", "{deleted} clip(s) deleted ({mb} MB freed), {kept} kept.", "تم حذف {deleted} مقطع ({mb} ميغابايت)، بقي {kept}."),
    "purge_failed": ("Suppression impossible : {error}", "Could not empty the clips: {error}", "تعذر الحذف: {error}"),
    "clip_quality": ("Qualité", "Quality", "الجودة"),
    "clip_audio": ("Avec le son", "With sound", "مع الصوت"),
    "clip_saved_notice": ("Clip enregistré sur la console. Reviens sur Aurora : il est importé et converti ici tout seul.",
                          "Clip saved on the console. Go back to Aurora: it is fetched and converted here by itself.",
                          "تم حفظ المقطع على الجهاز. عد إلى Aurora: سيتم جلبه وتحويله هنا تلقائيا."),
    "clip_fetch_now": ("Importer et convertir maintenant", "Fetch and convert now", "جلب وتحويل الآن"),
    "clip_wait_aurora": ("La console ne répond pas encore : l'import se fera dès qu'Aurora sera affiché.",
                         "The console does not answer yet: the clip will be fetched as soon as Aurora is on screen.",
                         "الجهاز لا يستجيب بعد: سيتم الجلب فور ظهور Aurora."),
    "clip_ready": ("Vidéo prête : {name}", "Video ready: {name}", "الفيديو جاهز: {name}"),
    "clip_no_ffmpeg": ("(ffmpeg absent de ce PC : AVI, et le son à part en WAV. Avec ffmpeg, ce sera un MP4.)",
                       "(ffmpeg is not on this PC: AVI, and the sound apart as a WAV. With ffmpeg it will be an MP4.)",
                       "(ffmpeg غير موجود: AVI والصوت في ملف WAV. مع ffmpeg سيكون MP4.)"),
    "clip_open_folder": ("Ouvrir le dossier des vidéos", "Open the videos folder", "فتح مجلد الفيديوهات"),
    "clip_progress": ("Conversion {name} : {done}/{total}", "Converting {name}: {done}/{total}",
                      "تحويل {name}: {done}/{total}"),
    "clip_ftp_hint": (" Ferme le jeu et ouvre Aurora : le FTP de la console ne répond que sous Aurora.",
                      " Close the game and open Aurora: the console FTP only answers under Aurora.",
                      " أغلق اللعبة وافتح Aurora: خدمة FTP تعمل فقط داخل Aurora."),
    "clip_failed": ("Clips impossibles : {error}", "Clips failed: {error}", "تعذرت المقاطع: {error}"),
    "capture_button": ("Capture d'écran", "Screenshot", "لقطة شاشة"),
    "xbla_button": ("Copier un jeu XBLA ou un DLC sur la console", "Copy an XBLA game or DLC to the console",
                    "نسخ لعبة XBLA أو إضافة إلى الجهاز"),
    "xbla_pick": ("Paquets XBLA, DLC ou mises à jour", "XBLA, DLC or title update packages", "حزم XBLA أو الإضافات أو التحديثات"),
    "xbla_copying": ("Copie de {name} sur la console ({size:.0f} Mo)...", "Copying {name} to the console ({size:.0f} MB)...",
                     "جاري نسخ {name} إلى الجهاز ({size:.0f} م.ب)..."),
    "xbla_done": ("{count} paquet(s) copié(s) et vérifié(s). Relancez le scan des jeux dans Aurora.",
                  "{count} package(s) copied and verified. Rescan your games in Aurora.",
                  "تم نسخ {count} حزمة والتحقق منها. أعد فحص الألعاب في Aurora."),
    "packages_button": ("Données à installer", "Data to install", "بيانات للتثبيت"),
    "packages_never": ("Ne plus afficher après l'envoi des tuiles (bouton dans Outils)",
                       "Do not show after sending the tiles (button in Tools)",
                       "عدم العرض بعد إرسال البلاطات (زر في الأدوات)"),
    "packages_waiting": ("{count} donnée(s) à installer trouvée(s) : Outils > Données à installer.",
                         "{count} data package(s) to install found: Tools > Data to install.",
                         "تم العثور على {count} بيانات للتثبيت: الأدوات > بيانات للتثبيت."),
    "packages_none": ("Aucune donnée à installer trouvée. Envoyez d'abord les tuiles à la console.",
                      "No data to install found. Send the tiles to the console first.",
                      "لا توجد بيانات للتثبيت. أرسل البلاطات إلى الجهاز أولاً."),
    "tip_next_disc": ("Jeux sur plusieurs disques : choisit le disque que la console lira au prochain lancement de la tuile.",
                      "Games on several discs: picks the disc the console reads the next time the tile starts.",
                      "الألعاب متعددة الأقراص: يختار القرص الذي سيقرأه الجهاز عند تشغيل البلاطة التالي."),
    "tip_xenia": ("Lance le jeu sélectionné sur ce PC avec l'émulateur Xenia, sans la console.",
                  "Starts the selected game on this PC with the Xenia emulator, without the console.",
                  "يشغل اللعبة المحددة على هذا الحاسوب بمحاكي Xenia بدون الجهاز."),
    "tip_sync": ("Crée une tuile dans Aurora pour chaque jeu du PC. Les jeux restent sur le PC et passent par le réseau.",
                 "Creates a tile in Aurora for each game on the PC. The games stay on the PC and play over the network.",
                 "ينشئ بلاطة في Aurora لكل لعبة على الحاسوب. تبقى الألعاب على الحاسوب وتُلعب عبر الشبكة."),
    "tip_server": ("Le serveur qui envoie les jeux à la console. Il doit rester allumé pendant que vous jouez.",
                   "The server that sends the games to the console. Keep it on while you play.",
                   "الخادم الذي يرسل الألعاب إلى الجهاز. اتركه يعمل أثناء اللعب."),
    "tip_find": ("Cherche la console sur le réseau local et remplit son adresse.",
                 "Looks for the console on the local network and fills in its address.",
                 "يبحث عن الجهاز في الشبكة المحلية ويملأ عنوانه."),
    "tip_subfolders": ("Cherche aussi les jeux dans les sous-dossiers.", "Also looks for games in subfolders.",
                       "يبحث عن الألعاب في المجلدات الفرعية أيضاً."),
    "tip_autodetect": ("Un jeu copié dans vos dossiers apparaît tout seul, sans cliquer sur Actualiser.",
                       "A game copied into your folders shows up by itself, without clicking Refresh.",
                       "تظهر اللعبة المنسوخة في مجلداتك تلقائياً دون الضغط على تحديث."),
    "tip_group_discs": ("Une seule tuile par jeu, même sur plusieurs disques.", "One tile per game, even on several discs.",
                        "بلاطة واحدة لكل لعبة حتى لو كانت على عدة أقراص."),
    "tip_fast_read": ("Demande de plus gros morceaux à chaque lecture : les jeux chargent plus vite.",
                      "Asks for bigger pieces on each read: games load faster.",
                      "يطلب أجزاء أكبر في كل قراءة: تحميل أسرع للألعاب."),
    "tip_capture": ("Prend une photo de l'écran de la console et l'enregistre dans Images\\NetISO Manager.",
                    "Takes a picture of the console screen and saves it in Pictures\\NetISO Manager.",
                    "يلتقط صورة لشاشة الجهاز ويحفظها في الصور\\NetISO Manager."),
    "tip_capture_format": ("Laissez « depuis la console » : les autres choix servent seulement aux tests.",
                           "Leave \"from the console\": the other choices are for tests only.",
                           "اترك \"من الجهاز\": الخيارات الأخرى للاختبار فقط."),
    "tip_record": ("Enregistre une vidéo du jeu sur la console ; elle arrive sur le PC au retour sous Aurora.",
                   "Records a video of the game on the console; it comes to the PC once you are back in Aurora.",
                   "يسجل فيديو للعبة على الجهاز؛ يصل إلى الحاسوب عند العودة إلى Aurora."),
    "tip_audio": ("Le son du jeu dans le casque ou les haut-parleurs du PC.", "The game sound in the PC's headset or speakers.",
                  "صوت اللعبة في سماعات الحاسوب."),
    "tip_test": ("Vérifie la console, le réseau et Aurora, et dit ce qui manque.", "Checks the console, the network and Aurora, and says what is missing.",
                 "يفحص الجهاز والشبكة وAurora ويخبرك بما ينقص."),
    "tip_setup": ("Installe ce qu'il faut sur la console (plugin NetISO, réglages d'Aurora).",
                  "Installs what the console needs (NetISO plugin, Aurora settings).",
                  "يثبت ما يحتاجه الجهاز (إضافة NetISO وإعدادات Aurora)."),
    "tip_view": ("Montre l'écran de la console dans une fenêtre du PC.", "Shows the console screen in a window on the PC.",
                 "يعرض شاشة الجهاز في نافذة على الحاسوب."),
    "tip_xbla": ("Les jeux XBLA ne passent pas par le réseau : ils sont copiés sur le disque de la console.",
                 "XBLA games do not play over the network: they are copied to the console's disk.",
                 "ألعاب XBLA لا تعمل عبر الشبكة: تُنسخ إلى قرص الجهاز."),
    "tip_packages": ("Données que certains jeux doivent avoir sur la console (textures HD, packs de langue).",
                     "Data some games need on the console (HD textures, language packs).",
                     "بيانات تحتاجها بعض الألعاب على الجهاز (نسيج عالي الدقة، حزم اللغات)."),
    "capture_folder": ("Ouvrir le dossier des captures", "Open the screenshots folder", "فتح مجلد اللقطات"),
    "capture_running": ("Capture de l'écran de la console...", "Capturing the console screen...",
                        "جاري التقاط شاشة الجهاز..."),
    "capture_done": ("Capture enregistrée ({fmt}, {layout}) : {path}", "Screenshot saved ({fmt}, {layout}): {path}",
                     "تم حفظ اللقطة ({fmt}، {layout}): {path}"),
    "capture_fmt_console": ("Format : depuis la console", "Format: from the console", "الصيغة: من الجهاز"),
    "capture_fmt_8888": ("Format : 8888 (choix manuel)", "Format: 8888 (manual)", "الصيغة: 8888 (يدوي)"),
    "capture_fmt_2101010": ("Format : 2101010 (choix manuel)", "Format: 2101010 (manual)", "الصيغة: 2101010 (يدوي)"),
    "capture_no_picture": ("Pas d'image : {error}. Le fichier brut est gardé : {raw}",
                           "No picture: {error}. The raw file is kept: {raw}",
                           "لا صورة: {error}. تم حفظ الملف الخام: {raw}"),
    "capture_warning": ("Attention : {warning}", "Warning: {warning}", "تنبيه: {warning}"),
    "capture_failed": ("Capture impossible : {error}. La console doit être allumée, dans un jeu ou sur Aurora.",
                       "Screenshot failed: {error}. The console must be on, in a game or on Aurora.",
                       "فشلت اللقطة: {error}. يجب أن يكون الجهاز مشغلاً."),
    "xenia_button": ("Jouer sur ce PC (Xenia)", "Play on this PC (Xenia)",
                     "اللعب على هذا الحاسوب (Xenia)"),
    "check_title": ("Test de la configuration", "Setup test", "اختبار الإعدادات"),
    "check_running": ("Test en cours...", "Testing...", "جاري الاختبار..."),
    "check_done": ("Test terminé : {ok} bon(s), {warn} avertissement(s), {fail} problème(s).",
                   "Test finished: {ok} fine, {warn} warning(s), {fail} problem(s).",
                   "انتهى الاختبار: {ok} سليم، {warn} تنبيه، {fail} مشكلة."),
    "check_server_ok": ("Le serveur du PC est démarré.", "The PC's server is running.",
                        "خادم الحاسوب يعمل."),
    "check_server_off": ("Le serveur du PC est arrêté : cliquez sur « Démarrer le serveur ».",
                         "The PC's server is stopped: click \"Start server\".",
                         "خادم الحاسوب متوقف: اضغط «تشغيل الخادم»."),
    "check_network_ok": ("Réseau Windows de type {category} : le pare-feu laisse passer la console.",
                         "Windows network type {category}: the firewall lets the console in.",
                         "نوع شبكة Windows {category}: الجدار الناري يسمح للجهاز."),
    "check_network_public": (
        "Windows classe ce réseau comme Public : son pare-feu bloque la console. Paramètres > "
        "Réseau et Internet > Ethernet (ou Wi-Fi) > Type de profil réseau > Privé.",
        "Windows treats this network as Public: its firewall blocks the console. Settings > "
        "Network & internet > Ethernet (or Wi-Fi) > Network profile type > Private.",
        "يعتبر Windows هذه الشبكة عامة: الجدار الناري يحجب الجهاز. الإعدادات > الشبكة والإنترنت > "
        "Ethernet (أو Wi-Fi) > نوع ملف تعريف الشبكة > خاصة."),
    "check_network_unknown": ("Type de réseau Windows inconnu (impossible à lire).",
                              "Windows network type unknown (could not be read).",
                              "نوع شبكة Windows غير معروف (تعذرت قراءته)."),
    "check_no_console_ip": ("Aucune adresse de console : tapez-la ou cliquez sur « Chercher ».",
                            "No console address: type it or click \"Find\".",
                            "لا يوجد عنوان للجهاز: اكتبه أو اضغط «بحث»."),
    "check_console_unreachable": (
        "La console {host} ne répond pas. Elle doit être allumée sur Aurora, sur le même réseau. "
        "Son adresse a peut-être changé : cliquez sur « Chercher ».",
        "The console {host} does not answer. It must be on, in Aurora, on the same network. "
        "Its address may have changed: click \"Find\".",
        "الجهاز {host} لا يجيب. يجب أن يكون مشغلا على Aurora وعلى نفس الشبكة. ربما تغير عنوانه: "
        "اضغط «بحث»."),
    "check_ftp_login": ("La console refuse l'utilisateur ou le mot de passe FTP.",
                        "The console rejects the FTP user or password.",
                        "الجهاز يرفض مستخدم أو كلمة مرور FTP."),
    "check_console_ok": ("Console {host} joignable, connexion FTP acceptée.",
                         "Console {host} reachable, FTP login accepted.",
                         "الجهاز {host} متاح، تم قبول دخول FTP."),
    "check_no_launch_ini": ("Pas de launch.ini sur la console : DashLaunch est-il installé ?",
                            "No launch.ini on the console: is DashLaunch installed?",
                            "لا يوجد launch.ini على الجهاز: هل DashLaunch مثبت؟"),
    "check_no_plugin_slot": ("launch.ini n'a plus de place pour un plugin.",
                             "launch.ini has no free plugin slot.",
                             "لا توجد خانة إضافة فارغة في launch.ini."),
    "check_plugin_not_loaded": ("{path} ne charge pas NetISO.xex : cliquez sur « Installer le plugin ».",
                                "{path} does not load NetISO.xex: click \"Install the plugin\".",
                                "{path} لا يحمل NetISO.xex: اضغط «تثبيت الإضافة»."),
    "check_plugin_missing": ("Le plugin {path} n'est pas sur la console : cliquez sur « Installer le plugin ».",
                             "The plugin {path} is not on the console: click \"Install the plugin\".",
                             "الإضافة {path} غير موجودة على الجهاز: اضغط «تثبيت الإضافة»."),
    "check_plugin_ok": ("Plugin {path} présent, version d'origine de cOz.",
                        "Plugin {path} present, cOz's original version.",
                        "الإضافة {path} موجودة، النسخة الأصلية من cOz."),
    "check_plugin_other": (
        "Le plugin {path} n'est pas la version fournie : le bouton Guide et le chargement rapide "
        "peuvent ne pas marcher.",
        "The plugin {path} is not the version shipped with the app: the Guide button and fast "
        "loading may not work.",
        "الإضافة {path} ليست النسخة المرفقة: قد لا يعمل زر Guide والتحميل السريع."),
    "check_address_missing": ("Le plugin ne connaît pas l'adresse du PC : cliquez sur « Installer le plugin ».",
                              "The plugin does not know the PC's address: click \"Install the plugin\".",
                              "الإضافة لا تعرف عنوان الحاسوب: اضغط «تثبيت الإضافة»."),
    "check_address_wrong": (
        "Le plugin cherche le PC à {found}, mais le PC est à {ip}. NetISO Manager le corrige "
        "tout seul en quelques minutes, ou cliquez sur « Installer le plugin ». Puis redémarrez la console.",
        "The plugin looks for the PC at {found}, but the PC is at {ip}. NetISO Manager fixes it "
        "on its own within minutes, or click \"Install the plugin\". Then restart the console.",
        "الإضافة تبحث عن الحاسوب في {found} بينما عنوانه {ip}. سيصححه NetISO Manager خلال دقائق، "
        "أو اضغط «تثبيت الإضافة». ثم أعد تشغيل الجهاز."),
    "check_address_ok": ("Le plugin cherche bien le PC à {ip}.", "The plugin looks for the PC at {ip}, as it should.",
                         "الإضافة تبحث عن الحاسوب في {ip} كما يجب."),
    "check_ftp_error": ("Erreur FTP : {error}", "FTP error: {error}", "خطأ FTP: {error}"),
    "check_web_ok": ("Serveur web d'Aurora accessible (écran de la console disponible).",
                     "Aurora's web server reachable (console screen available).",
                     "خادم ويب Aurora متاح (شاشة الجهاز متوفرة)."),
    "check_web_failed": (
        "Serveur web d'Aurora injoignable ou identifiants refusés : seule la fenêtre « écran de "
        "la console » en dépend.",
        "Aurora's web server not reachable or login refused: only the console screen window "
        "needs it.",
        "خادم ويب Aurora غير متاح أو رُفض الدخول: نافذة شاشة الجهاز وحدها تحتاجه."),
    "issue_button": ("Signaler sur GitHub", "Report on GitHub", "الإبلاغ على GitHub"),
    "report_copied": (
        "Rapport copié dans le presse-papiers. Il ne contient ni mot de passe, ni adresse "
        "complète, ni nom d'utilisateur : collez-le dans votre message.",
        "Report copied to the clipboard. It holds no password, no full address and no user "
        "name: paste it in your message.",
        "تم نسخ التقرير. لا يحتوي على كلمات مرور ولا عناوين كاملة ولا اسم مستخدم: الصقه في رسالتك."),
    "find_running": ("Recherche de la console sur le réseau...", "Looking for the console on the network...",
                     "جاري البحث عن الجهاز في الشبكة..."),
    "find_none": (
        "Aucune console trouvée. Elle doit être allumée sur Aurora, avec son serveur FTP actif, "
        "sur le même réseau que ce PC.",
        "No console found. It must be on, in Aurora, with its FTP server enabled, on the same "
        "network as this PC.",
        "لم يتم العثور على أي جهاز. يجب أن يكون مشغلا على Aurora مع تفعيل خادم FTP وعلى نفس شبكة "
        "هذا الحاسوب."),
    "find_found": ("Console trouvée : {host}", "Console found: {host}", "تم العثور على الجهاز: {host}"),
    "find_others": ("Autres appareils possibles : {hosts}", "Other possible devices: {hosts}",
                    "أجهزة محتملة أخرى: {hosts}"),
    "xenia_no_game": ("Sélectionnez d'abord un jeu dans la liste.", "Select a game in the list first.",
                      "اختر لعبة من القائمة أولا."),
    "xenia_pick": ("Où est xenia_canary.exe ?", "Where is xenia_canary.exe?", "أين يوجد xenia_canary.exe؟"),
    "xenia_started": ("Xenia lancé : {name}. Tous les jeux ne fonctionnent pas dans Xenia.",
                      "Xenia started: {name}. Not every game runs in Xenia.",
                      "تم تشغيل Xenia: {name}. ليست كل الألعاب تعمل في Xenia."),
    "xenia_failed": ("Impossible de lancer Xenia : {error}", "Could not start Xenia: {error}",
                     "تعذر تشغيل Xenia: {error}"),
    "xenia_no_target": ("fichier introuvable : {path}", "file not found: {path}", "الملف غير موجود: {path}"),
    "update_ready": (
        "NetISO Manager {tag} est prêt à être installé (vous avez {current}).\n\n"
        "Installer maintenant ? L'application se ferme pendant la mise à jour, puis se relance depuis le menu Démarrer.",
        "NetISO Manager {tag} is ready to install (you have {current}).\n\n"
        "Install it now? The app closes during the update; open it again from the Start menu.",
        "NetISO Manager {tag} جاهز للتثبيت (لديك {current}).\n\n"
        "التثبيت الآن؟ يُغلق التطبيق أثناء التحديث، ثم افتحه من قائمة ابدأ."),
    "update_downloading": ("Téléchargement de NetISO Manager {tag}...", "Downloading NetISO Manager {tag}...",
                           "جارٍ تنزيل NetISO Manager {tag}..."),
    "update_failed": ("Mise à jour non téléchargée : {error}", "Update not downloaded: {error}",
                      "لم يتم تنزيل التحديث: {error}"),
    "update_available": (
        "Une nouvelle version de NetISO Manager est disponible : {tag} (vous avez {current}).\n\n"
        "Ouvrir la page de téléchargement ?",
        "A new version of NetISO Manager is available: {tag} (you have {current}).\n\n"
        "Open the download page?",
        "يتوفر إصدار جديد من NetISO Manager: {tag} (لديك {current}).\n\nفتح صفحة التنزيل؟"),
    "awake_on": ("Partie en cours : le PC ne se mettra pas en veille.",
                 "Game in progress: the PC will not go to sleep.",
                 "لعبة جارية: لن يدخل الحاسوب في وضع السكون."),
    "awake_off": ("Plus de lecture depuis 10 minutes : le PC peut de nouveau se mettre en veille.",
                  "No reads for 10 minutes: the PC may sleep again.",
                  "لا قراءة منذ 10 دقائق: يمكن للحاسوب الدخول في السكون من جديد."),
    "view_unreachable": (
        "Console injoignable ({error}). Elle doit être allumée, avec le serveur HTTP activé dans "
        "les réglages d'Aurora. Nouvel essai...",
        "Console not reachable ({error}). It must be on, with the HTTP server enabled in "
        "Aurora's settings. Retrying...",
        "تعذر الوصول إلى الجهاز ({error}). يجب أن يكون مشغلا مع تفعيل خادم HTTP في إعدادات "
        "Aurora. إعادة المحاولة..."),
    "setup_button": ("Installer le plugin sur la console", "Install the plugin on the console",
                     "تثبيت الإضافة على الجهاز"),
    "setup_confirm": (
        "Cette action configure la console pour NetISO :\n\n"
        "  1. installe le plugin NetISO.xex de cOz, fourni avec ce logiciel, s'il n'y est pas ;\n"
        "  2. écrit l'adresse de ce PC ({ip}) à côté du plugin ;\n"
        "  3. ajoute le plugin dans launch.ini si besoin, après en avoir fait une copie "
        "(launch.ini.netiso.bak).\n\nContinuer ?",
        "This sets the console up for NetISO:\n\n"
        "  1. installs cOz's NetISO.xex plugin, shipped with this software, if it is missing;\n"
        "  2. writes this PC's address ({ip}) next to the plugin;\n"
        "  3. adds the plugin to launch.ini if needed, after saving a copy "
        "(launch.ini.netiso.bak).\n\nContinue?",
        "سيتم إعداد الجهاز لـ NetISO:\n\n"
        "  1. تثبيت إضافة NetISO.xex من cOz المرفقة مع البرنامج إذا لم تكن موجودة؛\n"
        "  2. كتابة عنوان هذا الحاسوب ({ip}) بجانب الإضافة؛\n"
        "  3. إضافة الإضافة إلى launch.ini عند الحاجة، بعد حفظ نسخة "
        "(launch.ini.netiso.bak).\n\nمتابعة؟"),
    "choose_plugin": ("Choisir le fichier NetISO.xex", "Choose the NetISO.xex file",
                      "اختر ملف NetISO.xex"),
    "setup_done_reboot": ("Console configurée. Redémarrez la console pour charger le plugin.",
                          "Console configured. Restart the console to load the plugin.",
                          "تم إعداد الجهاز. أعد تشغيل الجهاز لتحميل الإضافة."),
    "setup_done": ("Console configurée. Redémarrez-la si l'adresse du PC a changé.",
                   "Console configured. Restart it if the PC address has changed.",
                   "تم إعداد الجهاز. أعد تشغيله إذا تغير عنوان الحاسوب."),
    "setup_failed": ("Échec de la configuration : {error}", "Setup failed: {error}",
                     "فشل الإعداد: {error}"),
    "size_gb": ("{size:.1f} Go", "{size:.1f} GB", "{size:.1f} GB"),
    "state_netiso": ("Dans Aurora (NetISO)", "In Aurora (NetISO)", "في Aurora (NetISO)"),
    "state_console": ("Déjà sur la console", "Already on the console", "مثبتة على الجهاز"),
    "state_pending": ("À synchroniser", "Not synced yet", "بانتظار المزامنة"),
    "console_frame": ("3. Console", "3. Console", "3. الجهاز"),
    "console_ip": ("Adresse IP de la console", "Console IP address", "عنوان IP للجهاز"),
    "ftp_user": ("Utilisateur FTP", "FTP user", "مستخدم FTP"),
    "ftp_password": ("Mot de passe FTP", "FTP password", "كلمة مرور FTP"),
    "http_user": ("Utilisateur web d'Aurora", "Aurora web user", "مستخدم ويب Aurora"),
    "http_password": ("Mot de passe web d'Aurora", "Aurora web password", "كلمة مرور ويب Aurora"),
    "remote_root": ("Dossier des tuiles", "Tiles folder", "مجلد الاختصارات"),
    "console_folders": ("Jeux installés (dossiers)", "Installed games (folders)",
                        "الألعاب المثبتة (المجلدات)"),
    "sync_button": ("Synchroniser avec Aurora", "Sync with Aurora", "المزامنة مع Aurora"),
    "server_frame": ("4. Serveur", "4. Server", "4. الخادم"),
    "server_state": ("État", "Status", "الحالة"),
    "server_running": ("En marche, port {port}", "Running, port {port}", "يعمل، المنفذ {port}"),
    "server_stopped": ("Arrêté", "Stopped", "متوقف"),
    "pc_ip": ("Adresse de ce PC", "This PC's address", "عنوان هذا الحاسوب"),
    "pc_ip_unknown": ("inconnue", "unknown", "غير معروف"),
    "pc_ip_hint": ("(à mettre dans NetISO.xex.txt sur la console)",
                   "(put it in NetISO.xex.txt on the console)",
                   "(يوضع في ملف NetISO.xex.txt على الجهاز)"),
    "autostart": ("Démarrer le serveur à l'ouverture", "Start the server when the app opens",
                  "تشغيل الخادم عند فتح البرنامج"),
    "server_start": ("Démarrer le serveur", "Start server", "تشغيل الخادم"),
    "server_stop": ("Arrêter le serveur", "Stop server", "إيقاف الخادم"),
    "log_frame": ("Journal", "Log", "السجل"),
    "choose_folder": ("Choisir un dossier de jeux", "Choose a games folder", "اختر مجلد الألعاب"),
    "support_link": ("♥ Soutenir le projet", "♥ Support the project", "♥ ادعم المشروع"),
    "guide_link": ("Guide d'utilisation", "User guide", "دليل الاستخدام"),
    "welcome": (
        "Bienvenue dans NetISO Manager.\n\n"
        "Cette application est gratuite et le restera. Si elle vous est utile, vous pouvez "
        "soutenir son développement par un don, à tout moment, avec le lien « Soutenir le "
        "projet » en haut de la fenêtre.\n\nOuvrir la page de don maintenant ?",
        "Welcome to NetISO Manager.\n\n"
        "This application is free and will stay free. If you find it useful, you can support "
        "its development with a donation, at any time, with the \"Support the project\" link "
        "at the top of the window.\n\nOpen the donation page now?",
        "مرحبا بك في NetISO Manager.\n\n"
        "هذا البرنامج مجاني وسيبقى مجانيا. إذا كان مفيدا لك، يمكنك دعم تطويره بتبرع في أي وقت "
        "عبر رابط «ادعم المشروع» أعلى النافذة.\n\nهل تريد فتح صفحة التبرع الآن؟"),
    # dialogs
    "need_ip": ("Indiquez l'adresse IP de la console.", "Enter the console's IP address.",
                "أدخل عنوان IP للجهاز."),
    "no_games": ("Aucun jeu détecté. Ajoutez un dossier de jeux.",
                 "No game detected. Add a games folder.",
                 "لم يتم اكتشاف أي لعبة. أضف مجلد ألعاب."),
    "stub_missing": ("Lanceur introuvable : {error}", "Launcher not found: {error}",
                     "ملف التشغيل غير موجود: {error}"),
    "port_busy_dialog": (
        "Le port {port} est déjà utilisé par un autre programme (autre serveur NetISO ou "
        "antivirus). Fermez-le puis réessayez.",
        "Port {port} is already used by another program (another NetISO server or an "
        "antivirus). Close it and try again.",
        "المنفذ {port} مستخدم من برنامج آخر (خادم NetISO آخر أو مضاد فيروسات). أغلقه ثم "
        "حاول مجددا."),
    "changes_added": ("Nouveaux jeux détectés :", "New games detected:", "ألعاب جديدة:"),
    "changes_removed": ("Jeux retirés :", "Games removed:", "ألعاب محذوفة:"),
    "changes_more": ("... et {count} autre(s)", "... and {count} more", "... و{count} أخرى"),
    "changes_question": ("Voulez-vous les transférer vers Aurora maintenant ?",
                         "Do you want to transfer them to Aurora now?",
                         "هل تريد نقلها إلى Aurora الآن؟"),
    # log
    "scanning": ("Recherche des jeux dans {count} dossier(s)...",
                 "Looking for games in {count} folder(s)...",
                 "جاري البحث عن الألعاب في {count} مجلد..."),
    "games_found": ("{count} jeu(x) détecté(s)", "{count} game(s) detected",
                    "تم اكتشاف {count} لعبة"),
    "ignored": ("Ignoré : {path} ({reason})", "Skipped: {path} ({reason})",
                "تم التجاهل: {path} ({reason})"),
    "sync_start": ("Synchronisation de {count} jeu(x) avec {host}...",
                   "Syncing {count} game(s) with {host}...",
                   "جاري مزامنة {count} لعبة مع {host}..."),
    "sync_done": ("Terminé : {netiso} jeu(x) en NetISO, {console} déjà sur la console. "
                  "Lancez un scan dans Aurora.",
                  "Done: {netiso} game(s) through NetISO, {console} already on the console. "
                  "Run a scan in Aurora.",
                  "تم: {netiso} لعبة عبر NetISO، {console} مثبتة على الجهاز. قم بالفحص في Aurora."),
    "sync_failed": ("Échec de la synchronisation : {error}", "Sync failed: {error}",
                    "فشلت المزامنة: {error}"),
    "port_busy_retry": ("Port {port} occupé par un autre programme, nouvel essai...",
                        "Port {port} is used by another program, retrying...",
                        "المنفذ {port} مستخدم من برنامج آخر، إعادة المحاولة..."),
    "server_failed": ("Le serveur n'a pas pu démarrer : le port {port} est pris par un autre "
                      "programme (autre serveur NetISO ou antivirus).",
                      "The server could not start: port {port} is held by another program "
                      "(another NetISO server or an antivirus).",
                      "تعذر تشغيل الخادم: المنفذ {port} مستخدم من برنامج آخر (خادم NetISO آخر "
                      "أو مضاد فيروسات)."),
    # server
    "server_started": ("Serveur démarré sur le port {port}", "Server started on port {port}",
                       "تم تشغيل الخادم على المنفذ {port}"),
    "server_stopped_msg": ("Serveur arrêté", "Server stopped", "تم إيقاف الخادم"),
    "client_connected": ("Console connectée : {address}", "Console connected: {address}",
                         "تم اتصال الجهاز: {address}"),
    "client_disconnected": ("Console déconnectée : {address}", "Console disconnected: {address}",
                            "انقطع اتصال الجهاز: {address}"),
    "game_mounted": ("Jeu monté : {name} (disque {disc})", "Game mounted: {name} (disc {disc})",
                     "تم تحميل اللعبة: {name} (القرص {disc})"),
    "no_game_mounted": ("Aucun jeu monté", "No game mounted", "لا توجد لعبة محملة"),
    "unknown_game": ("Jeu inconnu demandé : {name}", "Unknown game requested: {name}",
                     "طلب لعبة غير معروفة: {name}"),
    "open_failed": ("Ouverture impossible : {path} ({error})", "Cannot open: {path} ({error})",
                    "تعذر فتح: {path} ({error})"),
    # console
    "ftp_connect_failed": ("connexion FTP impossible vers {host} ({error}). Aurora doit être "
                           "ouvert sur la console.",
                           "cannot connect to FTP on {host} ({error}). Aurora must be open on "
                           "the console.",
                           "تعذر الاتصال بـ FTP على {host} ({error}). يجب أن يكون Aurora مفتوحا "
                           "على الجهاز."),
    "looking_installed": ("Recherche des jeux déjà installés sur la console...",
                          "Looking for games already installed on the console...",
                          "جاري البحث عن الألعاب المثبتة على الجهاز..."),
    "installed_count": ("{count} jeu(x) installé(s) sur la console",
                        "{count} game(s) installed on the console",
                        "{count} لعبة مثبتة على الجهاز"),
    "tile_removed": ("Tuile retirée : {name}", "Tile removed: {name}", "تم حذف الاختصار: {name}"),
    "mkdir_refused": ("création de {path} refusée ({error})", "cannot create {path} ({error})",
                      "تعذر إنشاء {path} ({error})"),
    "not_a_package": ("{path} n'est ni une mise à jour de jeu ni un DLC",
                      "{path} is neither a title update nor a DLC",
                      "{path} ليس تحديثا للعبة ولا محتوى إضافيا"),
    "aurora_db_missing": ("Base d'Aurora illisible : Aurora doit être ouvert sur la console.",
                          "Aurora's database cannot be read: Aurora must be open on the console.",
                          "تعذرت قراءة قاعدة Aurora: يجب أن يكون Aurora مفتوحا على الجهاز."),
    "launch_drive_unsupported": ("Lancement à distance impossible depuis le disque {drive}.",
                                 "Remote launch is not possible from drive {drive}.",
                                 "التشغيل عن بعد غير ممكن من القرص {drive}."),
    "verify_failed": ("{path} est différent sur la console après l'envoi",
                      "{path} differs on the console after upload",
                      "الملف {path} مختلف على الجهاز بعد الإرسال"),
    "ftp_error": ("erreur FTP : {error}", "FTP error: {error}", "خطأ FTP: {error}"),
    "console_no_server": ("NetISO : PC injoignable. Ouvrez NetISO Manager.",
                          "NetISO: PC not reachable. Open NetISO Manager.",
                          "NetISO: تعذر الوصول إلى الحاسوب. افتح NetISO Manager."),
    "unknown_device": ("emplacement inconnu dans launch.ini : {path}",
                       "unknown location in launch.ini: {path}",
                       "موقع غير معروف في launch.ini: {path}"),
    "no_plugin_slot": ("aucun emplacement de plugin libre dans launch.ini",
                       "no free plugin slot in launch.ini",
                       "لا توجد خانة إضافة فارغة في launch.ini"),
    "no_launch_ini": ("launch.ini introuvable sur la console", "launch.ini not found on the console",
                      "الملف launch.ini غير موجود على الجهاز"),
    "plugin_missing": ("NetISO.xex absent de la console ({path})",
                       "NetISO.xex is not on the console ({path})",
                       "الملف NetISO.xex غير موجود على الجهاز ({path})"),
    "plugin_other_version": (
        "Attention : {path} n'est pas la version 1.0 de NetISO.xex fournie avec NetISO Manager. "
        "Les jeux se lanceront, mais le bouton Guide et les chargements rapides peuvent ne pas "
        "fonctionner. Supprimez ce fichier de la console puis relancez l'installation.",
        "Warning: {path} is not the NetISO.xex 1.0 shipped with NetISO Manager. Games will "
        "launch, but the Guide button and fast loading may not work. Delete that file from the "
        "console, then run the installation again.",
        "تنبيه: {path} ليس نسخة NetISO.xex 1.0 المرفقة مع NetISO Manager. ستعمل الألعاب، لكن زر "
        "Guide والتحميل السريع قد لا يعملان. احذف هذا الملف من الجهاز ثم أعد التثبيت."),
    "capture_no_slot": ("Pas de place libre dans launch.ini pour NetIsoCapture.xex : capture, vue et son en direct, "
                        "clips indisponibles. Libérez un emplacement plugin puis relancez l'installation.",
                        "No free slot in launch.ini for NetIsoCapture.xex: screenshot, live view, live sound and clips "
                        "will not work. Free a plugin slot, then run the setup again.",
                        "لا مكان فارغ في launch.ini لـ NetIsoCapture.xex: اللقطة والعرض والصوت المباشر والمقاطع لن تعمل. "
                        "أفرغ مكانا للإضافة ثم أعد التثبيت."),
    "plugin_uploaded": ("Plugin envoyé : {path}", "Plugin uploaded: {path}",
                        "تم إرسال الإضافة: {path}"),
    "address_written": ("Adresse du PC {ip} écrite dans {path}", "PC address {ip} written to {path}",
                        "تمت كتابة عنوان الحاسوب {ip} في {path}"),
    "address_fixed_log": (
        "L'adresse du PC a changé ({old} -> {ip}) : {path} corrigé. Redémarrez la console.",
        "The PC's address changed ({old} -> {ip}): {path} corrected. Restart the console.",
        "تغير عنوان الحاسوب ({old} -> {ip}): تم تصحيح {path}. أعد تشغيل الجهاز."),
    "network_public_log": (
        "Windows classe ce réseau comme Public : son pare-feu bloque la console.",
        "Windows treats this network as Public: its firewall blocks the console.",
        "يعتبر Windows هذه الشبكة عامة: جداره الناري يحجب الجهاز."),
    "packages_title": ("Données à installer", "Data to install", "بيانات للتثبيت"),
    "packages_ask": (
        "Ces jeux installés sur la console contiennent des données que la console n'a jamais "
        "installées. Celles qui sont cochées sont nécessaires pour jouer : sans elles, un jeu peut "
        "rester bloqué sur son écran de chargement (c'est le cas de Battlefield 4). Les autres sont "
        "des DLC ou des langues : cochez seulement ce qui vous sert, elles prennent de la place. "
        "Les fichiers passent par ce PC et sont vérifiés. Aurora doit rester ouvert pendant la copie.",
        "These games installed on the console hold data the console never installed. The ticked "
        "items are needed to play: without them, a game can stay on its loading screen "
        "(Battlefield 4 does). The others are DLC or languages: tick only what you use, they "
        "take space. The files go through this PC and are checked. Aurora must stay open during "
        "the copy.",
        "هذه الألعاب المثبتة على الجهاز تحتوي على بيانات لم يثبتها الجهاز أبدا. العناصر المحددة "
        "ضرورية للعب: بدونها قد تبقى اللعبة عالقة على شاشة التحميل (مثل Battlefield 4). أما الباقي "
        "فمحتوى إضافي أو لغات: حدد فقط ما تحتاجه لأنها تأخذ مساحة. تمر الملفات عبر هذا الحاسوب "
        "ويتم التحقق منها. يجب أن يبقى Aurora مفتوحا أثناء النسخ."),
    "packages_total": ("Total sélectionné : {size:.1f} Go", "Selected: {size:.1f} GB",
                       "المجموع المحدد: {size:.1f} جيغابايت"),
    "packages_install": ("Installer la sélection", "Install selected", "تثبيت المحدد"),
    "gigabytes": ("Go", "GB", "جيغابايت"),
    "megabytes": ("Mo", "MB", "ميغابايت"),
    "cancel": ("Annuler", "Cancel", "إلغاء"),
    # 2.0 window (NetISOManagerQt.pyw)
    "qt_tagline": ("Vos ISO restent sur le PC. Aurora reçoit les tuiles de lancement.",
                   "Your ISOs stay on the PC. Aurora gets the launch tiles.",
                   "ملفات ISO تبقى على الحاسوب. يستقبل Aurora اختصارات التشغيل."),
    "qt_focus": ("Plein écran : les jeux seulement (Échap pour revenir)", "Full screen: games only (Esc to go back)",
                 "ملء الشاشة: الألعاب فقط (Esc للرجوع)"),
    "qt_cover_size": ("Taille des jaquettes (ou Ctrl + molette)", "Cover size (or Ctrl + wheel)",
                      "حجم الأغلفة (أو Ctrl + عجلة الفأرة)"),
    "xenia_setting": ("Emplacement de Xenia", "Xenia location", "مكان Xenia"),
    "xenia_not_set": ("pas encore choisi", "not chosen yet", "لم يُحدَّد بعد"),
    "cover_unity": ("Importer depuis XboxUnity...", "Import from XboxUnity...", "استيراد من XboxUnity..."),
    "cover_unity_loading": ("Recherche sur XboxUnity...", "Looking on XboxUnity...", "جارٍ البحث في XboxUnity..."),
    "cover_unity_none": ("XboxUnity n'a pas de jaquette pour ce jeu, ou le site ne répond pas.",
                         "XboxUnity has no cover for this game, or the site is not answering.",
                         "لا يوجد غلاف لهذه اللعبة في XboxUnity، أو الموقع لا يستجيب."),
    "delete_pc": ("Supprimer du PC...", "Delete from the PC...", "حذف من الحاسوب..."),
    "delete_console": ("Supprimer de la console...", "Delete from the console...", "حذف من الجهاز..."),
    "delete_pc_ask": ("Mettre à la corbeille ?\n\n{files}\n\nVous pourrez les récupérer dans la corbeille de Windows. "
                      "La tuile quittera la console à la prochaine synchronisation.",
                      "Move to the Recycle Bin?\n\n{files}\n\nYou can get them back from the Windows Recycle Bin. "
                      "The tile leaves the console at the next sync.",
                      "نقل إلى سلة المحذوفات؟\n\n{files}\n\nيمكنك استعادتها من سلة محذوفات Windows. "
                      "سيُزال الاختصار من الجهاز عند المزامنة التالية."),
    "delete_pc_failed": ("Impossible de mettre à la corbeille : {path}\nRien d'autre n'a été supprimé. "
                         "Un disque réseau n'a pas de corbeille : supprimez ce fichier vous-même.",
                         "Could not move to the Recycle Bin: {path}\nNothing else was deleted. "
                         "A network drive has no Recycle Bin: delete this file yourself.",
                         "تعذّر النقل إلى سلة المحذوفات: {path}\nلم يُحذف أي شيء آخر. "
                         "لا توجد سلة محذوفات لقرص الشبكة: احذف هذا الملف بنفسك."),
    "delete_pc_done": ("{name} : mis à la corbeille.", "{name}: moved to the Recycle Bin.",
                       "{name}: نُقل إلى سلة المحذوفات."),
    "delete_playing": ("La console est en train de jouer à ce jeu.", "The console is playing this game.",
                       "الجهاز يشغّل هذه اللعبة الآن."),
    "delete_searching": ("Recherche de {name} sur la console...", "Looking for {name} on the console...",
                         "جارٍ البحث عن {name} في الجهاز..."),
    "delete_console_none": ("{name} n'est pas sur la console.", "{name} is not on the console.",
                            "{name} غير موجود في الجهاز."),
    "delete_console_ask": ("Supprimer définitivement de la console ?\n\n{paths}\n\n"
                           "Ça ne peut pas être annulé. Le jeu reste sur le PC.",
                           "Delete permanently from the console?\n\n{paths}\n\n"
                           "This cannot be undone. The game stays on the PC.",
                           "حذف نهائي من الجهاز؟\n\n{paths}\n\n"
                           "لا يمكن التراجع عن هذا. تبقى اللعبة على الحاسوب."),
    "delete_console_tile": ("Tuile : {name}", "Tile: {name}", "الاختصار: {name}"),
    "delete_console_done": ("{name} : supprimé de la console. Synchronisez pour récupérer sa tuile.",
                            "{name}: deleted from the console. Sync to get its tile back.",
                            "{name}: حُذف من الجهاز. زامِن لاستعادة اختصاره."),
    "delete_console_failed": ("Suppression interrompue : {error}", "Deletion stopped: {error}", "توقف الحذف: {error}"),
    "delete_refused": ("Dossier refusé, hors des dossiers de jeux : {path}",
                       "Folder refused, outside the game folders: {path}",
                       "مجلد مرفوض، خارج مجلدات الألعاب: {path}"),
    "cover_choose": ("Choisir une jaquette...", "Choose a cover...", "اختيار غلاف..."),
    "cover_reset": ("Reprendre la jaquette XboxUnity", "Use XboxUnity's cover again", "استعادة غلاف XboxUnity"),
    "cover_images": ("Images", "Images", "صور"),
    "cover_bad_image": ("Ce fichier n'est pas une image lisible.", "This file is not a readable picture.",
                        "هذا الملف ليس صورة قابلة للقراءة."),
    "qt_flow_pc": ("Vos ISO sur le disque", "Your ISOs on the disk", "ملفات ISO على القرص"),
    "qt_flow_netiso": ("Lecture en réseau", "Played over the network", "تشغيل عبر الشبكة"),
    "qt_flow_console": ("Tuiles dans Aurora", "Tiles in Aurora", "اختصارات في Aurora"),
    "qt_sources": ("Sources du PC", "PC sources", "مصادر الحاسوب"),
    "qt_games_pc": ("Jeux trouvés sur le PC", "Games found on the PC", "الألعاب الموجودة على الحاسوب"),
    "qt_console_aurora": ("Console & Aurora", "Console & Aurora", "الجهاز و Aurora"),
    "qt_address_check": ("Adresse à vérifier", "Address to check", "العنوان بحاجة إلى تحقق"),
    "qt_sync_settings": ("Réglages de synchronisation", "Sync settings", "إعدادات المزامنة"),
    "qt_subfolders": ("Sous-dossiers", "Subfolders", "المجلدات الفرعية"),
    "qt_autodetect": ("Nouveaux jeux auto", "New games auto", "الألعاب الجديدة تلقائيا"),
    "qt_guide": ("Guide", "Guide", "الدليل"),
    "qt_support": ("Soutenir le projet", "Support the project", "ادعم المشروع"),
    "qt_logins": ("Identifiants de connexion", "Login details", "بيانات الدخول"),
    "qt_destination": ("Dossier de destination sur la console", "Destination folder on the console",
                       "مجلد الوجهة على الجهاز"),
    "qt_fast_loading": ("Chargements rapides", "Fast loading", "تحميل سريع"),
    "qt_console_ok": ("Console connectée", "Console connected", "الجهاز متصل"),
    "qt_console_unreachable": ("Console injoignable", "Console not reachable", "تعذر الوصول إلى الجهاز"),
    "qt_running": ("Actif", "Running", "يعمل"),
    "qt_view_list": ("Liste", "List", "قائمة"),
    "qt_view_tiles": ("Tuiles", "Tiles", "اختصارات"),
    "qt_tools": ("Outils console", "Console tools", "أدوات الجهاز"),
    "qt_nav_games": ("Jeux", "Games", "الألعاب"),
    "qt_nav_folders": ("Dossiers", "Folders", "المجلدات"),
    "qt_nav_console": ("Console", "Console", "الجهاز"),
    "qt_nav_sync": ("Synchronisation", "Synchronization", "المزامنة"),
    "qt_nav_settings": ("Réglages", "Settings", "الإعدادات"),
    "qt_nav_log": ("Journal", "Log", "السجل"),
    "qt_nav_about": ("À propos", "About", "حول"),
    "qt_all": ("Tous les jeux ({count})", "All games ({count})", "كل الألعاب ({count})"),
    "qt_isos": ("ISO ({count})", "ISO files ({count})", "ملفات ISO ({count})"),
    "qt_folders": ("Dossiers de jeu ({count})", "Game folders ({count})", "مجلدات الألعاب ({count})"),
    "qt_search": ("Rechercher un jeu...", "Search a game...", "ابحث عن لعبة..."),
    "qt_server": ("Serveur NetISO", "NetISO server", "خادم NetISO"),
    "qt_ready": ("Prêt", "Ready", "جاهز"),
    "qt_port": ("Port", "Port", "المنفذ"),
    "qt_actions": ("Actions rapides", "Quick actions", "إجراءات سريعة"),
    "package_copying": ("Copie des données de {game} ({size:.1f} Go)...",
                        "Copying the data of {game} ({size:.1f} GB)...",
                        "نسخ بيانات {game} ({size:.1f} جيغابايت)..."),
    "packages_done": ("{count} paquet(s) installé(s) et vérifié(s).",
                      "{count} package(s) installed and checked.",
                      "تم تثبيت {count} حزمة والتحقق منها."),
    "packages_failed": ("Installation interrompue après {count} paquet(s) : {error}",
                        "Installation stopped after {count} package(s): {error}",
                        "توقف التثبيت بعد {count} حزمة: {error}"),
    "aurora_refreshed": ("Aurora relancé pour mettre à jour sa liste de jeux.",
                         "Aurora restarted to bring its game list up to date.",
                         "تمت إعادة تشغيل Aurora لتحديث قائمة الألعاب."),
    "network_public_ask": (
        "Le passer en Privé maintenant ? Windows va demander l'autorisation administrateur. "
        "Répondez non si vous êtes sur un réseau public (hôtel, café...).",
        "Set it to Private now? Windows will ask for administrator permission. Answer no if you "
        "are on a public network (hotel, café...).",
        "تحويلها إلى خاصة الآن؟ سيطلب Windows إذن المسؤول. أجب بلا إذا كنت على شبكة عامة "
        "(فندق، مقهى...)."),
    "network_private_asked": ("Demande envoyée à Windows : passage du réseau en Privé.",
                              "Request sent to Windows: network set to Private.",
                              "تم إرسال الطلب إلى Windows: تحويل الشبكة إلى خاصة."),
    "network_public_dialog": (
        "Windows classe le réseau de ce PC comme « Public ». Dans ce cas son pare-feu bloque la "
        "console, et les jeux s'arrêtent avec « PC not reachable ».\n\nSi c'est votre réseau "
        "domestique : Paramètres Windows > Réseau et Internet > Ethernet (ou Wi-Fi) > Type de "
        "profil réseau > Privé.\n\nWindows le fait parfois tout seul après un redémarrage de la box.",
        "Windows treats this PC's network as \"Public\". Its firewall then blocks the console, "
        "and games stop with \"PC not reachable\".\n\nIf this is your home network: Windows "
        "Settings > Network & internet > Ethernet (or Wi-Fi) > Network profile type > Private."
        "\n\nWindows sometimes does this on its own after the router restarts.",
        "يعتبر Windows شبكة هذا الحاسوب «عامة». عندها يحجب جداره الناري الجهاز وتتوقف الألعاب "
        "برسالة «PC not reachable».\n\nإذا كانت هذه شبكة منزلك: إعدادات Windows > الشبكة "
        "والإنترنت > Ethernet (أو Wi-Fi) > نوع ملف تعريف الشبكة > خاصة.\n\nقد يفعل Windows ذلك "
        "تلقائيا بعد إعادة تشغيل الموجه."),
    "address_fixed_dialog": (
        "L'adresse de ce PC sur le réseau a changé (souvent après un redémarrage de la box). "
        "NetISO Manager vient de l'écrire sur la console.\n\nRedémarrez la console pour que les "
        "jeux se lancent de nouveau.\n\nPour éviter que cela se reproduise, réservez une adresse "
        "fixe pour ce PC et pour la console dans les réglages de votre box.",
        "This PC's address on the network changed (often after the router restarts). NetISO "
        "Manager has just written it on the console.\n\nRestart the console so games launch "
        "again.\n\nTo stop this from happening again, reserve a fixed address for this PC and "
        "for the console in your router's settings.",
        "تغير عنوان هذا الحاسوب على الشبكة (غالبا بعد إعادة تشغيل الموجه). كتبه NetISO Manager "
        "على الجهاز الآن.\n\nأعد تشغيل الجهاز لكي تعمل الألعاب من جديد.\n\nلتجنب تكرار ذلك، "
        "احجز عنوانا ثابتا لهذا الحاسوب وللجهاز في إعدادات الموجه."),
    "ini_updated": ("{path} mis à jour (copie : launch.ini.netiso.bak)",
                    "{path} updated (backup: launch.ini.netiso.bak)",
                    "تم تحديث {path} (نسخة احتياطية: launch.ini.netiso.bak)"),
    "bad_tiles_folder": ("dossier des tuiles invalide : {path}. Indiquez un dossier dédié, par "
                         "exemple /Hdd1/NetISO.",
                         "invalid tiles folder: {path}. Use a dedicated folder such as /Hdd1/NetISO.",
                         "مجلد الاختصارات غير صالح: {path}. استخدم مجلدا خاصا مثل /Hdd1/NetISO."),
    "backup_saved": ("Copie de sécurité de la liste d'Aurora enregistrée : {path}",
                     "Safety copy of Aurora's list saved: {path}",
                     "تم حفظ نسخة احتياطية من قائمة Aurora: {path}"),
    "cleanup_description": ("Retire de la liste d'Aurora les tuiles NetISO qui n'existent plus",
                            "Removes NetISO tiles that no longer exist from Aurora's list",
                            "Removes NetISO tiles that no longer exist from Aurora's list"),
    "cleanup_question": ("Retirer {count} ancienne(s) entree(s) NetISO de la liste ? Vos jeux ne sont pas touches.",
                         "Remove {count} old NetISO entries from the list? Your games are not touched.",
                         "Remove {count} old NetISO entries from the list? Your games are not touched."),
    "cleanup_done": ("Termine. La liste va se rafraichir.", "Done. The list will refresh.",
                     "Done. The list will refresh."),
    "cleanup_ready": (
        "Aurora affiche encore {count} ancienne(s) tuile(s). Pour les retirer : dans Aurora, "
        "ouvrez les scripts utilitaires et lancez « NetISO Cleanup ».",
        "Aurora still shows {count} old tile(s). To remove them: in Aurora, open the utility "
        "scripts and run \"NetISO Cleanup\".",
        "ما زال Aurora يعرض {count} اختصارا قديما. لإزالتها: افتح سكربتات الأدوات في Aurora وشغل "
        "«NetISO Cleanup»."),
    # ISO reading
    "no_partition": ("partition de jeu introuvable", "game partition not found",
                     "لم يتم العثور على قسم اللعبة"),
    "iso_truncated": ("ISO incomplet : le fichier est plus court que le disque (téléchargement ou "
                      "copie interrompu). Le jeu planterait sur la console.",
                      "incomplete ISO: the file is shorter than the disc (interrupted download or "
                      "copy). The game would crash on the console.",
                      "ملف ISO ناقص: الملف أقصر من القرص (تنزيل أو نسخ متوقف). ستتعطل اللعبة على "
                      "الجهاز."),
    "file_missing": ("{name} absent de la racine du disque", "{name} missing from the disc root",
                     "الملف {name} غير موجود في جذر القرص"),
    "not_xex2": ("default.xex n'est pas un fichier XEX2", "default.xex is not an XEX2 file",
                 "الملف default.xex ليس بصيغة XEX2"),
    "no_exec_info": ("default.xex sans en-tête d'exécution", "default.xex has no execution info",
                     "الملف default.xex لا يحتوي على معلومات التشغيل"),
    "bad_stub": ("lanceur inattendu : empreinte d'en-tête non reconnue",
                 "unexpected launcher: header hash not recognised",
                 "ملف تشغيل غير متوقع: بصمة الترويسة غير معروفة"),
}

_ORDER = ("fr", "en", "ar")
_current = "en"


def set_language(code):
    global _current
    _current = code if code in LANGUAGES else "en"


def language():
    return _current


def tr(key, **values):
    text = _TEXTS[key][_ORDER.index(_current)]
    return text.format(**values) if values else text
