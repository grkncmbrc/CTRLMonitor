# CTRLMonitor

Change your monitor's OSD settings from Windows — no more fiddling with the buttons on the back of the screen.

CTRLMonitor talks to your monitor over **DDC/CI**, the same channel the on-screen menu uses, so you can adjust brightness, contrast, color, input source, volume and more with your mouse, and save your favorite setups as profiles.

![CTRLMonitor](docs/screenshot.png)

## Features

- **Multiple monitors** – every DDC/CI monitor shows up in the sidebar; click one to control it
- **Input switching** – jump between DisplayPort / HDMI / USB-C with one click
- **Picture, color, audio** – brightness, contrast, sharpness, color presets, RGB gains, volume, mute
- **System** – power mode, OSD language, factory / color / brightness resets
- **Profiles** – save the current settings as "Night", "Gaming", … and re-apply them with a click
- **All VCP codes** – a raw view of every code your monitor supports, with read and write
- **Adapts to your monitor** – only the controls your monitor reports are shown
- **Command line** – script it or bind it to a shortcut
- **English / Türkçe** interface
- **No dependencies** – pure Python standard library (`ctypes` + `tkinter`)

## Requirements

- Windows 10 / 11
- Python 3.9+ ([python.org](https://www.python.org/downloads/))
- A monitor with **DDC/CI enabled** in its OSD menu

## Getting started

```
git clone https://github.com/grkncmbrc/CTRLMonitor.git
cd CTRLMonitor
py ctrlmonitor.py
```

Or double-click `CTRLMonitor.bat` to start it without a console window.

## Command line

```
py ctrlmonitor.py --list                    # list monitors
py ctrlmonitor.py --get 10                  # read brightness (VCP 0x10)
py ctrlmonitor.py --set 10 60 --monitor 1   # set brightness to 60
py ctrlmonitor.py --set 60 0x11             # switch input to HDMI 1
py ctrlmonitor.py --profile "Night"         # apply a saved profile
```

VCP codes are given in hex. Common ones: `10` brightness, `12` contrast, `14` color preset, `60` input source, `62` volume, `D6` power mode.

## Limitations

- Laptop built-in panels don't support DDC/CI.
- Some USB docks, DisplayLink adapters, KVM switches and HDMI converters don't pass DDC/CI through; connect the monitor directly to the GPU.
- Monitors implement DDC/CI differently. Some report non-standard codes or ignore certain commands.
- Switching to an input this PC isn't connected to, or turning the monitor off, may require the monitor's own buttons to come back.

## How it works

`ddc.py` uses the Windows Monitor Configuration API in `dxva2.dll` (`GetVCPFeatureAndVCPFeatureReply`, `SetVCPFeature`, capabilities string parsing) through `ctypes`. `ctrlmonitor.py` is the tkinter UI and CLI, and `i18n.py` holds the translations.

## License

[MIT](LICENSE)
