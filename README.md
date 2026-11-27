# Nurt Audio – use your HomePod as a Windows speaker

**English** · [Polski](README.pl.md)

Nurt Audio sends your Windows PC's sound to a HomePod (including HomePod mini) or any other AirPlay speaker. The HomePod shows up in Windows' normal list of sound outputs: pick it like you'd pick headphones, and the sound comes out of the HomePod.

## Getting started

1. Double-click **`Start Nurt Audio.bat`**. The first time, it installs the required libraries (about a minute). You need [Python 3.10+](https://www.python.org/downloads/), installed with *Add python.exe to PATH* ticked.
2. Choose your language (English or Polish). The setup guide then opens (`nurt_audio/guide_en.html`). In short:
   - install the free **VB-CABLE** driver ([vb-audio.com/Cable](https://vb-audio.com/Cable/)) and restart your PC,
   - in Sound settings, rename the “CABLE Input” output to **HomePod**,
   - in the Nurt Audio tray menu (next to the clock), pick your speaker.
3. From then on: click the speaker icon on the taskbar (or press `Win`+`Ctrl`+`V`) and choose **HomePod**.

Nurt Audio starts with Windows (you can turn that off in the menu) and runs quietly in the system tray.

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
- **Log:** `nurt-audio.log` in this folder (also `%APPDATA%\NurtAudio\nurt-audio.log`). You can also quit Nurt Audio and run `Diagnostics (console).bat` to watch the log live.
- **Sound test:** quit Nurt Audio and run `Sound test.bat`. It records a few seconds of what it captures from Windows and plays three test tones on the speaker, so you can tell whether a problem comes from capturing the sound on the PC or from the connection to the speaker. Results are saved in `diag/`.
- **Uninstall:** run `Remove autostart.bat`, then delete the folder. Remove VB-CABLE with its own installer (*Remove Driver*).

## How it works

Windows apps play into VB-CABLE. Nurt Audio records the other end of the cable through WASAPI ([soundcard](https://github.com/bastibe/SoundCard)) and streams it live over AirPlay using [pyatv](https://github.com/postlund/pyatv)'s RAOP implementation, through a custom real-time audio source. Windows endpoint volume is read through the Core Audio COM API (`IAudioEndpointVolume`) and applied to the speaker.

## License and dependencies

Nurt Audio's code is licensed under the MIT License (see `LICENSE`).

`nurt_audio/_vendor/srptools` contains [srptools](https://github.com/idlesign/srptools) 1.0.1 (BSD 3-Clause, with its `LICENSE` file). It's bundled on purpose: pyatv doesn't work with HomePods when paired with the newer srptools 2.0.

Other libraries are installed from PyPI (`requirements.txt`): [pyatv](https://github.com/postlund/pyatv) (MIT), [soundcard](https://github.com/bastibe/SoundCard) (BSD-3), [pystray](https://github.com/moses-palmer/pystray) (LGPL-3.0), numpy, Pillow. VB-CABLE isn't included: you download it yourself from VB-Audio.

This project isn't affiliated with Apple. HomePod and AirPlay are trademarks of Apple Inc.
