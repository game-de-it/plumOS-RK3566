# Set up Muse for the first time

[日本語](muse-setup.ja.md) · [Guide index](README.md) · [Using Muse](muse.md)

**You need a phone, a computer and your handheld for pairing.** The computer handles Bluetooth communication with the phone. The handheld uses Wi-Fi and saves its registration on SD1. If you already see the Home screen with Talk, Play, Make and Media, skip to [Using Muse](muse.md).

## 1. Sign in before you start

- **Android phone or iPhone** — Install the Muse app, sign in and check that your avatar appears. Turn on Bluetooth. In Muse settings, open **Devices** and enable **Allow community devices**. Some versions place this under Developer mode.
- **Mac or Windows PC** — Sign in to the same Muse account in your **default browser**. Check that you can open the [SDK tokens page](https://gadgets.muse.ai/settings/sdk-tokens) and review the [SDK terms](https://gadgets.muse.ai/sdk-terms).
- **Handheld** — [Connect to Wi-Fi](network.md) on the same home network as the computer. A wired connection for the computer is fine. Check the handheld's date and time.

## 2. Choose Muse Setup

Use a plumOS build that includes Muse. Muse Setup runs on the computer for pairing. Keep the files on the computer.

| Computer | Extract this archive | Open |
| --- | --- | --- |
| Intel or Apple Silicon Mac, macOS 13 or later | `Muse-Setup-macOS.zip` | `Muse Setup.app` |
| Intel or AMD, Windows 10 version 2004 or later or Windows 11 | `Muse-Setup-Windows-x64.zip` | `MuseSetup.exe` |
| Windows on Arm | `Muse-Setup-Windows-arm64.zip` | `MuseSetup.exe` |

The computer needs Bluetooth LE peripheral mode. Turn on Bluetooth and keep the phone nearby. Check the archive source and SHA-256 before extracting it. No separate Python or .NET installation is required.

## 3. Match the handheld and computer

1. On the handheld, open **START → Apps → Muse** and leave the setup screen open.
2. Launch Muse Setup on the computer. On Mac, allow Bluetooth and local network access when prompted. Setup 0.1.5 starts in your computer's language and switches to the plumOS language when it finds the handheld.
3. **Only if all eight digits match**, press A on the handheld and check **The codes on both screens match** on the computer. If they differ, press B to cancel.
4. Click **Get your SDK token**. Copy your personal token into the masked field in Setup and click **Start pairing**. Keep the token private. Leave it out of screenshots and support requests.

## 4. Add the device from your phone

### Mac

When the Mac displays a device name, open **Devices → +** in Muse on your phone. Select the name starting with `MuseGadget` that matches the Mac screen, including the suffix.

### Windows

Approve the Muse Setup administrator prompt if it appears. Wait until Setup asks you to add the device. In Muse on your phone, open **Devices → +** and select **MG-WIN**. Cancel if you cannot identify your device.

Setup temporarily changes the Bluetooth name. The computer name stays the same. Bluetooth peripherals such as a mouse may disconnect briefly. After completion or cancellation, let Setup restore the name before unplugging the adapter or closing the app.

### Check the result

On the phone, choose **Use current connection** when asked about Wi-Fi. The pairing window lasts ten minutes. Once Setup reports completion, close it and wait for the avatar and Home screen with Talk, Play, Make and Media on the handheld. [Start a conversation](muse.md)

## If setup stalls

| Symptom | What to try |
| --- | --- |
| Muse is missing from Apps | Check that your plumOS build includes Muse. The desktop utility only pairs the handheld. |
| Setup keeps searching | Check the network and whether the SD card is already paired. After a disconnect, press A on the handheld's retry screen, then **Scan again** on the computer. If an old code remains, exit with B and reopen Muse from Apps. |
| No device on the phone | Check community device access and Bluetooth permissions. Close the search screen and tap + again. Check the antenna on desktop PCs. |
| Windows Bluetooth name error 4 | Close Bluetooth monitoring and configuration tools and retry. If restoration fails, reconnect the same adapter and follow the recovery prompt in Setup. |
| Paired but offline | Open the avatar screen on the phone and select **Reconnect** on the handheld before considering unpairing. |
