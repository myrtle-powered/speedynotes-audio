# Speedy Notes audio

Recordings for the study guides on [speedynotes.in](https://www.speedynotes.in). The voices are made by computer.

- Tamil: [Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts) by AI4Bharat (Apache 2.0). Listed in `index.json`.
- English: [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0). Listed in `en.json`.

The job in `.github/workflows/record.yml` runs once a day and records new or changed guides in English.

Each `.json` next to a recording holds the start of every paragraph and the second it begins.
