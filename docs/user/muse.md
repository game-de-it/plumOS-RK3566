# Chat with Muse

[日本語](muse.ja.md) · [Guide index](README.md) · [First-time setup on Mac or Windows](muse-setup.md)

Connect the handheld to Wi-Fi and open **START → Apps → Muse**. If a setup screen appears, [pair your SD card](muse-setup.md) first. After pairing, you can leave your computer off. You can chat with the D-pad and A even without a microphone or Bluetooth on the handheld.

## Start a conversation

1. Choose **Start a conversation** and pick one of 16 topics, such as “Let's talk about games.” Move up or down one item, or left or right four at a time. **Pressing A sends the selected message.**
2. To let your avatar start instead, choose **Let [name] ask me something** on the first screen.
3. After the avatar replies, four suggestions appear for what you might say next. Read them, select one with up or down, then press A to send. Press X to request alternatives. If generation fails, Muse shows preset choices.

Flashing arrows beside long replies indicate more pages. Press left or right to read them while playback continues. Press B for options to change topics, request another question or resume. SELECT jumps to the topic list.

## Talk with a microphone

If the handheld lacks a working microphone, connect a USB microphone to its OTG port.

| Control | Action |
| --- | --- |
| Hold R1 | Test the mic. Stay quiet until prompted, then speak and watch the meter. This test sends no audio. |
| Hold Y | Choose **Talk with the microphone** or use the reply screen. Speak, then **release to send**. Press B while recording to discard. Recordings that are too quiet or exceed 20 seconds are discarded. |
| L1 | Toggle internal and automatic audio output. Internal is selected at launch. Choose it if replies come through your USB microphone's headphone jack. |
| START + left or right | Decrease or increase display brightness. |

Muse receives your messages and submitted recordings. Generating suggestions uses the latest reply, plus the previous choices when you request alternatives. You cannot recall a sent message.

## Appearance and language

- **START → Color theme** offers 16 palettes. Preview with up or down, save with A or cancel with B.
- After changing your avatar in the phone app, wait for background sync or select **START → Sync avatar**.
- In the handheld frontend, change **START → System Settings → Language**, then reopen Muse. The interface supports English, Japanese, Simplified Chinese, German, French and Portuguese. The voice and language of actual replies also depend on Muse settings and conversation context.

### Pick a foreground and background

Place images on the user partition of SD1. On the handheld, this is `/storage/user/Images/Muse/`.

```text
Images/Muse/
├── foreground.png
├── background.png
├── foreground/
│   └── Bamboo.png
└── background/
    └── Stars.jpg
```

To try the [ninja house sample](../../prototype/muse/samples/ninja-house), download `background.png` and `foreground.png` and put both directly in `Images/Muse/` as shown above.

Use a PNG with a transparent center in front of the avatar and a PNG or JPEG behind it. The suggested size is 720×420 pixels. Limits are 4096 pixels per side, 12 megapixels total and 16 MiB per file. Images are center-cropped to fit.

Open **START → Foreground & background**, select a layer, preview with up or down and save with A. **Default** uses the file directly under Muse. **Off** hides one layer. **Turn both off** keeps the files. Some official animations retain their original background.

## Exit, reconnect or unpair

- **Exit** with START → **Exit Muse** → **Exit**, then press A. The next launch starts a fresh conversation.
- **If offline**, open the avatar screen on your phone and choose **Reconnect** on the handheld. An active session may continue while the phone sleeps.
- **Before giving away the SD card or changing accounts**, select START → **Unpair this SD card** → **Unpair and return to setup**, then press A. You can also unpair from the offline screen. This removes credentials and cached avatars from the SD card. Themes, image selections and phone chat history remain. Press B during setup to leave the card unpaired, or [pair it again](muse-setup.md).

Unpairing does not remove the old entry from your phone or revoke the SDK token. If needed, remove the old device in Muse and manage the token on the [official SDK tokens page](https://gadgets.muse.ai/settings/sdk-tokens).
