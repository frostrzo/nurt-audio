# Nurt Audio – use your HomePod as a Windows speaker

**English** · [Polski](README.pl.md)

Nurt Audio sends your Windows PC's sound to a HomePod (including HomePod mini) or any other AirPlay speaker. The HomePod shows up in Windows' normal list of sound outputs: pick it like you'd pick headphones, and the sound comes out of the HomePod.

## Download and install

1. Open **[Releases](../../releases/latest)** and download **`NurtAudio.exe`**. No Python or anything else needed.
2. Move it somewhere permanent, e.g. `Documents\Nurt Audio\`. It will start with Windows from there.
3. Run it. Windows may show *“Windows protected your PC”*, because the app isn't code-signed (signing certificates are expensive for a free project). Click **More info → Run anyway**.
4. Choose your language. The setup guide opens. In short:
   - install the free **VB-CABLE** driver ([vb-audio.com/Cable](https://vb-audio.com/Cable/)) and restart your PC,
   - in Sound settings, rename the “CABLE Input” output to **HomePod**,
   - in the Nurt Audio tray menu (next to the clock), pick your speaker.
5. From then on: click the speaker icon on the taskbar (or press `Win`+`Ctrl`+`V`) and choose **HomePod**.

Nurt Audio starts with Windows (you can turn that off in the menu) and runs quietly in the system tray.

<details>
<summary>Run from source instead (Python 3.11+)</summary>

Download the code (green **Code** button → *Download ZIP*), unzip it and double-click **`Start Nurt Audio.bat`**. The first time, it creates a private Python environment and installs the pinned libraries from `requirements.txt` (about a minute). You need [Python 3.11+](https://www.python.org/downloads/), installed with *Add python.exe to PATH* ticked.
</details>

## What it does automatically

- Connects to the HomePod when you select the “HomePod” output, and disconnects when you switch back.
- Applies the Windows volume (slider, volume keys, mute) to the HomePod.
- Releases the HomePod after 15 minutes of silence and reconnects when sound plays again.
- If you play something on the HomePod from your iPhone, the PC steps aside and won't take the speaker back until something new starts playing on the computer.
- If the connection drops for another reason, it reconnects, waiting a little longer after each failed attempt.

## Tray menu

- **Speaker**: choose the AirPlay speaker.
- **Speaker volume**: set the volume directly. You can also turn off following the Windows volume here.
- **Mode**: “When you pick the HomePod output” (recommended, uses VB-CABLE) or “Always send all computer audio” (no driver, but the sound also keeps playing from your normal speakers).
- **Latency**: standard ~1.5 s, low ~0.5 s or minimal ~0.3 s. Lower values work better with video but are more sensitive to weak Wi-Fi.
- **Enabled**: master switch. Left-clicking the icon toggles it too.
- **Language / Język**: English or Polish.

## Troubleshooting

- **HomePod not found:** the PC and HomePod must be on the same network. On the first connection, allow Python through Windows Firewall for **private networks**. In the Home app, set speaker access to “Anyone on the same network”.
- **Log:** `nurt-audio.log` next to `NurtAudio.exe` (also `%APPDATA%\NurtAudio\nurt-audio.log`). When running from source, `Diagnostics (console).bat` shows the log live.
- **Sound test:** quit Nurt Audio and run `NurtAudio.exe --diag` (from source: `Sound test.bat`). It records a few seconds of what it captures from Windows and plays three test tones on the speaker, so you can tell whether a problem comes from capturing the sound on the PC or from the connection to the speaker. Results are saved in `diag/`.
- **Uninstall:** untick *Start with Windows* in the menu, quit, and delete the app (`Remove autostart.bat` does the same when running from source). Remove VB-CABLE with its own installer (*Remove Driver*).

## How it works

Windows apps play into VB-CABLE. Nurt Audio records the other end of the cable through WASAPI ([soundcard](https://github.com/bastibe/SoundCard)) and streams it live over AirPlay using [pyatv](https://github.com/postlund/pyatv)'s RAOP implementation, through a custom real-time audio source. Windows endpoint volume is read through the Core Audio COM API (`IAudioEndpointVolume`) and applied to the speaker.

## Building the .exe

`NurtAudio.exe` is built automatically by GitHub Actions on a Windows machine (`.github/workflows/build.yml`) whenever a release is published, using PyInstaller and the pinned versions in `requirements.txt`. The build checks that the exe starts and loads all its modules (`--selftest`) before attaching it to the release.

## License and dependencies

Nurt Audio's code is licensed under the MIT License (see `LICENSE`).

`nurt_audio/_vendor/srptools` contains [srptools](https://github.com/idlesign/srptools) 1.0.1 (BSD 3-Clause, with its `LICENSE` file). It's bundled on purpose: pyatv doesn't work with HomePods when paired with the newer srptools 2.0.

Other libraries are installed from PyPI (`requirements.txt`): [pyatv](https://github.com/postlund/pyatv) (MIT), [soundcard](https://github.com/bastibe/SoundCard) (BSD-3), [pystray](https://github.com/moses-palmer/pystray) (LGPL-3.0), numpy, Pillow. VB-CABLE isn't included: you download it yourself from VB-Audio.

This project isn't affiliated with Apple. HomePod and AirPlay are trademarks of Apple Inc.
