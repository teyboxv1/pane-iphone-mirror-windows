# Changelog

## Unreleased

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
