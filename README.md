# TS6-Kanalansage

Die Idee kam von AUTsmarted bei XYNO. Die lokale Remote App sagt in TeamSpeak 6 an, wer den eigenen Sprachkanal betritt. Aus `[XYNO] PinkPanther86 | Kevin` wird „Kevin ist da.“

## Installation

Die Testversionen für **Windows x64** und **Linux x86-64** stehen unter [Releases](https://github.com/SteinisToolWerkstatt/TS6-erweiterung/releases). Unter Windows die Setup-EXE öffnen. Unter Linux die heruntergeladene `.run`-Datei im Terminal mit `bash TS6-Kanalansage-0.1.0-beta.4-Linux-x86_64.run` starten. Beide Pakete installieren für den eigenen Benutzer und enthalten die deutschen Stimmen. Unter Linux wird ein Desktop mit PulseAudio/PipeWire oder ALSA und einem der Programme `paplay`, `pw-play` oder `aplay` benötigt. Gebaut auf Ubuntu 22.04 für Desktop-Systeme mit glibc ab 2.35. Die App bei der Nutzung neben TS6 geöffnet lassen.

1. In TS6 **Einstellungen → Remote Apps** aktivieren. Dann **TS6-Kanalansage** über das Start- oder Anwendungsmenü öffnen und die Anfrage der App in TeamSpeak erlauben. Die Verbindung bleibt auf dem eigenen Rechner. Standardport ist 5899.
2. Mit dem Server verbinden. In der Kanalansage zwischen **Karlsson, Karlssina, Thorsten und Thorsina** wählen. Über **Hörprobe** erklingt „Max ist da“. Zur Kontrolle jemand anderen in den eigenen Kanal wechseln lassen.
3. Eine Person in der App auswählen und den **Rufnamen** speichern. Für das englische *Joe* funktioniert z. B. *Dschoe*. Ein leeres Feld stellt die automatische Ansage wieder her. Ohne persönlichen Rufnamen verwendet die App den Teil nach dem ersten `|` oder `/`, sonst den Pilotennamen.
4. Wer auch Abgänge hören möchte, setzt im Fenster den Haken bei **Verlassen des Kanals ansagen**. Bei einem Wechsel aus dem eigenen Kanal oder beim Verlassen des Servers erklingt zum Beispiel „Marco hat den Kanal verlassen“. Die Option ist anfangs ausgeschaltet und wird für den nächsten Start gespeichert.
5. **TS3-Einstellungen importieren …** übernimmt Rufnamen und Stimme aus `kanalansage-namen.ini`. Rufnamen sind an die TS-Identität der angesagten Person gebunden. Bei einer neuen Identität lässt sich der Rufname neu festlegen.

6. Unter **Ansagesprache** Deutsch oder Englisch wählen. Englisch enthält **LJ Speech** für „Max joined“ und „Max left“. Jede Sprache merkt sich ihre Stimme.
7. **Piper-Stimme importieren …** öffnet eine lokale `.onnx`-Datei. Die passende `.onnx.json` muss danebenliegen. Die App prüft die Stimme und kopiert das Paar ins Benutzerprofil. Unterstützt werden deutsche und englische Piper-Stimmen.

Für die britische Stimme **Alan** beide Dateien aus dem Modellstand **v1.0.0** in denselben Ordner laden und beim Import die ONNX-Datei auswählen. Alan aus dem neueren Modellstand mit Piper 1.5.0 verwendet Lautkombinationen, die das mitgelieferte Piper beim Einlesen der Konfiguration zurückweist. [Alan-Modell](https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_GB/alan/medium/en_GB-alan-medium.onnx) · [Passende Konfiguration](https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_GB/alan/medium/en_GB-alan-medium.onnx.json)

Die Hörprobe prüft die lokale Sprachausgabe. Für den Beitrittstest müssen beide Personen mit dem Server verbunden sein. Beim Starten und beim eigenen Kanalwechsel wird die vorhandene Besetzung still eingelesen. Unter Windows entfernen lässt sich die App über „Installierte Apps“, unter Linux über den mitinstallierten Eintrag „TS6-Kanalansage entfernen“.
