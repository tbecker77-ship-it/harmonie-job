# HARMONIE-Job (AEMET, Spanien/Balearen/Kanaren)

Doppelklick auf `einrichten.bat` (einmalig). Sie
1. installiert bei Bedarf die GitHub-Konsole (gh) und git,
2. meldet dich bei GitHub an (Browser),
3. legt das Repo `harmonie-job` an (öffentlich, enthält nur Skript und AEMET-Werte je Spot-Nummer, keine Namen, keine Schlüssel),
4. lädt den Job hoch und startet den ersten Lauf,
5. zeigt dir am Ende die Adresse der fertigen Datei.

Der Job läuft danach selbst um 03:20, 09:20, 15:20 und 21:20 UTC, holt die AEMET-Archive (Halbinsel/Balearen 33 MB, Kanaren 7,6 MB), liest Wind (km/h-Stufe), Böen und Richtung für jeden Spot und schreibt `harmonie-es.json` (ca. 20 KB) auf den Zweig `daten`.

Wichtig: GitHub schaltet geplante Läufe ab, wenn 60 Tage lang nichts im Repo passiert. Jeder Lauf überschreibt den Zweig `daten`, das zählt als Aktivität. Falls doch einmal abgeschaltet: im Repo unter Actions auf „Enable“ klicken.

Test lokal: `python harmonie-job.py --out test.json` (braucht numpy, tifffile, imagecodecs).
Quelle: © AEMET, Nutzung mit Nennung erlaubt (CC BY 4.0).
