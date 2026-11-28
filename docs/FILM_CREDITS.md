# Credits & Third-Party Licenses — skill-router Launch Film

All visuals, UI components, animations, and layout are original code authored for `skill-router` (https://github.com/Codemaster64/skill-router).

## Fonts (SIL Open Font License 1.1)
- **Inter** — Rasmus Andersson, Google Fonts (`ofl/inter`), SIL Open Font License 1.1 (https://scripts.sil.org/OFL)
- **Inter Tight** — Rasmus Andersson, Google Fonts (`ofl/intertight`), SIL Open Font License 1.1 (https://scripts.sil.org/OFL)
- **JetBrains Mono** — JetBrains s.r.o., Google Fonts (`ofl/jetbrainsmono`), SIL Open Font License 1.1 (https://scripts.sil.org/OFL)

## Audio Samples & Sound Effects
- **Versilian Community Sample Library (VCSL)** — Versilian Studios / Sam Gossner (https://github.com/sgossner/VCSL), CC0 1.0 Universal (marimba, vibraphone, vibraphone_bowed, glockenspiel, shaker)
- **earshot (`launch` sound kit)** — Leonxlnx/earshot (`forge_v2r6+forge04r1+fit1+pluck1`, including CC0-fitted `fit/click/floss_lid` and procedural launch-film sound bank), free to use without credit

## Voice Synthesis (Local GPU)
- **Higgs Audio v3 TTS (`higgs-audio-v3-tts-4b`)** — Boson AI (https://huggingface.co/bosonai/higgs-audio-v3-tts-4b), **Boson Higgs Audio v3 Research and Non-Commercial License** (includes a free Creator Use Grant for videos with attribution to Boson AI's Higgs Audio; separate commercial license required for commercial product redistribution beyond the Creator Use Grant). Synthesized locally via AudioCPP Q8_0 GGUF on Vulkan GPU.
- **Speaker Reference Audio** — **LibriSpeech ASR corpus (`test-clean`, speaker 1272)** (https://www.openslr.org/12), **CC BY 4.0** (Panayotov et al., derived from public-domain LibriVox audiobooks), used to anchor natural human studio acoustics and zero-spike cadence.

## Production Toolchain
- Rendered deterministically with Playwright Chromium, AudioCPP (Vulkan GPU), Python (`numpy`, `scipy`, `soundfile`), Faster-Whisper ASR check, `earshot` (CLAP/AST mix critique & visual sheet), and FFmpeg (`yuv420p` BT.709 `+faststart`).
