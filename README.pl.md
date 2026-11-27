# Nurt Audio – HomePod jako głośnik Windows

[English](README.md) · **Polski**

Nurt Audio wysyła dźwięk z komputera z Windows na HomePoda (także mini) albo inny głośnik AirPlay. HomePod pojawia się na zwykłej liście wyjść dźwięku w Windows: wybierasz go jak słuchawki i dźwięk leci z HomePoda.

## Pobieranie i instalacja

1. Wejdź w **[Releases](../../releases/latest)** i pobierz **`NurtAudio.exe`**. Nie trzeba instalować Pythona ani niczego innego.
2. Przenieś plik w stałe miejsce, np. `Dokumenty\Nurt Audio\`. Stamtąd będzie uruchamiał się razem z Windows.
3. Uruchom go. Windows może pokazać komunikat *„System Windows ochronił ten komputer”*, bo aplikacja nie ma podpisu cyfrowego (certyfikat do podpisu jest drogi jak na darmowy projekt). Kliknij **Więcej informacji → Uruchom mimo to**.
4. Wybierz język. Otworzy się instrukcja konfiguracji. W skrócie:
   - zainstaluj darmowy sterownik **VB-CABLE** ([vb-audio.com/Cable](https://vb-audio.com/Cable/)) i uruchom komputer ponownie,
   - w Ustawieniach dźwięku zmień nazwę wyjścia „CABLE Input” na **HomePod**,
   - w menu ikony Nurt Audio (zasobnik obok zegara) wybierz swój głośnik.
5. Od teraz: ikona głośnika na pasku zadań (albo `Win`+`Ctrl`+`V`) → **HomePod**.

Nurt Audio sam włącza się razem z Windows (wyłączysz to w menu) i działa w tle w zasobniku.

<details>
<summary>Uruchamianie z kodu źródłowego (Python 3.11+)</summary>

Pobierz kod (zielony przycisk **Code** → *Download ZIP*), rozpakuj i kliknij dwa razy **`Start Nurt Audio.bat`**. Za pierwszym razem skrypt tworzy osobne środowisko Pythona i instaluje biblioteki w wersjach z `requirements.txt` (ok. minuty). Potrzebny jest [Python 3.11+](https://www.python.org/downloads/) z zaznaczonym *Add python.exe to PATH*.
</details>

## Co robi samo

- Łączy się z HomePodem, gdy wybierzesz wyjście „HomePod”, i rozłącza, gdy przełączysz na inne.
- Przenosi głośność z Windows (suwak, klawisze, wyciszenie) na HomePoda.
- Po 15 minutach ciszy zwalnia HomePoda. Wraca, gdy znów coś zagra.
- Jeśli puścisz coś na HomePoda z iPhone’a, komputer ustąpi i nie przejmie głośnika, dopóki na komputerze nie zacznie grać coś nowego.
- Gdy połączenie zerwie się z innego powodu, łączy się ponownie, za każdym razem odczekując coraz dłużej.

## Menu ikony

- **Głośnik**: wybór głośnika AirPlay.
- **Głośność głośnika**: ustawienie głośności wprost. Tu też wyłączysz sterowanie głośnością z Windows.
- **Tryb**: „Gdy wybierzesz wyjście HomePod” (zalecany, z VB-CABLE) albo „Zawsze cały dźwięk komputera” (bez sterownika, ale dźwięk gra wtedy też z normalnych głośników).
- **Opóźnienie**: standardowe ~1,5 s, niskie ~0,5 s albo minimalne ~0,3 s. Niższe są lepsze do filmów, ale bardziej wrażliwe na słabe Wi-Fi.
- **Włączone**: główny wyłącznik. Lewy klik na ikonie przełącza to samo.
- **Język / Language**: polski albo angielski.

## Gdy coś nie działa

- **Nie widać HomePoda:** komputer i HomePod muszą być w tej samej sieci. Przy pierwszym połączeniu zezwól Pythonowi w Zaporze Windows na **sieci prywatne**. W aplikacji Dom ustaw dostęp do głośników na „Każdy w tej samej sieci”.
- **Log:** `nurt-audio.log` obok `NurtAudio.exe` (także `%APPDATA%\NurtAudio\nurt-audio.log`). Przy uruchamianiu z kodu źródłowego `Diagnostics (console).bat` pokazuje log na żywo.
- **Test dźwięku:** zamknij Nurt Audio i uruchom `NurtAudio.exe --diag` (z kodu źródłowego: `Sound test.bat`). Nagra kilka sekund tego, co przechwytuje z Windows, i zagra na głośniku trzy dźwięki testowe. Dzięki temu widać, czy problem leży w przechwytywaniu dźwięku na komputerze, czy w połączeniu z głośnikiem. Wyniki zapisuje w folderze `diag/`.
- **Usunięcie:** odznacz w menu *Uruchamiaj razem z Windows*, zamknij aplikację i usuń plik (przy uruchamianiu z kodu źródłowego to samo robi `Remove autostart.bat`). VB-CABLE usuniesz jego instalatorem (*Remove Driver*).

## Budowanie pliku .exe

`NurtAudio.exe` buduje się automatycznie przez GitHub Actions na maszynie z Windows (`.github/workflows/build.yml`) przy każdym opublikowanym wydaniu. Używa PyInstallera i wersji bibliotek z `requirements.txt`. Przed dołączeniem pliku do wydania build sprawdza, czy exe się uruchamia i ładuje wszystkie moduły (`--selftest`).

## Licencja i zależności

Kod Nurt Audio jest na licencji MIT (plik `LICENSE`).

W folderze `nurt_audio/_vendor/srptools` jest dołączona biblioteka [srptools](https://github.com/idlesign/srptools) 1.0.1 (licencja BSD 3-Clause, plik `LICENSE` obok). Jest tam celowo: pyatv nie działa z HomePodem w połączeniu z nowszym srptools 2.0.

Pozostałe biblioteki instalują się z PyPI (`requirements.txt`): [pyatv](https://github.com/postlund/pyatv) (MIT), [soundcard](https://github.com/bastibe/SoundCard) (BSD-3), [pystray](https://github.com/moses-palmer/pystray) (LGPL-3.0), numpy, Pillow. VB-CABLE nie jest dołączony, użytkownik pobiera go sam ze strony VB-Audio.

Projekt nie jest powiązany z Apple. HomePod i AirPlay to znaki towarowe Apple Inc.
