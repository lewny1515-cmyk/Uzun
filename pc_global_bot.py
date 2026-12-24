#!/usr/bin/env python3
"""Autonomous PC-tips channels in English (en) and Spanish (es): Shorts + long videos.

  python pc_global_bot.py auto                 # produce whatever is due
  python pc_global_bot.py check                # tell GitHub Actions if anything is due
  python pc_global_bot.py run en shorts|uzun   # force one upload now
  python pc_global_bot.py test es shorts|uzun  # render only, no upload
  python pc_global_bot.py token en             # get a refresh token on your own computer
"""
import asyncio, bisect, difflib, json, math, os, random, re, subprocess, sys, tempfile, time, traceback, wave
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import numpy as np
    import requests
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # "check" runs before the packages are installed
    if "check" not in sys.argv:
        raise

UTC = timezone.utc
W, H, FPS, SR = 1080, 1920, 30, 48000
KALP = Path("heartbeat_global.txt")
SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.force-ssl"]
MODELLER = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-flash-latest",
            "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
OLU_MODELLER = set()  # models that failed in this run

# Schedule in UTC: (weekdays or None for daily, times). Monday = 0.
TAKVIM = {("en", "shorts"): (None, [(15, 0), (21, 0)]),
          ("es", "shorts"): (None, [(16, 0), (22, 0)]),
          ("en", "uzun"): ((1, 4), [(19, 0)]),   # Tuesday, Friday
          ("es", "uzun"): ((2, 6), [(20, 0)])}   # Wednesday, Sunday

YASAK = re.compile(
    r"(regedit|registry|registro de windows|reg (add|delete)|bcdedit|diskpart|format [a-z]:|system32|bios|uefi|"
    r"overclock|voltage|voltaje|page ?file|archivo de paginaci|services\.msc|remove-item|del /|rmdir|takeown|"
    r"icacls|crack|activation|activaci[oó]n|kms|https?://|"
    r"(format|wipe) (the|your) (drive|disk)|formatea(r)? (el|tu) (disco|unidad)|"
    r"(disable|turn off|desactiva|apaga|deshabilita).{0,25}(defender|firewall|cortafuegos|antivirus|"
    r"windows update|actualizaci))", re.I)

LIBRARY_EN = r"""
ram|Find the RAM hog|Ctrl + Shift + Esc;Processes tab;Click the Memory column|Shows which apps use the most RAM
ram|Top 5 RAM processes|>Get-Process | Sort-Object WS -Descending | Select-Object -First 5|Only lists them, closes nothing
ram|Sleep background tabs|Chrome > Settings;Performance;Memory Saver: On|Reduces RAM used by inactive tabs
ram|Edge sleeping tabs|Edge > Settings;System and performance;Turn on sleeping tabs|Idle tabs use less RAM
ram|Check your RAM speed|>Get-CimInstance Win32_PhysicalMemory | Select Capacity, Speed|Shows RAM capacity and speed
ram|Memory health test|Win + R;Type mdsched, Enter;Save your work, restart|Helps detect faulty RAM
ram|Resource Monitor|Win + R;Type resmon, Enter;Memory tab|Shows detailed memory usage
fps|Game Mode|Win + I;Gaming > Game Mode;Turn it On|Limits background activity, gains vary by system
fps|Pick the fast GPU per game|Settings > System > Display;Graphics;Game: High performance|Makes a laptop use the powerful GPU
fps|Turn off background recording|Win + I;Gaming > Captures;Record in background: Off|Removes recording overhead
fps|Raise the power mode|Win + I;System > Power;Best performance|May boost laptops, but drains battery faster
fps|Set your monitor Hz|Settings > System > Display;Advanced display;Pick the highest refresh rate|Improves smoothness, not actual FPS
fps|Xbox Game Bar FPS counter|Win + G;Performance widget;Open the FPS graph|Lets you measure FPS
fps|Windowed game optimizations|Settings > System > Display;Graphics;Optimizations for windowed games: On|Can lower latency in windowed games on Windows 11
fps|Check DirectX info|Win + R;Type dxdiag, Enter;Display tab|Shows your GPU and driver
hizmet|Stop background apps|Win + I;Apps > Installed apps;Advanced options: Background Never|Stops supported apps running in the background
hizmet|Delivery Optimization sharing|Settings > Windows Update;Advanced options;Delivery Optimization: Off|Stops sending updates to other PCs
hizmet|Hide the widgets button|Win + I;Personalization > Taskbar;Widgets: Off|Less distraction and a bit less background load
hizmet|Turn off noisy notifications|Win + I;System > Notifications;Switch off unneeded apps|Fewer interruptions while gaming or working
hizmet|Uninstall unused programs|Win + R;Type appwiz.cpl, Enter;Research unknown ones first|Frees disk space and may reduce background load
cmd|Repair system files|>sfc /scannow|Scans and repairs Windows system files (admin)
cmd|Repair the Windows image|>DISM /Online /Cleanup-Image /RestoreHealth|Repairs the Windows component store (admin)
cmd|Update all your apps|>winget upgrade --all|Updates the apps that winget recognizes
cmd|Battery health report|>powercfg /batteryreport|Creates a laptop battery capacity report
cmd|Energy problem report|>powercfg /energy|Watches for 60 seconds and reports power issues (admin)
cmd|System info in one command|>systeminfo|Lists Windows, CPU and RAM details
cmd|List your drivers|>driverquery|Lists installed drivers
cmd|Timed shutdown|>shutdown /s /t 3600;>shutdown /a|First shuts down in one hour, second cancels it
cmd|Scan the disk for errors|>chkdsk C: /scan|Scans the disk while Windows runs (admin)
cmd|Verify a file hash|>certutil -hashfile dosya.iso SHA256|Helps verify a download is not corrupted
ping|Measure your ping properly|>ping 8.8.8.8 -n 20|Measures latency and packet loss, does not lower it
ping|Where does the delay start|>tracert 8.8.8.8|Shows delay along the route
ping|Flush the DNS cache|>ipconfig /flushdns|Can fix sites not loading, does not lower game ping
ping|Switch to a cable|Plug in an Ethernet cable;Turn Wi-Fi off;Measure ping again|Usually reduces latency swings at home
ping|Wi-Fi signal quality|>netsh wlan show interfaces|Shows signal, channel and link speed
ping|Pause update downloads|Win + I;Windows Update;Pause updates for 1 week|Avoids ping spikes from downloads while gaming
ping|Who is using your internet|Ctrl + Shift + Esc;Performance > Resource Monitor;Network tab|Shows which program uses bandwidth
ping|Use 5 GHz Wi-Fi|Open the Wi-Fi list;Choose the 5 GHz network;Stay near the router|Can be faster with less interference up close
ping|Test server access|>Test-NetConnection google.com|Shows whether the connection works
disk|Clear temporary files|Win + R;Type %temp%, Enter;Select all, delete (skip files in use)|Frees space used by temporary files
disk|Storage Sense|Win + I;System > Storage;Storage Sense: On|Cleans temporary files automatically
disk|Cleanup recommendations|Win + I;System > Storage;Cleanup recommendations|Shows large and unused files, review before deleting
disk|Disk Cleanup tool|Win + R;Type cleanmgr, Enter;Clean up system files|Removes old update leftovers
disk|Run SSD TRIM|>Optimize-Volume -DriveLetter C -ReTrim -Verbose|Tells the SSD about free blocks (admin, if C is an SSD)
disk|Is TRIM enabled|>fsutil behavior query DisableDeleteNotify|A result of 0 means TRIM is enabled
disk|Check disk health|>Get-PhysicalDisk|Shows the health status of your disks
disk|List free space|>Get-Volume|Shows free space on each drive
disk|Optimize drives|Win + R;Type dfrgui, Enter;Select a drive: Optimize|TRIM on SSDs, defrag on hard drives
gpu|NVIDIA power management|NVIDIA Control Panel;Manage 3D settings > Program;Power: Prefer maximum performance|Can reduce clock swings in the chosen game
gpu|NVIDIA low latency|NVIDIA Control Panel;Manage 3D settings;Low Latency Mode: On|Lowers input lag in some games
gpu|Enable G-SYNC|NVIDIA Control Panel;Set up G-SYNC;Enable on a supported monitor|Reduces screen tearing
gpu|AMD Anti-Lag|AMD Software;Gaming tab > Graphics;Radeon Anti-Lag: On|Lowers input lag in supported games
gpu|AMD metrics overlay|AMD Software;Performance > Metrics;Turn on the overlay|Shows FPS and temperatures
gpu|Update your GPU driver|Find your card with dxdiag;Official NVIDIA or AMD app;Check for updates|May bring fixes for new games
gpu|Reset the graphics driver|Win + Ctrl + Shift + B|Restarts the graphics driver if the screen freezes
baslangic|Trim startup apps|Ctrl + Shift + Esc;Startup apps;Disable what you don't need|Can speed up boot, leave antivirus on
baslangic|Startup list in Settings|Win + I;Apps > Startup;Switch off unneeded ones|Shows high impact programs
baslangic|Startup folder|Win + R;Type shell:startup, Enter;Remove unneeded shortcuts|Manages shortcuts that run at sign-in
baslangic|What runs at boot|>Get-CimInstance Win32_StartupCommand | Select Name, Command|Only lists startup commands
baslangic|Do a real restart|Start menu;Power;Restart|Reloads the kernel, unlike shutdown with Fast Startup
kisayol|Clipboard history|Win + V;Click Turn on|Shows things you copied earlier
kisayol|Snip the screen|Win + Shift + S;Select an area;Paste with Ctrl + V|Copies just the part you want
kisayol|Reopen a closed tab|Ctrl + Shift + T|Reopens the last closed browser tab
kisayol|Snap windows side by side|Win + Left Arrow;Pick the other window|Places two windows next to each other
kisayol|Virtual desktops|Win + Ctrl + D;Win + Ctrl + Left or Right|Separate desktops for work and games
kisayol|Emoji panel|Win + Period|Adds emoji and symbols anywhere
kisayol|Voice typing|Click a text box;Win + H|Types what you say in supported languages
kisayol|Show the desktop|Win + D;Win + D again|Hides and restores all windows
kisayol|Lock your PC|Win + L|Protects your PC when you step away
kisayol|Hidden power menu|Win + X|Quick access to admin tools
kisayol|Record your screen|Win + Shift + R;Select an area;Start|Records video with Windows 11 Snipping Tool
kisayol|Copy a file path|Select the file;Ctrl + Shift + C|Copies the full path on Windows 11
gizli|Show file extensions|File Explorer;View > Show;File name extensions|Helps you spot fake .exe files
gizli|End task from the taskbar|Win + I;System > For developers;End task: On|Right-click to close frozen apps on Windows 11
gizli|Focus sessions|Open the Clock app;Focus sessions;Set the time, start|Silences notifications to help you focus
gizli|Night light|Win + I;System > Display;Night light: On|Makes the screen warmer at night
gizli|Reliability Monitor|Win + R;Type perfmon /rel, Enter;Click the red marks|Shows which program crashed and when
bakim|Find your Windows version|Win + R;Type winver, Enter|Shows version and build number
bakim|Run a virus scan|Windows Security;Virus and threat protection;Quick scan|Scans with the built-in Defender
bakim|Create a restore point|Search: Create a restore point;Protection for C: On;Create|Lets you roll back system settings
bakim|Clean the dust|Shut down and unplug;Hold the fan still;Use compressed air|Can reduce slowdowns caused by heat
bakim|Windows updates|Win + I;Windows Update;Check for updates|Installs security and bug fixes
bakim|File History backup|Plug in an external drive;Search: File History;Turn on|Backs up your personal files regularly
"""

LIBRARY_ES = r"""
ram|Encuentra qué gasta tu RAM|Ctrl + Shift + Esc;Pestaña Procesos;Clic en la columna Memoria|Muestra las apps que más RAM usan
ram|Top 5 procesos en RAM|>Get-Process | Sort-Object WS -Descending | Select-Object -First 5|Solo los muestra, no cierra nada
ram|Duerme pestañas en Chrome|Chrome > Configuración;Rendimiento;Ahorro de memoria: Activado|Reduce la RAM de las pestañas inactivas
ram|Pestañas en suspensión de Edge|Edge > Configuración;Sistema y rendimiento;Activa las pestañas en suspensión|Las pestañas inactivas gastan menos RAM
ram|Mira la velocidad de tu RAM|>Get-CimInstance Win32_PhysicalMemory | Select Capacity, Speed|Muestra capacidad y velocidad de la RAM
ram|Prueba la memoria|Win + R;Escribe mdsched, Enter;Guarda todo y reinicia|Ayuda a detectar RAM defectuosa
ram|Monitor de recursos|Win + R;Escribe resmon, Enter;Pestaña Memoria|Muestra el uso detallado de memoria
fps|Modo de juego|Win + I;Juegos > Modo de juego;Actívalo|Limita tareas en segundo plano, la mejora varía
fps|GPU potente para tu juego|Configuración > Sistema > Pantalla;Gráficos;Juego: Alto rendimiento|Hace que el portátil use la GPU potente
fps|Apaga la grabación de fondo|Win + I;Juegos > Capturas;Grabar en segundo plano: No|Quita la carga de la grabación
fps|Sube el modo de energía|Win + I;Sistema > Energía;Mejor rendimiento|Puede ayudar en portátiles, gasta más batería
fps|Ajusta los Hz del monitor|Configuración > Sistema > Pantalla;Pantalla avanzada;Elige la frecuencia más alta|Mejora la fluidez, no los FPS reales
fps|Contador FPS de Game Bar|Win + G;Widget Rendimiento;Abre el gráfico de FPS|Te permite medir los FPS
fps|Optimizar juegos en ventana|Configuración > Sistema > Pantalla;Gráficos;Optimizaciones para juegos en ventana: Sí|Puede reducir latencia en ventana en Windows 11
fps|Info de DirectX|Win + R;Escribe dxdiag, Enter;Pestaña Pantalla|Muestra tu tarjeta gráfica y controlador
hizmet|Frena apps en segundo plano|Win + I;Aplicaciones > Instaladas;Opciones avanzadas: Segundo plano Nunca|Evita que apps compatibles sigan activas
hizmet|Optimización de distribución|Configuración > Windows Update;Opciones avanzadas;Optimización de distribución: No|Deja de enviar actualizaciones a otros equipos
hizmet|Oculta los widgets|Win + I;Personalización > Barra de tareas;Widgets: No|Menos distracción y algo menos de carga
hizmet|Apaga notificaciones molestas|Win + I;Sistema > Notificaciones;Desactiva las innecesarias|Menos interrupciones al jugar o trabajar
hizmet|Desinstala lo que no usas|Win + R;Escribe appwiz.cpl, Enter;Investiga antes lo que no conozcas|Libera espacio y puede bajar la carga
cmd|Repara archivos del sistema|>sfc /scannow|Analiza y repara archivos de Windows (administrador)
cmd|Repara la imagen de Windows|>DISM /Online /Cleanup-Image /RestoreHealth|Repara los componentes de Windows (administrador)
cmd|Actualiza todas tus apps|>winget upgrade --all|Actualiza las apps que winget reconoce
cmd|Informe de batería|>powercfg /batteryreport|Crea un informe de capacidad de la batería
cmd|Informe de energía|>powercfg /energy|Observa 60 segundos y reporta problemas (administrador)
cmd|Info del sistema al instante|>systeminfo|Lista datos de Windows, CPU y RAM
cmd|Lista tus controladores|>driverquery|Muestra los controladores instalados
cmd|Apagado programado|>shutdown /s /t 3600;>shutdown /a|El primero apaga en una hora, el segundo lo cancela
cmd|Busca errores en el disco|>chkdsk C: /scan|Analiza el disco con Windows abierto (administrador)
cmd|Verifica un archivo|>certutil -hashfile dosya.iso SHA256|Ayuda a comprobar que la descarga está bien
ping|Mide bien tu ping|>ping 8.8.8.8 -n 20|Mide latencia y pérdida, no la reduce
ping|Dónde empieza el retraso|>tracert 8.8.8.8|Muestra el retraso en la ruta
ping|Vacía la caché DNS|>ipconfig /flushdns|Puede arreglar webs que no cargan, no baja el ping
ping|Pásate al cable|Conecta un cable Ethernet;Apaga el Wi-Fi;Mide el ping otra vez|Suele reducir las variaciones de latencia
ping|Calidad de tu Wi-Fi|>netsh wlan show interfaces|Muestra señal, canal y velocidad
ping|Pausa las actualizaciones|Win + I;Windows Update;Pausar 1 semana|Evita picos de ping por descargas
ping|Quién usa tu internet|Ctrl + Shift + Esc;Rendimiento > Monitor de recursos;Pestaña Red|Muestra qué programa usa el ancho de banda
ping|Usa Wi-Fi de 5 GHz|Abre la lista Wi-Fi;Elige la red de 5 GHz;Quédate cerca del router|De cerca puede ser más rápido y estable
ping|Prueba la conexión|>Test-NetConnection google.com|Muestra si la conexión funciona
disk|Borra archivos temporales|Win + R;Escribe %temp%, Enter;Selecciona todo y borra (omite los que están en uso)|Libera espacio de archivos temporales
disk|Sensor de almacenamiento|Win + I;Sistema > Almacenamiento;Sensor de almacenamiento: Sí|Limpia temporales automáticamente
disk|Recomendaciones de limpieza|Win + I;Sistema > Almacenamiento;Recomendaciones de limpieza|Muestra archivos grandes, revisa antes de borrar
disk|Liberador de espacio|Win + R;Escribe cleanmgr, Enter;Limpiar archivos del sistema|Quita restos de actualizaciones antiguas
disk|TRIM para tu SSD|>Optimize-Volume -DriveLetter C -ReTrim -Verbose|Avisa al SSD de bloques libres (administrador, si C es SSD)
disk|Comprueba si TRIM está activo|>fsutil behavior query DisableDeleteNotify|Un 0 significa que TRIM está activo
disk|Salud de tus discos|>Get-PhysicalDisk|Muestra el estado de tus discos
disk|Mira el espacio libre|>Get-Volume|Muestra el espacio libre por unidad
disk|Optimiza las unidades|Win + R;Escribe dfrgui, Enter;Elige unidad: Optimizar|TRIM en SSD, desfragmenta discos duros
gpu|Energía en NVIDIA|Panel de control de NVIDIA;Controlar configuración 3D > Programa;Energía: Máximo rendimiento|Puede evitar caídas de frecuencia en el juego
gpu|Baja latencia NVIDIA|Panel de control de NVIDIA;Controlar configuración 3D;Modo de latencia baja: Activado|Reduce el retraso de entrada en algunos juegos
gpu|Activa G-SYNC|Panel de control de NVIDIA;Configurar G-SYNC;Actívalo en un monitor compatible|Reduce el desgarro de pantalla
gpu|AMD Anti-Lag|AMD Software;Juegos > Gráficos;Radeon Anti-Lag: Activado|Reduce el retraso en juegos compatibles
gpu|Métricas de AMD|AMD Software;Rendimiento > Métricas;Activa la superposición|Muestra FPS y temperaturas
gpu|Actualiza el driver gráfico|Mira tu tarjeta con dxdiag;App oficial de NVIDIA o AMD;Buscar actualizaciones|Puede traer arreglos para juegos nuevos
gpu|Reinicia el driver gráfico|Win + Ctrl + Shift + B|Reinicia el controlador si la imagen se congela
baslangic|Recorta apps de inicio|Ctrl + Shift + Esc;Aplicaciones de arranque;Deshabilita las que no uses|Puede acelerar el arranque, deja el antivirus
baslangic|Inicio desde Configuración|Win + I;Aplicaciones > Inicio;Apaga las innecesarias|Muestra los programas de alto impacto
baslangic|Carpeta de inicio|Win + R;Escribe shell:startup, Enter;Quita accesos que no uses|Gestiona lo que se abre al iniciar sesión
baslangic|Qué arranca con tu PC|>Get-CimInstance Win32_StartupCommand | Select Name, Command|Solo muestra los comandos de inicio
baslangic|Reinicia de verdad|Menú Inicio;Encendido;Reiniciar|Recarga el núcleo, a diferencia del inicio rápido
kisayol|Historial del portapapeles|Win + V;Pulsa Activar|Muestra lo que copiaste antes
kisayol|Recorta la pantalla|Win + Shift + S;Elige el área;Pega con Ctrl + V|Copia solo la parte que quieres
kisayol|Recupera una pestaña|Ctrl + Shift + T|Reabre la última pestaña cerrada
kisayol|Ventanas lado a lado|Win + Flecha izquierda;Elige la otra ventana|Coloca dos ventanas juntas
kisayol|Escritorios virtuales|Win + Ctrl + D;Win + Ctrl + Izquierda o Derecha|Escritorios separados para trabajo y juego
kisayol|Panel de emojis|Win + Punto|Añade emojis y símbolos donde sea
kisayol|Dictado por voz|Clic en un cuadro de texto;Win + H|Escribe lo que dices en idiomas compatibles
kisayol|Muestra el escritorio|Win + D;Win + D otra vez|Oculta y recupera todas las ventanas
kisayol|Bloquea tu PC|Win + L|Protege tu equipo cuando te alejas
kisayol|Menú oculto|Win + X|Acceso rápido a herramientas de administración
kisayol|Graba tu pantalla|Win + Shift + R;Elige el área;Iniciar|Graba video con Recortes de Windows 11
kisayol|Copia la ruta de un archivo|Selecciona el archivo;Ctrl + Shift + C|Copia la ruta completa en Windows 11
gizli|Muestra las extensiones|Explorador de archivos;Ver > Mostrar;Extensiones de nombre de archivo|Te ayuda a detectar falsos .exe
gizli|Finalizar tarea desde la barra|Win + I;Sistema > Para programadores;Finalizar tarea: Sí|Cierra apps colgadas con clic derecho en Windows 11
gizli|Sesiones de concentración|Abre la app Reloj;Sesiones de concentración;Elige el tiempo e inicia|Silencia avisos para concentrarte
gizli|Luz nocturna|Win + I;Sistema > Pantalla;Luz nocturna: Activada|Pone la pantalla más cálida de noche
gizli|Monitor de confiabilidad|Win + R;Escribe perfmon /rel, Enter;Clic en las marcas rojas|Muestra qué programa falló y cuándo
bakim|Tu versión de Windows|Win + R;Escribe winver, Enter|Muestra versión y compilación
bakim|Analiza en busca de virus|Seguridad de Windows;Protección antivirus y contra amenazas;Examen rápido|Analiza con Defender integrado
bakim|Crea un punto de restauración|Busca: Crear un punto de restauración;Protección de C: Activada;Crear|Permite volver atrás en ajustes del sistema
bakim|Limpia el polvo|Apaga y desenchufa;Sujeta el ventilador;Usa aire comprimido|Puede reducir lentitud por calor
bakim|Actualiza Windows|Win + I;Windows Update;Buscar actualizaciones|Instala parches de seguridad y errores
bakim|Copia con Historial de archivos|Conecta un disco externo;Busca: Historial de archivos;Activar|Respalda tus archivos personales
"""

KOMUTLAR = {a.strip()[1:] for s in LIBRARY_EN.strip().splitlines()
            for a in s.split("|", 2)[2].rsplit("|", 1)[0].split(";") if a.startswith(">")}

DILLER = {
    "en": {
        "language": "American English", "voice": "en-US-ChristopherNeural", "piper": "en_US-ryan-medium",
        "secret": "YT_REFRESH_TOKEN_EN", "library": LIBRARY_EN,
        "short_list": "Quick PC Tips", "long_list": "PC Speed and FPS Guides",
        "hashtags": " #shorts #pctips #windows #fps #computer",
        "tags": ["speed up pc", "boost fps", "free up ram", "windows 11", "windows 10", "lower ping", "pc tips"],
        "comments": ["Did it work for you? How many GB or FPS did you get back? Comment below! 👇",
                     "Tried it? Tell us: did it help or not? 👇",
                     "What should we fix next: FPS, ping or slow startup? 👇"],
        "steps_head": "STEP BY STEP", "effect_head": "What it does", "save_line": "Save it for later.",
        "see_long": "Full guides are in the '{}' playlist on this channel.",
        "cta": "SAVE & COMMENT", "admin": "PowerShell (Admin)", "type_hint": "Type it exactly, then press Enter",
        "step": "Step", "intro_tag": "Intro", "outro_tag": "Recap", "guide_title": "PC Speed-Up Guide",
        "badge": "{} SAFE TWEAKS", "hook_screen": "DID YOU KNOW THIS?",
        "covers": ["SLOW PC FIX", "FPS AND SPEED", "STOP THE LAG", "HIDDEN WINDOWS SETTINGS", "PC CARE GUIDE"],
        "hook": "Stop, you need to know this: {}!", "lead": "If your PC is acting up, try this simple thing first.",
        "first": "First: {}.", "next": ["Next step: {}.", "Now do this: {}."],
        "command": "Type the command you see on screen and press Enter.",
        "benefit": "So what does it do? {}. Follow the steps on screen in order.",
        "close": "Save this video for later and tell me your result in the comments. Because if you didn't know this...",
        "long_intro": "Is your computer lagging? Don't reinstall everything just yet. In this video I'll walk you "
                      "through safe settings, step by step. Not every one gives the same result on every PC, so "
                      "try the ones that fit you. Stay until the end, the setting you need most might be there.",
        "long_outro": "That's it. Which one helped you the most? Tell me in the comments. For quick tips, check "
                      "the Quick PC Tips playlist on this channel, and save this video for later.",
        "tip_lead": "Next tip: {}. Follow along on screen.", "tip_do": "Now do this: {}.",
        "tip_end": "Here is what you get: {}. Check the result on your own computer.",
        "long_title": "{} Safe PC Tweaks: {} and More | Windows 10/11",
        "long_desc": "PC speed-up and maintenance guide. Results vary by system.",
    },
    "es": {
        "language": "Latin American Spanish", "voice": "es-MX-JorgeNeural", "piper": "es_MX-ald-medium",
        "secret": "YT_REFRESH_TOKEN_ES", "library": LIBRARY_ES,
        "short_list": "Trucos rápidos de PC", "long_list": "Guías para acelerar tu PC y subir FPS",
        "hashtags": " #shorts #pc #windows #fps #trucospc",
        "tags": ["acelerar pc", "subir fps", "liberar ram", "windows 11", "windows 10", "bajar ping", "trucos pc"],
        "comments": ["¿Te funcionó? ¿Cuántos GB o FPS ganaste? ¡Cuéntame en los comentarios! 👇",
                     "¿Lo probaste? Dime si te sirvió o no 👇",
                     "¿Qué arreglamos después: FPS, ping o el arranque lento? 👇"],
        "steps_head": "PASO A PASO", "effect_head": "Para qué sirve", "save_line": "Guárdalo para después.",
        "see_long": "Las guías completas están en la lista '{}' del canal.",
        "cta": "GUARDA Y COMENTA", "admin": "PowerShell (Administrador)",
        "type_hint": "Escríbelo igual y pulsa Enter",
        "step": "Paso", "intro_tag": "Inicio", "outro_tag": "Resumen", "guide_title": "Guía para acelerar tu PC",
        "badge": "{} AJUSTES SEGUROS", "hook_screen": "¿SABÍAS ESTO?",
        "covers": ["PC LENTA: SOLUCIÓN", "FPS Y VELOCIDAD", "ADIÓS AL LAG", "AJUSTES OCULTOS WINDOWS",
                   "CUIDA TU PC"],
        "hook": "Espera, tienes que saber esto: {}.", "lead": "Si tu PC falla, prueba primero esta cosa sencilla.",
        "first": "Primero: {}.", "next": ["Siguiente paso: {}.", "Ahora haz esto: {}."],
        "command": "Escribe el comando que ves en pantalla y pulsa Enter.",
        "benefit": "¿Y para qué sirve? {}. Sigue los pasos en orden.",
        "close": "Guarda este video y cuéntame el resultado en los comentarios. Porque si no sabías esto...",
        "long_intro": "¿Tu computadora va lenta? No la formatees todavía. En este video te muestro ajustes seguros, "
                      "paso a paso. No todos dan el mismo resultado en cada PC, así que prueba los que te sirvan. "
                      "Quédate hasta el final, quizá ahí está el que más necesitas.",
        "long_outro": "Eso es todo. ¿Cuál te sirvió más? Dímelo en los comentarios. Para trucos cortos mira la "
                      "lista Trucos rápidos de PC del canal, y guarda este video.",
        "tip_lead": "Siguiente truco: {}. Síguelo en pantalla.", "tip_do": "Ahora haz esto: {}.",
        "tip_end": "Esto es lo que consigues: {}. Comprueba el resultado en tu propia PC.",
        "long_title": "{} ajustes seguros para tu PC: {} y más | Windows 10/11",
        "long_desc": "Guía para acelerar y mantener tu PC. Los resultados varían según el equipo.",
    },
}

DIL, L = "en", DILLER["en"]
GECMIS, RAPOR, DURUM, HAVUZ = map(Path, ("gecmis_en.txt", "rapor_en.txt", "durum_en.json", "havuz_en.json"))


def ayarla(dil):
    """Point every language dependent global at one channel. TR bot files are never touched."""
    global DIL, L, GECMIS, RAPOR, DURUM, HAVUZ
    DIL, L = dil, DILLER[dil]
    GECMIS, RAPOR = Path(f"gecmis_{dil}.txt"), Path(f"rapor_{dil}.txt")
    DURUM, HAVUZ = Path(f"durum_{dil}.json"), Path(f"havuz_{dil}.json")


def log(msg):
    satir = f"[{datetime.now(UTC):%Y-%m-%d %H:%M:%S}] {msg}"
    print(satir, flush=True)
    with RAPOR.open("a", encoding="utf-8") as f:
        f.write(satir + "\n")


def tekrar(fn, ad, deneme=4, bekle=10):
    for i in range(deneme):
        try:
            return fn()
        except Exception as e:
            log(f"{ad} hata ({i + 1}/{deneme}): {str(e)[:300]}")
            if i == deneme - 1:
                raise
            time.sleep(bekle * 2 ** i + random.random() * 3)


def durum_oku():
    try:
        return json.loads(DURUM.read_text(encoding="utf-8"))
    except Exception:
        return {"videolar": [], "yorum_bekleyen": []}


def durum_yaz(d):
    d["videolar"] = d["videolar"][-500:]
    DURUM.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def gecmis():
    if not GECMIS.exists():
        return []
    return [s.split("\t") for s in GECMIS.read_text(encoding="utf-8").splitlines() if "\t" in s]


# ---------------------------- GEMINI ---------------------------------------
def kesfet(anahtar):
    try:
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                         headers={"x-goog-api-key": anahtar}, timeout=20).json()
        ad = [m["name"].split("/")[-1] for m in r.get("models", [])]
        return sorted((a for a in ad if re.fullmatch(r"gemini-[\d.]+-flash(-lite)?", a)), reverse=True)
    except Exception:
        return []


def gemini(istem):
    anahtar = os.getenv("GEMINI_API_KEY")
    if not anahtar:
        return None
    for model in dict.fromkeys(MODELLER + kesfet(anahtar)):
        if model in OLU_MODELLER:
            continue
        for i in range(2):
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": anahtar}, timeout=35,
                    json={"contents": [{"parts": [{"text": istem}]}],
                          "generationConfig": {"responseMimeType": "application/json"}})
                if r.status_code in (429, 500, 502, 503, 504):
                    time.sleep(4 * 2 ** i + random.random() * 2)
                    continue
                if r.status_code != 200:
                    log(f"Gemini {model}: HTTP {r.status_code}")
                    OLU_MODELLER.add(model)
                    break
                parts = r.json()["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                return json.loads(re.search(r"\{.*\}", text, re.S).group())
            except requests.Timeout:
                log(f"Gemini {model}: timeout ({i + 1}/2)")
                if i == 1:
                    OLU_MODELLER.add(model)
            except Exception as e:
                log(f"Gemini {model}: {str(e)[:150]}")
                time.sleep(2 * (i + 1))
    return None


# ---------------------------- KONU SEÇİMİ ----------------------------------
def kutuphane():
    for s in L["library"].strip().splitlines():
        kat, ad, kalan = s.split("|", 2)
        adimlar, etki = kalan.rsplit("|", 1)
        yield {"kat": kat, "ad": ad, "adimlar": adimlar.split(";"), "etki": etki}


def benzer(a, b):
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() > 0.72


HIZ_ALANLARI = ["Windows speed-up", "gaming FPS settings", "RAM usage", "ping and internet",
                "SSD and disk care", "NVIDIA and AMD settings", "faster startup"]
PC_ALANLARI = ["Windows shortcuts", "File Explorer", "Chrome and Edge browser", "computer security",
               "backups", "hardware care", "troubleshooting", "Word and Excel shortcuts",
               "sound and microphone settings", "keyboard, mouse and monitor", "laptop battery life",
               "built-in Windows tools", "accessibility settings", "printer, Bluetooth and USB problems"]


def imza(adimlar):
    return re.sub(r"\W+", "", " ".join(adimlar).lower())


def havuz_uret(alan, eski, imzalar):
    """One request makes 15 candidates, filters them, a second request reviews them."""
    d = gemini(f"""Give 15 DIFFERENT, real and harmless tips for Windows 10/11 users about '{alan}'.
Stay strictly on computers. Write all text in {L['language']}, using the menu names of that Windows language.
Use keyboard shortcuts or menu steps. A command is allowed only if copied exactly from this list, prefixed
with >: {sorted(KOMUTLAR)}
FORBIDDEN: registry, BIOS, disabling services or security, deleting system files, third party downloads.
No exaggeration. Do NOT repeat these: {eski}
JSON: {{"ipuclari":[{{"ad":"short title","adimlar":["max 3 steps, each max 40 characters"],"etki":"real effect"}}]}}""")
    adaylar = []
    for k in (d or {}).get("ipuclari", []):
        try:
            adimlar = [str(a).strip() for a in k["adimlar"]][:3]
            ad, etki = str(k["ad"]).strip()[:60], str(k["etki"]).strip()
            if (not adimlar or any(len(a) > 70 for a in adimlar) or YASAK.search(" ".join([ad, etki, *adimlar]))
                    or any(a.startswith(">") and a[1:].strip() not in KOMUTLAR for a in adimlar)
                    or imza(adimlar) in imzalar or any(benzer(ad, e) for e in eski + [x["ad"] for x in adaylar])):
                continue
            adaylar.append({"kat": alan, "ad": ad, "adimlar": adimlar, "etki": etki})
        except Exception:
            continue
    if not adaylar:
        return []
    liste = json.dumps(dict(enumerate(adaylar)), ensure_ascii=False)
    onay = gemini(f"""You are a sceptical Windows expert. Return only the numbers of tips whose menu path or
shortcut really exists, whose claim is true and which cannot lose data or harm the system. If unsure, leave it out.
{liste}
JSON: {{"onayli":[0,1]}}""")
    secilen = {int(i) for i in (onay or {}).get("onayli", []) if str(i).isdigit()}
    return [k for i, k in enumerate(adaylar) if i in secilen]


def yeni_konu(eski):
    """Kütüphane bitince: önce hızlandırma alanları, çıkmazsa diğer bilgisayar alanları."""
    try:
        veri = json.loads(HAVUZ.read_text(encoding="utf-8"))
    except Exception:
        veri = {"havuz": [], "imzalar": []}
    havuz = [k for k in veri["havuz"] if not any(benzer(k["ad"], e) for e in eski)]
    if not havuz:
        imzalar = set(veri["imzalar"]) | {imza(k["adimlar"]) for k in kutuphane()}
        for alan in random.sample(HIZ_ALANLARI, 3) + random.sample(PC_ALANLARI, 5):
            havuz = havuz_uret(alan, eski, imzalar)
            if havuz:
                veri["imzalar"] += [imza(k["adimlar"]) for k in havuz]
                break
    veri["havuz"] = havuz
    HAVUZ.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    return havuz[0] if havuz else None


def konu_sec(puan):
    kayitlar = gecmis()
    eski = [k[2] for k in kayitlar if len(k) > 2]
    tum = list(kutuphane())
    kalan = [k for k in tum if k["ad"] not in eski]
    kategoriler = list(dict.fromkeys(k["kat"] for k in tum))
    son = [k[1].replace("uzun:", "") for k in kayitlar][-5:]
    adaylar = [k for k in kategoriler if k not in son] or kategoriler
    if kalan:
        adaylar = [k for k in adaylar if any(x["kat"] == k for x in kalan)] or list({x["kat"] for x in kalan})
    # En çok izlenen kategorilere hafif öncelik (en fazla 2 kat)
    kat = random.choices(adaylar, [puan.get(k, 1.0) for k in adaylar])[0]
    if kalan:
        return random.choice([k for k in kalan if k["kat"] == kat])
    konu = yeni_konu(eski)
    if not konu:
        raise RuntimeError("Güvenli ve yeni konu bulunamadı; tekrar yayınlamamak için atlandı")
    return konu


def senaryo(konu):
    n = len(konu["adimlar"])
    d = gemini(f"""You are an energetic tech YouTuber. Write in casual, fast {L['language']}, not like a newsreader.
Topic: {konu['ad']}. Steps shown on screen (do not change or add): {konu['adimlar']}
Real effect (do NOT exceed it, no fake promises): {konu['etki']}
90-110 words in total. 'kanca' is one short curiosity hook (max 9 words). 'kapanis' asks to save and comment
and links back to the hook.
JSON: {{"kanca":"","ekran_kanca":"max 5 words","baslik":"search friendly title, max 55 characters",
"giris":"1-2 sentences about the problem","adimlar":["exactly {n} items, 1-2 sentences per step"],
"fayda":"what it does plus an honest tip","kapanis":""}}""")
    try:
        assert len(d["adimlar"]) == n
        metin = [d[k] for k in ("kanca", "giris", "fayda", "kapanis")] + d["adimlar"]
        assert all(isinstance(m, str) and m.strip() for m in metin)
        assert 55 <= len(" ".join(metin).split()) <= 160
        izinli = " ".join(konu["adimlar"]).lower()
        assert all(m.group().lower() in izinli for m in YASAK.finditer(" ".join(metin)))
        d["ekran_kanca"], d["baslik"] = str(d["ekran_kanca"])[:40], str(d["baslik"])[:70]
        return d
    except Exception:
        log("Gemini script unusable, using the built-in template")
        return {"kanca": L["hook"].format(konu["ad"]), "ekran_kanca": L["hook_screen"], "baslik": konu["ad"],
                "giris": L["lead"],
                "adimlar": [L["command"] if a.startswith(">") else
                            (L["first"] if i == 0 else L["next"][i % 2]).format(a)
                            for i, a in enumerate(konu["adimlar"])],
                "fayda": L["benefit"].format(konu["etki"]), "kapanis": L["close"]}


# ---------------------------- SES ------------------------------------------
def ffmpeg(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, a)], check=True, timeout=900)


def wav_oku(p):
    with wave.open(str(p), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


async def edge(metin, yol):
    import edge_tts
    c = edge_tts.Communicate(metin, L["voice"], rate="+7%", pitch="-2Hz", boundary="WordBoundary")
    kelimeler = []
    with open(yol, "wb") as f:
        async for p in c.stream():
            if p["type"] == "audio":
                f.write(p["data"])
            elif p["type"] == "WordBoundary":
                kelimeler.append((p["text"], p["offset"] / 1e7, (p["offset"] + p["duration"]) / 1e7))
    return kelimeler


def seslendir(metin, klasor, i):
    ham, cikti = klasor / f"h{i}.mp3", klasor / f"s{i}.wav"
    kelimeler = []
    try:
        kelimeler = tekrar(lambda: asyncio.run(asyncio.wait_for(edge(metin, ham), 90)), "edge-tts", 3, 5)
        if not ham.stat().st_size:
            raise RuntimeError("boş ses")
    except Exception:
        # Yedek: internetsiz çalışan Piper Türkçe sesi
        ham = klasor / f"h{i}.wav"
        model = Path(f"voices/{L['piper']}.onnx")
        subprocess.run([sys.executable, "-m", "piper", "-m", str(model), "-f", str(ham), "--", metin],
                       check=True, timeout=180)
        log("Piper yedek sesi kullanıldı")
    ffmpeg("-i", ham, "-af", "highpass=f=80,equalizer=f=160:t=q:w=1:g=2.5,equalizer=f=3200:t=q:w=1.2:g=2,"
           "acompressor=threshold=-18dB:ratio=3:attack=8:release=120", "-ar", SR, "-ac", 1, cikti)
    ses = wav_oku(cikti)
    sure = len(ses) / SR
    if not kelimeler:  # kelime zamanı yoksa harf sayısına göre dağıt
        ks = metin.split()
        top, t = sum(len(k) + 2 for k in ks), 0.0
        for k in ks:
            d = sure * (len(k) + 2) / top
            kelimeler.append((k, t, t + d))
            t += d
    return ses, kelimeler


def ses_hazirla(sc, klasor):
    metinler = [sc["kanca"], sc["giris"], *sc["adimlar"], sc["fayda"], sc["kapanis"]]
    parcalar = [seslendir(m, klasor, i) for i, m in enumerate(metinler)]
    toplam = sum(len(s) / SR for s, _ in parcalar)
    hiz = min(toplam / 48, 1.2) if toplam > 48 else max(toplam / 36, 0.9) if toplam < 36 else 1.0
    sahneler, kelimeler, sesler, t = [], [], [], 0.15
    sesler.append(np.zeros(int(t * SR), np.float32))
    for i, (ses, ks) in enumerate(parcalar):
        if hiz != 1.0:
            ffmpeg("-i", klasor / f"s{i}.wav", "-af", f"atempo={hiz:.3f}", klasor / f"a{i}.wav")
            ses = wav_oku(klasor / f"a{i}.wav")
        kelimeler.append([(k, a / hiz + t, b / hiz + t) for k, a, b in ks])
        sure = len(ses) / SR + 0.12
        sahneler.append((t, t + sure))
        sesler += [ses, np.zeros(int(0.12 * SR), np.float32)]
        t += sure
    konusma = np.concatenate(sesler)
    if len(konusma) < 35 * SR:
        konusma = np.pad(konusma, (0, 35 * SR - len(konusma)))
    return konusma[:59 * SR], sahneler, kelimeler


def miks(konusma, sahneler, tik_zamanlari, yol):
    n = len(konusma)
    t = np.arange(n) / SR
    muzik = np.zeros(n)
    akorlar = [(110, 164.8, 220), (87.3, 130.8, 174.6), (98, 146.8, 196), (82.4, 123.5, 164.8)]
    for i in range(int(n / SR / 4) + 1):
        a, b = i * 4 * SR, min((i + 1) * 4 * SR, n)
        if a >= n:
            break
        x = t[: b - a]
        zarf = np.minimum(1, np.minimum(x / 0.6, (x[-1] - x) / 0.6 + 0.01))
        muzik[a:b] = sum(np.sin(2 * np.pi * f * x) for f in akorlar[i % 4]) * zarf
    muzik += 1.5 * np.sin(2 * np.pi * 55 * t) * np.exp(-((t % 0.5) * 9))  # nabız
    muzik *= 10 ** (-28 / 20) / max(np.abs(muzik).max(), 1e-9)
    mix = konusma + muzik.astype(np.float32)

    def ekle(sinyal, an):
        a = int(an * SR)
        b = min(a + len(sinyal), n)
        if b > a:
            mix[a:b] += sinyal[: b - a].astype(np.float32)

    rng = np.random.default_rng()
    x = np.linspace(0, 1, int(0.45 * SR))
    whoosh = np.convolve(rng.standard_normal(len(x)), np.ones(24) / 24, "same") * np.sin(np.pi * x) ** 3 * 0.6
    for a, _ in sahneler:
        ekle(whoosh, max(0, a - 0.2))
    tik = rng.standard_normal(500) * np.exp(-np.arange(500) / 70) * 0.09
    for z in tik_zamanlari:
        ekle(tik, z)
    ham = yol.with_suffix(".ham.wav")
    with wave.open(str(ham), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    ffmpeg("-i", ham, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", SR, yol)


# ---------------------------- GÖRÜNTÜ --------------------------------------
FONTLAR = {}


def font(boy, mono=False):
    if (boy, mono) not in FONTLAR:
        ad = "DejaVuSansMono-Bold.ttf" if mono else "DejaVuSans-Bold.ttf"
        FONTLAR[boy, mono] = ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{ad}", boy)
    return FONTLAR[boy, mono]


def buyuk(s):
    return s.upper()


def sar(metin, f, genislik):
    satirlar, s = [], ""
    for k in metin.split():
        while f.getlength(k) > genislik:  # tek parça çok uzunsa böl
            i = max(1, int(len(k) * genislik / f.getlength(k)) - 1)
            satirlar += [s] if s else []
            satirlar.append(k[:i])
            s, k = "", k[i:]
        if s and f.getlength(f"{s} {k}") > genislik:
            satirlar.append(s)
            s = k
        else:
            s = f"{s} {k}".strip()
    return satirlar + [s]


def sigdir(metin, genislik, yukseklik, boy, mono=False):
    while True:
        f = font(boy, mono)
        s = sar(metin, f, genislik)
        if len(s) * boy * 1.3 <= yukseklik or boy <= 26:
            return f, s, int(boy * 1.3)
        boy -= 4


RENKLER = [(0, 240, 255), (255, 60, 172), (125, 255, 90), (255, 190, 40)]


class Arkaplan:
    def __init__(self, W=W, H=H):
        self.W, self.H = W, H
        y = np.linspace(0, 1, H)[:, None]
        g = np.array([8, 10, 20]) * (1 - y) + np.array([18, 8, 34]) * y
        self.taban = Image.fromarray(np.repeat(g[:, None, :], W, 1).astype(np.uint8))
        self.p = [(random.random() * W, random.random() * H, random.uniform(20, 90), random.uniform(2, 5))
                  for _ in range(60)]

    def ciz(self, t, renk):
        W, H = self.W, self.H
        im = self.taban.copy()
        d = ImageDraw.Draw(im)
        cizgi = tuple(12 + c // 14 for c in renk)
        for x in range(0, W + 90, 90):
            xx = x - (t * 12) % 90
            d.line([(xx, 0), (xx, H)], fill=cizgi, width=2)
        for y in range(0, H + 90, 90):
            yy = y + (t * 30) % 90 - 90
            d.line([(0, yy), (W, yy)], fill=cizgi, width=2)
        for x, y, hiz, r in self.p:
            yy = (y - t * hiz) % H
            d.ellipse([x - r, yy - r, x + r, yy + r], fill=tuple(c // 2 for c in renk))
        return im


def ortala(d, y, metin, f, renk, golge=4):
    d.text((W / 2, y), metin, font=f, fill=renk, anchor="ma", stroke_width=golge, stroke_fill=(0, 0, 0))


def terminal(d, adimlar, aktif, ilerleme, renk, yonetici):
    d.rounded_rectangle([50, 340, 1030, 1260], 30, fill=(10, 12, 16), outline=renk, width=4)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([85 + i * 50, 370, 113 + i * 50, 398], fill=c)
    d.text((540, 367), L["admin"] if yonetici else "PowerShell", font=font(30, True), fill=(170, 180, 190), anchor="ma")
    y = 450
    komutlar = [a for a in adimlar if a.startswith(">")]
    alan = 700 // len(komutlar)
    for i, a in enumerate(adimlar[: aktif + 1]):
        if not a.startswith(">"):
            continue
        tam = "> " + a[1:].strip()
        f, satirlar, ara = sigdir(tam, 890, alan - 30, 56, True)
        kalan = len(tam) if i < aktif else int(len(tam) * ilerleme)
        for j, s in enumerate(satirlar):
            yaz = s[: max(0, kalan)]
            imlec = "█" if i == aktif and 0 <= kalan <= len(s) else ""
            d.text((90, y + j * ara), yaz + imlec, font=f, fill=(125, 255, 140))
            kalan -= len(s) + 1
        y += len(satirlar) * ara + 50
    d.text((90, 1190), L["type_hint"], font=font(34, True), fill=(150, 160, 175))


def kartlar(d, adimlar, aktif, ilerleme, renk):
    n = len(adimlar)
    yuk = min(280, 900 // n - 30)
    ust = 800 - (n * (yuk + 30)) // 2
    for i, a in enumerate(adimlar[: aktif + 1]):
        kay = int((1 - min(1, ilerleme * 5)) ** 3 * 1100) if i == aktif else 0
        y = ust + i * (yuk + 30)
        d.rounded_rectangle([60 + kay, y, 1020 + kay, y + yuk], 34, fill=(22, 26, 44),
                            outline=renk if i == aktif else (70, 80, 110), width=6 if i == aktif else 3)
        d.ellipse([90 + kay, y + yuk / 2 - 42, 174 + kay, y + yuk / 2 + 42], fill=renk)
        d.text((132 + kay, y + yuk / 2), str(i + 1), font=font(48), fill=(0, 0, 0), anchor="mm")
        metin = a[1:].strip() if a.startswith(">") else a
        f, satirlar, ara = sigdir(metin, 760, yuk - 40, 58, a.startswith(">"))
        for j, s in enumerate(satirlar):
            d.text((210 + kay, y + yuk / 2 + (j - (len(satirlar) - 1) / 2) * ara), s, font=f,
                   fill=(240, 245, 255), anchor="lm")


def altyazi_gruplari(kelimeler):
    """Sahne sınırını aşmayan, en fazla 2 satırlık kısa gruplar."""
    gruplar = []
    for sahne in kelimeler:
        g = []
        for k in sahne:
            if g and (len(g) == 4 or sum(len(x[0]) + 1 for x in g) + len(k[0]) > 30):
                gruplar.append(g)
                g = []
            g.append(k)
        if g:
            gruplar.append(g)
    return gruplar


def altyazi(d, gruplar, t):
    g = next((g for g in reversed(gruplar) if g[0][1] <= t <= g[-1][2] + 0.25), None)
    if not g:
        return
    boy = 62
    while boy > 30 and any(font(boy).getlength(k[0]) > 860 for k in g):
        boy -= 4
    f, bosluk = font(boy), font(boy).getlength(" ")
    satirlar, s, gen = [], [], 0
    for i, k in enumerate(g):
        u = f.getlength(k[0])
        if s and gen + bosluk + u > 860:
            satirlar.append((s, gen))
            s, gen = [], 0
        gen += u + (bosluk if s else 0)
        s.append((i, k[0], u))
    satirlar.append((s, gen))
    aktif = max((i for i, k in enumerate(g) if k[1] <= t), default=0)
    y = 1420 - len(satirlar) * 42
    for s, gen in satirlar[:2]:
        x = (W - gen) / 2
        for i, k, u in s:
            d.text((x, y), k, font=f, fill=(255, 230, 0) if i == aktif else (255, 255, 255),
                   stroke_width=7, stroke_fill=(0, 0, 0))
            x += u + bosluk
        y += 84


def daktilo_suresi(sahne):
    a, b = sahne
    return max(0.5, (b - a) * 0.55)


def video_uret(konu, sc, sahneler, kelimeler, sure, ses, cikti):
    bg, gruplar = Arkaplan(), altyazi_gruplari(kelimeler)
    term = any(a.startswith(">") for a in konu["adimlar"])
    hata = cikti.with_suffix(".log")
    with hata.open("wb") as hl:
        p = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-i", str(ses), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
             str(cikti)], stdin=subprocess.PIPE, stderr=hl)
        for kare in range(int(sure * FPS)):
            t = kare / FPS
            # 0: kanca, 1: giriş, 2..: adımlar, son iki: fayda ve kapanış
            no = max((i for i, s in enumerate(sahneler) if s[0] <= t), default=0)
            renk = RENKLER[no % len(RENKLER)]
            im = bg.ciz(t, renk)
            d = ImageDraw.Draw(im)
            # Üst alan (120-280): kanca
            olcek = 1 + 0.12 * max(0, 1 - t / 0.4)
            baslik = L["cta"] if no == len(sahneler) - 1 else buyuk(sc["ekran_kanca"])
            f, satirlar, ara = sigdir(baslik, 860, 150, 64)
            f = font(int(f.size * min(olcek, 1.06)))
            d.rounded_rectangle([60, 120, 1020, 280], 28, fill=(14, 14, 28), outline=renk, width=4)
            for j, s in enumerate(satirlar[:2]):
                d.text((540, 200 + (j - (len(satirlar[:2]) - 1) / 2) * ara), s, font=f,
                       fill=(255, 255, 255), anchor="mm")
            # Orta alan (320-1280)
            adim = no - 2
            if adim < 0:
                f2, s2, a2 = sigdir(buyuk(konu["ad"]), 900, 600, 100)
                for j, s in enumerate(s2):
                    ortala(d, 800 - len(s2) * a2 / 2 + j * a2, s, f2, renk, 8)
            else:
                aktif = min(adim, len(konu["adimlar"]) - 1)
                a, _ = sahneler[aktif + 2]
                ilerleme = min(1, (t - a) / daktilo_suresi(sahneler[aktif + 2])) if adim == aktif else 1
                if term:
                    terminal(d, konu["adimlar"], aktif, ilerleme, renk, "admin" in konu["etki"].lower())
                else:
                    kartlar(d, konu["adimlar"], aktif, ilerleme, renk)
            altyazi(d, gruplar, t)
            d.rectangle([0, 0, W * t / sure, 10], fill=renk)  # ilerleme çubuğu
            try:
                p.stdin.write(im.tobytes())
            except BrokenPipeError:
                break
        p.stdin.close()
        if p.wait(timeout=600):
            raise RuntimeError("ffmpeg: " + hata.read_text(errors="ignore")[-500:])


def uret(konu, klasor):
    sc = senaryo(konu)
    konusma, sahneler, kelimeler = ses_hazirla(sc, klasor)
    sure = len(konusma) / SR
    tikler = []
    for i, a in enumerate(konu["adimlar"]):
        bas = sahneler[i + 2][0]
        if a.startswith(">"):
            d, n = daktilo_suresi(sahneler[i + 2]), len(a)
            tikler += [bas + d * j / n for j in range(0, n, 2)]
        else:
            tikler.append(bas + 0.1)
    miks(konusma, sahneler, tikler, klasor / "ses.wav")
    video_uret(konu, sc, sahneler, kelimeler, sure, klasor / "ses.wav", klasor / "short.mp4")
    log(f"Video hazır: {sure:.1f} sn")
    return sc, klasor / "short.mp4"


# ---------------------------- YOUTUBE --------------------------------------
def youtube():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    c = Credentials(None, refresh_token=os.environ[L["secret"]],
                    client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                    token_uri="https://oauth2.googleapis.com/token")
    tekrar(lambda: c.refresh(Request()), "OAuth")
    return build("youtube", "v3", credentials=c, cache_discovery=False)


def kategori_puanlari(yt, d):
    try:
        v = [x for x in d["videolar"] if x["t"] < time.time() - 3 * 86400][-50:]
        if len(v) < 20:
            return {}
        r = yt.videos().list(part="statistics", id=",".join(x["id"] for x in v)).execute()
        say = {i["id"]: int(i["statistics"].get("viewCount", 0)) for i in r["items"]}
        kat = {}
        for x in v:
            kat.setdefault(x["kat"], []).append(say.get(x["id"], 0))
        ort = sum(say.values()) / max(len(say), 1) or 1
        return {k: min(2.0, max(0.7, sum(s) / len(s) / ort)) for k, s in kat.items()}
    except Exception as e:
        log(f"İstatistik alınamadı: {e}")
        return {}


def yukle(yt, yol, konu, sc):
    ek = L["hashtags"]
    baslik = re.sub(r"[<>]", "", sc["baslik"])[: 99 - len(ek)].strip() + ek
    adimlar = "\n".join(f"{i}) {a.lstrip('>').replace('>', '›')}" for i, a in enumerate(konu["adimlar"], 1))
    aciklama = (f"{konu['ad']}\n\n{L['steps_head']}:\n{adimlar.replace('<', '')}\n\n"
                f"{L['effect_head']}: {konu['etki']}\n\n{L['save_line']}\n"
                + (L["see_long"].format(L["long_list"]) + "\n" if durum_oku().get("uzunlar") else "")
                + ek.strip())
    govde = {"snippet": {"title": baslik, "description": re.sub(r"https?://\S+", "", aciklama),
                         "tags": [*L["tags"], konu["ad"]],
                         "categoryId": "28", "defaultLanguage": DIL, "defaultAudioLanguage": DIL},
             "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    return gonder(yt, yol, govde)


def gonder(yt, yol, govde):
    from googleapiclient.http import MediaFileUpload
    istek = yt.videos().insert(part="snippet,status", body=govde,
                               media_body=MediaFileUpload(str(yol), chunksize=4 * 1024 * 1024, resumable=True))
    cevap, hatalar = None, 0
    while cevap is None:  # aynı oturumdan devam eder, çift yükleme olmaz
        try:
            _, cevap = istek.next_chunk()
        except Exception as e:
            hatalar += 1
            log(f"Yükleme hatası {hatalar}: {str(e)[:300]}")
            if hatalar > 5 or "uploadLimitExceeded" in str(e) or "quotaExceeded" in str(e):
                raise
            time.sleep(10 * hatalar)
    return cevap["id"]


def yorumla(yt, d):
    for x in list(d["yorum_bekleyen"]):
        try:
            yt.commentThreads().insert(part="snippet", body={"snippet": {
                "videoId": x["id"], "topLevelComment": {"snippet": {"textOriginal": random.choice(L["comments"])}}}
            }).execute()
            d["yorum_bekleyen"].remove(x)
            log(f"Yorum atıldı: {x['id']}")
        except Exception as e:
            x["deneme"] = x.get("deneme", 0) + 1
            log(f"Yorum ertelendi: {str(e)[:200]}")
            if x["deneme"] >= 4:
                d["yorum_bekleyen"].remove(x)
    durum_yaz(d)


def listeye_ekle(yt, d):
    idler = d.setdefault("listeler", {})
    for x in list(d.setdefault("liste_bekleyen", [])):
        try:
            ad = x["liste"]
            if ad not in idler:
                istek = yt.playlists().list(part="snippet", mine=True, maxResults=50)
                while istek and ad not in idler:
                    c = istek.execute()
                    idler.update({p["snippet"]["title"]: p["id"] for p in c["items"] if p["snippet"]["title"] == ad})
                    istek = yt.playlists().list_next(istek, c)
            if ad not in idler:
                idler[ad] = yt.playlists().insert(part="snippet,status", body={
                    "snippet": {"title": ad}, "status": {"privacyStatus": "public"}}).execute()["id"]
            yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": idler[ad], "resourceId": {"kind": "youtube#video", "videoId": x["id"]}}}).execute()
            d["liste_bekleyen"].remove(x)
        except Exception as e:
            # a token without the youtube.force-ssl scope: keep the queue until the token is renewed
            x["deneme"] = x.get("deneme", 0) + (0 if "insufficient" in str(e) else 1)
            log(f"Listeye ekleme ertelendi: {str(e)[:200]}")
            if x["deneme"] >= 6:
                d["liste_bekleyen"].remove(x)
    durum_yaz(d)


# ---------------------------- LONG VIDEOS ----------------------------------
UW, UH, UFPS = 1920, 1080, 24
EN_AZ, EN_COK, MIN_SN, HEDEF_SN, MAX_SN = 8, 10, 480, 600, 720


def konulari_sec():
    """Kütüphane öncelikli (kategoriler dönüşümlü), sonra yapay zekâ havuzu."""
    eski = [k[2] for k in gecmis() if len(k) > 2]
    gruplar = {}
    for k in kutuphane():
        if k["ad"] not in eski:
            gruplar.setdefault(k["kat"], []).append(k)
    for g in gruplar.values():
        random.shuffle(g)
    secilen = []
    while len(secilen) < EN_COK and any(gruplar.values()):
        secilen += [g.pop() for g in list(gruplar.values()) if g]
    secilen = secilen[:EN_COK]
    while len(secilen) < EN_COK:
        k = yeni_konu(eski + [x["ad"] for x in secilen])
        if not k:
            break
        secilen.append(k)
    if len(secilen) < EN_AZ:
        raise RuntimeError(f"Yalnızca {len(secilen)} yeni konu var; tekrar yayınlamamak için atlandı")
    return secilen


def u_bolum_metni(k):
    n = len(k["adimlar"])
    for _ in range(2):
        d = gemini(f"""You are an energetic tech YouTuber speaking casual {L['language']}. Write one section of
a long guide video. Topic: {k['ad']}. On-screen steps (do not add or change): {k['adimlar']}
Real effect (do not exceed): {k['etki']}
150-180 words in total. Suggest no other command or setting. Do not say step numbers.
JSON: {{"giris":"the problem and who it helps","adimlar":["exactly {n} explanations"],
"detay":"why it works, when it does not help, how to check or undo it"}}""")
        try:
            metin = [d["giris"], *d["adimlar"], d["detay"]]
            assert len(d["adimlar"]) == n and all(isinstance(m, str) and m.strip() for m in metin)
            assert 90 <= len(" ".join(metin).split()) <= 270
            izinli = " ".join(k["adimlar"]).lower()
            assert all(m.group().lower() in izinli for m in YASAK.finditer(" ".join(metin)))
            return metin
        except Exception:
            continue
    return [L["tip_lead"].format(k["ad"]),
            *[L["command"] if a.startswith(">") else L["tip_do"].format(a) for a in k["adimlar"]],
            L["tip_end"].format(k["etki"])]


def u_ses_hazirla(konular, klasor):
    """Her sahne: (bölüm no, adım no, ses, kelimeler). Bölüm -1 giriş, -2 kapanış."""
    sahneler, sayac, toplam, kullanilan = [], 0, 0.0, []

    def ekle(bolum, adim, metin):
        nonlocal sayac, toplam
        ses, kel = seslendir(metin, klasor, sayac)
        sahneler.append((bolum, adim, sayac, ses, kel))
        sayac += 1
        toplam += len(ses) / SR + 0.25

    ekle(-1, -1, L["long_intro"])
    for i, k in enumerate(konular):
        for j, metin in enumerate(u_bolum_metni(k)):
            ekle(i, j - 1, metin)
        kullanilan.append(k)
        if len(kullanilan) >= EN_AZ and toplam >= HEDEF_SN:
            break
    ekle(-2, -1, L["long_outro"])

    hiz = min(toplam / 700, 1.2) if toplam > MAX_SN else max(toplam / 490, 0.9) if toplam < MIN_SN else 1.0
    sesler, meta, t = [], [], 0.0
    for bolum, adim, no, ses, kel in sahneler:
        if hiz != 1.0:
            ffmpeg("-i", klasor / f"s{no}.wav", "-af", f"atempo={hiz:.3f}", klasor / f"a{no}.wav")
            ses = wav_oku(klasor / f"a{no}.wav")
        ses = np.pad(ses, (0, int(0.25 * SR)))
        sure = len(ses) / SR
        meta.append({"bolum": bolum, "adim": adim, "bas": t, "son": t + sure,
                     "kel": [(k, x / hiz + t, y / hiz + t) for k, x, y in kel]})
        sesler.append(ses)
        t += sure
    if not MIN_SN - 2 <= t <= MAX_SN + 10:
        raise RuntimeError(f"Süre hedef dışında: {t:.0f} sn (Gemini çalışmıyor olabilir)")
    return np.concatenate(sesler), meta, kullanilan


def u_terminal(d, adimlar, aktif, ilerleme, renk, yonetici):
    d.rounded_rectangle([160, 200, 1760, 870], 30, fill=(10, 12, 16), outline=renk, width=4)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([200 + i * 50, 230, 228 + i * 50, 258], fill=c)
    d.text((960, 228), L["admin"] if yonetici else "PowerShell", font=font(30, True),
           fill=(170, 180, 190), anchor="ma")
    y, alan = 320, 500 // max(1, sum(a.startswith(">") for a in adimlar))
    for i, a in enumerate(adimlar[: aktif + 1]):
        if not a.startswith(">"):
            d.text((220, y), a, font=font(40, True), fill=(170, 180, 190))
            y += 80
            continue
        tam = "> " + a[1:].strip()
        f, satirlar, ara = sigdir(tam, 1480, alan - 30, 60, True)
        kalan = len(tam) if i < aktif else int(len(tam) * ilerleme)
        for j, s in enumerate(satirlar):
            imlec = "█" if i == aktif and 0 <= kalan <= len(s) else ""
            d.text((220, y + j * ara), s[: max(0, kalan)] + imlec, font=f, fill=(125, 255, 140))
            kalan -= len(s) + 1
        y += len(satirlar) * ara + 50


def u_kartlar(d, adimlar, aktif, ilerleme, renk):
    n, yuk = len(adimlar), 180
    ust = 535 - (n * (yuk + 30)) // 2
    for i, a in enumerate(adimlar[: aktif + 1]):
        kay = int((1 - min(1, ilerleme * 5)) ** 3 * 1800) if i == aktif else 0
        y = ust + i * (yuk + 30)
        d.rounded_rectangle([260 + kay, y, 1660 + kay, y + yuk], 34, fill=(22, 26, 44),
                            outline=renk if i == aktif else (70, 80, 110), width=6 if i == aktif else 3)
        d.ellipse([300 + kay, y + 48, 384 + kay, y + 132], fill=renk)
        d.text((342 + kay, y + 90), str(i + 1), font=font(48), fill=(0, 0, 0), anchor="mm")
        f, satirlar, ara = sigdir(a.lstrip(">").strip(), 1180, 140, 60, a.startswith(">"))
        for j, s in enumerate(satirlar):
            d.text((430 + kay, y + 90 + (j - (len(satirlar) - 1) / 2) * ara), s, font=f,
                   fill=(240, 245, 255), anchor="lm")


def u_altyazi(d, gruplar, baslar, t):
    """Alt bölge (y 920-1040): tek satır, konuşulan kelime sarı."""
    i = bisect.bisect_right(baslar, t) - 1
    if i < 0 or t > gruplar[i][-1][2] + 0.25:
        return
    g = gruplar[i]
    metin = " ".join(k[0] for k in g)
    boy = 58
    while boy > 30 and font(boy).getlength(metin) > 1700:
        boy -= 4
    f = font(boy)
    aktif = max((j for j, k in enumerate(g) if k[1] <= t), default=0)
    x = (UW - f.getlength(metin)) / 2
    for j, k in enumerate(g):
        d.text((x, 980), k[0], font=f, anchor="lm", stroke_width=6, stroke_fill=(0, 0, 0),
               fill=(255, 230, 0) if j == aktif else (255, 255, 255))
        x += f.getlength(k[0] + " ")


def kare_ciz(bg, t, m, konular, gruplar, baslar, sure):
    i = m["bolum"]
    renk = RENKLER[i % len(RENKLER)]
    im = bg.ciz(t, renk)
    d = ImageDraw.Draw(im)
    k = konular[i] if i >= 0 else None
    etiket = f"{L['step']} {i + 1}/{len(konular)}" if k else L["intro_tag" if i == -1 else "outro_tag"]
    d.rounded_rectangle([60, 50, 400, 150], 24, fill=renk)
    d.text((230, 100), etiket, font=font(48), fill=(0, 0, 0), anchor="mm")
    baslik = k["ad"] if k else L["guide_title"]
    f, satirlar, _ = sigdir(baslik, 1400, 100, 58)
    d.text((440, 100), satirlar[0], font=f, fill=(255, 255, 255), anchor="lm")
    d.rectangle([0, 0, UW * t / sure, 12], fill=renk)
    if not k:
        liste = [x["ad"] for x in konular]
        for j, ad in enumerate(liste):
            d.text((160 + 830 * (j // 5), 240 + 125 * (j % 5)), f"{j + 1}. {ad}"[:34],
                   font=font(36), fill=(230, 235, 250))
    elif m["adim"] < 0:
        f, satirlar, ara = sigdir(buyuk(k["ad"]), 1600, 500, 120)
        for j, s in enumerate(satirlar):
            d.text((960, 520 + (j - (len(satirlar) - 1) / 2) * ara), s, font=f, fill=renk, anchor="mm",
                   stroke_width=6, stroke_fill=(0, 0, 0))
    else:
        aktif = min(m["adim"], len(k["adimlar"]) - 1)
        ilerleme = 1
        if m["adim"] == aktif:
            ilerleme = min(1, (t - m["bas"]) / min(3.0, m["son"] - m["bas"]))
        if any(a.startswith(">") for a in k["adimlar"]):
            u_terminal(d, k["adimlar"], aktif, ilerleme, renk, "admin" in k["etki"].lower())
        else:
            u_kartlar(d, k["adimlar"], aktif, ilerleme, renk)
    u_altyazi(d, gruplar, baslar, t)
    return im


def u_video_uret(konusma, meta, konular, klasor):
    tikler, gecisler = [], []
    for m in meta:
        if m["adim"] == -1:
            gecisler.append((m["bas"], m["son"]))
        elif m["bolum"] >= 0 and m["adim"] < len(konular[m["bolum"]]["adimlar"]):
            a = konular[m["bolum"]]["adimlar"][m["adim"]]
            hiz = min(3.0, m["son"] - m["bas"])
            tikler += ([m["bas"] + hiz * j / len(a) for j in range(0, len(a), 2)] if a.startswith(">")
                       else [m["bas"] + 0.1])
    miks(konusma, gecisler, tikler, klasor / "ses.wav")
    gruplar = altyazi_gruplari([m["kel"] for m in meta])
    baslar, sahne_bas = [g[0][1] for g in gruplar], [m["bas"] for m in meta]
    bg, sure, cikti = Arkaplan(UW, UH), meta[-1]["son"], klasor / "uzun.mp4"
    with (klasor / "ffmpeg.log").open("wb") as hl:
        p = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{UW}x{UH}",
             "-r", str(UFPS), "-i", "-", "-i", str(klasor / "ses.wav"), "-c:v", "libx264", "-preset",
             "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
             "-movflags", "+faststart", str(cikti)], stdin=subprocess.PIPE, stderr=hl)
        for n in range(int(sure * UFPS)):
            t = n / UFPS
            m = meta[bisect.bisect_right(sahne_bas, t) - 1]
            try:
                p.stdin.write(kare_ciz(bg, t, m, konular, gruplar, baslar, sure).tobytes())
            except BrokenPipeError:
                break
        p.stdin.close()
        if p.wait(timeout=1800):
            raise RuntimeError("ffmpeg: " + (klasor / "ffmpeg.log").read_text(errors="ignore")[-500:])
    return cikti


def kapak_uret(yazi, adet, yol):
    renk = random.choice(RENKLER)
    im = Arkaplan(1280, 720).ciz(3.0, renk)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([20, 20, 1260, 700], 40, outline=renk, width=14)
    f, satirlar, ara = sigdir(yazi, 1150, 460, 170)
    for j, s in enumerate(satirlar):
        d.text((640, 300 + (j - (len(satirlar) - 1) / 2) * ara), s, font=f, anchor="mm",
               fill=renk if j % 2 else (255, 255, 255), stroke_width=10, stroke_fill=(0, 0, 0))
    d.rounded_rectangle([340, 560, 940, 670], 30, fill=renk)
    d.text((640, 615), L["badge"].format(adet), font=font(54), fill=(0, 0, 0), anchor="mm")
    im.save(yol, "JPEG", quality=90)


def kapaklari_yukle(yt, d):
    from googleapiclient.http import MediaFileUpload
    for x in list(d.setdefault("kapak_bekleyen", [])):
        try:
            with tempfile.TemporaryDirectory() as tmp:
                yol = Path(tmp) / "kapak.jpg"
                kapak_uret(x["yazi"], x["adet"], yol)
                yt.thumbnails().set(videoId=x["id"], media_body=MediaFileUpload(str(yol))).execute()
            d["kapak_bekleyen"].remove(x)
        except Exception as e:
            x["deneme"] = x.get("deneme", 0) + 1
            log(f"Kapak yüklenemedi (kanal telefon doğrulaması gerekli olabilir): {str(e)[:200]}")
            if x["deneme"] >= 6:
                d["kapak_bekleyen"].remove(x)
    durum_yaz(d)


def zaman(sn):
    return f"{int(sn) // 60:02d}:{int(sn) % 60:02d}"


def govde(konular, meta, yazi):
    bolumler = [f"00:00 {L['intro_tag']}"]
    for i, k in enumerate(konular):
        bas = next(m["bas"] for m in meta if m["bolum"] == i)
        bolumler.append(f"{zaman(bas)} {i + 1}. {k['ad']}")
    bolumler.append(f"{zaman(next(m['bas'] for m in meta if m['bolum'] == -2))} {L['outro_tag']}")
    baslik = L["long_title"].format(len(konular), konular[0]["ad"])
    aciklama = L["long_desc"] + "\n\n" + "\n".join(bolumler) + "\n\n" + L["hashtags"].replace("#shorts ", "").strip()
    temiz = lambda s: s.replace("<", "").replace(">", "")
    return {"snippet": {"title": temiz(baslik)[:100], "description": temiz(aciklama)[:4900],
                        "tags": L["tags"], "categoryId": "28",
                        "defaultLanguage": DIL, "defaultAudioLanguage": DIL},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}


# ---------------------------- SCHEDULE AND RUN -----------------------------
def son_slot(dil, tur, simdi):
    gunler, saatler = TAKVIM[dil, tur]
    adaylar = []
    for geri in range(8):
        gun = simdi - timedelta(days=geri)
        if gunler is None or gun.weekday() in gunler:
            adaylar += [gun.replace(hour=s, minute=m, second=0, microsecond=0) for s, m in saatler]
    return max(a for a in adaylar if a <= simdi)


def zamani_mi(dil, tur):
    """True if the latest slot is still fresh and nothing was uploaded for it yet."""
    ayarla(dil)
    simdi = datetime.now(UTC)
    slot = son_slot(dil, tur, simdi)
    if simdi - slot > timedelta(hours=5 if tur == "shorts" else 20):
        return False
    for k in gecmis():
        if k[1].startswith("uzun:") == (tur == "uzun"):
            if datetime.strptime(k[0], "%Y-%m-%d %H:%M").replace(tzinfo=UTC) >= slot:
                return False
    return True


def gecmise_yaz(konular, vid, onek=""):
    with GECMIS.open("a", encoding="utf-8") as f:
        for k in konular:
            f.write(f"{datetime.now(UTC):%Y-%m-%d %H:%M}\t{onek}{k['kat']}\t{k['ad']}\t{vid}\n")


def shorts_isle(test):
    d = durum_oku()
    yt = None if test else youtube()
    konu = konu_sec(kategori_puanlari(yt, d) if yt else {})
    log(f"Topic: [{konu['kat']}] {konu['ad']}")
    with tempfile.TemporaryDirectory() as tmp:
        sc, video = tekrar(lambda: uret(konu, Path(tmp)), "render", 3, 20)
        if test:
            Path(f"test_short_{DIL}.mp4").write_bytes(video.read_bytes())
            return
        vid = yukle(yt, video, konu, sc)
    gecmise_yaz([konu], vid)
    d["videolar"].append({"id": vid, "kat": konu["kat"], "t": time.time()})
    d["yorum_bekleyen"].append({"id": vid})
    d.setdefault("liste_bekleyen", []).append({"id": vid, "liste": L["short_list"]})
    durum_yaz(d)
    log(f"UPLOADED: https://youtube.com/shorts/{vid}")
    time.sleep(60)
    listeye_ekle(yt, d)
    yorumla(yt, d)


def uzun_isle(test):
    d = durum_oku()
    yt = None if test else youtube()
    adaylar = konulari_sec()
    with tempfile.TemporaryDirectory() as tmp:
        klasor = Path(tmp)
        konusma, meta, konular = tekrar(lambda: u_ses_hazirla(adaylar, klasor), "long audio", 2, 30)
        video = tekrar(lambda: u_video_uret(konusma, meta, konular, klasor), "long video", 2, 30)
        yazi = random.choice(L["covers"])
        if test:
            Path(f"test_long_{DIL}.mp4").write_bytes(video.read_bytes())
            kapak_uret(yazi, len(konular), f"test_cover_{DIL}.jpg")
            return
        vid = gonder(yt, video, govde(konular, meta, yazi))
    gecmise_yaz(konular, vid, "uzun:")
    d.setdefault("uzunlar", []).append(vid)
    d.setdefault("kapak_bekleyen", []).append({"id": vid, "yazi": yazi, "adet": len(konular)})
    d.setdefault("liste_bekleyen", []).append({"id": vid, "liste": L["long_list"]})
    d["yorum_bekleyen"].append({"id": vid})
    durum_yaz(d)
    log(f"LONG VIDEO UPLOADED: https://youtu.be/{vid}")
    time.sleep(90)
    kapaklari_yukle(yt, d)
    listeye_ekle(yt, d)
    yorumla(yt, d)


def bekleyenleri_isle():
    """Retry queued thumbnails, playlist adds and comments."""
    d = durum_oku()
    if not any(d.get(k) for k in ("kapak_bekleyen", "liste_bekleyen", "yorum_bekleyen")):
        return
    yt = youtube()
    kapaklari_yukle(yt, d)
    listeye_ekle(yt, d)
    yorumla(yt, d)


def token_al(dil):
    from google_auth_oauthlib.flow import InstalledAppFlow
    ayar = {"installed": {"client_id": input("Client ID: ").strip(),
                          "client_secret": input("Client secret: ").strip(),
                          "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                          "token_uri": "https://oauth2.googleapis.com/token"}}
    c = InstalledAppFlow.from_client_config(ayar, SCOPES).run_local_server(
        port=0, prompt="consent", access_type="offline")
    print(f"\n{DILLER[dil]['secret']} = {c.refresh_token}")


def main():
    mod = sys.argv[1] if len(sys.argv) > 1 else "auto"
    dil = sys.argv[2] if len(sys.argv) > 2 else None
    tur = sys.argv[3] if len(sys.argv) > 3 else None
    if mod == "token":
        return token_al(dil or "en")
    if mod in ("run", "test"):
        isler = [(dil, tur)]
    else:  # shorts first, long renders afterwards
        isler = [k for k in sorted(TAKVIM, key=lambda k: k[1]) if zamani_mi(*k)]
    if mod == "check":
        print(f"due: {isler}")
        with open(os.getenv("GITHUB_OUTPUT", os.devnull), "a") as f:
            f.write(f"due={'true' if isler else 'false'}\n")
        return
    KALP.write_text(datetime.now(UTC).isoformat() + "\n", encoding="utf-8")
    hata = False
    for dil, tur in isler:  # one failing channel never blocks the other
        ayarla(dil)
        try:
            if mod != "test" and not os.getenv(L["secret"]):
                raise RuntimeError(f"Secret missing: {L['secret']}")
            (shorts_isle if tur == "shorts" else uzun_isle)(mod == "test")
        except Exception:
            hata = True
            log(f"FAILED {tur}:\n" + traceback.format_exc()[-1500:])
    if mod == "auto":
        for dil in DILLER:
            ayarla(dil)
            try:
                if os.getenv(L["secret"]):
                    bekleyenleri_isle()
            except Exception as e:
                log(f"Queue retry failed: {str(e)[:200]}")
    for dil in DILLER:
        rapor = Path(f"rapor_{dil}.txt")
        if rapor.exists():
            rapor.write_text("\n".join(rapor.read_text(encoding="utf-8").splitlines()[-1500:]) + "\n",
                             encoding="utf-8")
    sys.exit(1 if hata else 0)


if __name__ == "__main__":
    main()
