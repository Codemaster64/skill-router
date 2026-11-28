# Credits & Third-Party Licenses — skill-router Launch Film

All visuals, UI components, animations, and layout are original code authored for `skill-router` (https://github.com/Codemaster64/skill-router).

## Fonts (SIL Open Font License 1.1)
- **Inter** — Rasmus Andersson, Google Fonts (`ofl/inter`), SIL Open Font License 1.1 (https://scripts.sil.org/OFL)
- **Inter Tight** — Rasmus Andersson, Google Fonts (`ofl/intertight`), SIL Open Font License 1.1 (https://scripts.sil.org/OFL)
- **JetBrains Mono** — JetBrains s.r.o., Google Fonts (`ofl/jetbrainsmono`), SIL Open Font License 1.1 (https://scripts.sil.org/OFL)

## Audio Samples & Sound Effects
- **Versilian Community Sample Library (VCSL)** — Versilian Studios / Sam Gossner (https://github.com/sgossner/VCSL), CC0 1.0 Universal (marimba, vibraphone, vibraphone_bowed, glockenspiel, shaker)
- **earshot (`launch` sound kit)** — Leonxlnx/earshot (`forge_v2r6+forge04r1+fit1+pluck1`, including CC0-fitted `fit/click/floss_lid` and procedural launch-film sound bank), free to use without credit

## Voice Synthesis
- **Microsoft Edge Multilingual Neural TTS (`en-US-AndrewMultilingualNeural`)** via `edge-tts` (online Microsoft speech service; review Microsoft's speech service terms for commercial distribution), mastered through a transparent zero-phase HPF path and linear EBU R128 loudness normalization.

## Production Toolchain
- Rendered deterministically with Playwright Chromium, Python (`numpy`, `scipy`, `soundfile`), Faster-Whisper ASR check, `earshot` (CLAP/AST mix critique & visual sheet), and FFmpeg (`yuv420p` BT.709 `+faststart`).
