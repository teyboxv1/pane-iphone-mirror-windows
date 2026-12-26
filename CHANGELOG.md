# Changelog

## Unreleased
- Add a Simplified Chinese README (`README.zh-CN.md`) with a language switcher in the English README.

## 1.5.0 — 2026-12-20

1.5.0 includes the security fixes prepared as 1.4.1, which was not released on its own.

### Interface

- Choose how the device frame looks from the Display panel: Auto, Modern, Classic, Compact, Minimal, Classic iPhone (Home button), Tablet, or Screen only.
- Auto picks a frame from the connected model, such as a Home-button frame for iPhone SE or a tablet frame for iPad.
- Pick a finish (Graphite, Black, Silver, Natural titanium, Deep blue) and turn side buttons and the frame shadow on or off. Choices are saved.
- The frame follows the picture's real size and rotation, including which side the camera sits on in landscape. Touch input still maps to the picture, not the frame.

### Security

- Fix a vulnerability, reported privately by Zhaobin Xu (@JaspinXu), that let any web page the user visited send requests to Pane's local servers while Pane was running. It could tap, type and press buttons on a mirrored iPhone, move clipboard text, and, through DNS rebinding, read device details and the screen stream.
  - Both local servers (8765 and the screen server on 8766) now answer only requests that name Pane's own address and come from Pane's own page.
  - Every API and mirror request needs a session that Pane sets up when it opens its window. A new launch signs old windows out.
  - The screen server needs a password that changes every launch and only Pane's proxy sends. The proxy forwards only the routes Pane's pages use.
- Limit request sizes and accept only JSON bodies; add request timeouts, a connection cap, and an exclusive bind on Pane's port.
- A second launch opens a window only after the running copy proves it is Pane.
- Run `sc.exe` and Shairport only from fixed locations, never from the current folder or the folder Pane.exe was started from.
- Add a Content Security Policy and other security headers.
- Keep typed keys and clipboard text out of `pane.log`, cap the log at 5 MiB, and stop showing internal error details to the page.
- Releases are built by GitHub Actions from the tagged commit, with a build-provenance attestation. Check a download with `gh attestation verify Pane.exe --repo teyboxv1/pane-iphone-mirror-windows`.

### Changes you may notice

- Pane Audio starts only after you open its panel once, then on every later launch.
- `Pane.exe` now looks for `shairport.exe` in `%LOCALAPPDATA%\Pane\bin`. Move it there if you used Pane Audio before.
- Pane manages only the Pane Audio receiver it started; a Shairport you started yourself is left alone.
- When running from source, open the one-time link the server prints. Window buttons do nothing in an ordinary browser tab.

## 1.4.0 — 2026-12-05

### Interface

- Redesign Pane with a graphite and midnight workspace, device-focused ambient light, a connection island, and a new glossy blue Pane logo.
- Add a floating toolbar beside or below the device, with drag-and-drop customization, saved tool order, compact controls, and consistent popovers.
- Clarify disconnected, setup, connecting, mirroring, and error states. The connection panel only offers Start mirroring when a device or paired Wi-Fi transport is available.

### Mirroring and tools

- Pane Audio stays in the tray and starts again if its window is closed.
- Save a PNG screenshot or a WebM recording of the live picture.
- Copy text between the Windows clipboard and the iPhone pasteboard while mirroring.
- The build signs `Pane.exe` when `PANE_SIGN_THUMBPRINT` is set to a code-signing certificate. Without that certificate the file stays unsigned, and SmartScreen still warns.
- Decode the full HEVC frame on Windows using the encoded dimensions, and map clicks and drags to the device's touch surface after iPad rotation.
- Use a tablet-shaped frame without an iPhone notch when mirroring an iPad.

## 2026-11-19

Windows build: Pane 1.0.2.

### Fixes

- Wi-Fi discovery keeps a Windows mobile hotspot. That hotspot is a Wi-Fi Direct adapter with a private address, usually `192.168.137.1`, and it was being skipped with the idle Miracast adapters.
- Wi-Fi tunnel setup returns the `TunnelProvider` type that pymobiledevice3 11.59 expects, and still returns the older pair on earlier releases.

## 2026-11-17

Windows build: Pane 1.0.1.

### Requirements

- Live video requires **iOS / iPadOS 27 or newer**. iOS 26 and older can connect, but the phone does not send picture frames.
- The README states that minimum in the prerequisites.

### Fixes

- The phone frame fits the window instead of being stuck at a tall minimum height, so the bottom of the screen is not clipped.
- Landscape video, and the rotate buttons, turn the phone frame with the picture.
- Wi-Fi discovery skips VPN and virtual adapters, prefers the real Wi-Fi address, and explains when the iPhone is not broadcasting or is still on the USB cable.
- Bonjour queries forward extra arguments so newer pymobiledevice3 does not raise `TypeError` on `send_query_all`.
- The local UI server speaks HTTP/1.1 and returns a JSON error if a page request fails.

### Added

- Optional AirPlay audio. If `handset/bin/shairport.exe` (Shairport4w, GPL-3.0) is present, Pane starts it as "Pane Audio" and shows connection status. A missing binary does not stop the app. See `handset/bin/NOTICE.txt`.
- Compact window layout, with minimize, close, drag, and resize through the Chrome or Edge app window.
