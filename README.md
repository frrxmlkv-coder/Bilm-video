# Bilim video

Bolalar uchun ilmiy mavzulardagi animatsion vertikal videolarni avtomatik yig'adi.

1. Telegram botga mavzu yoziladi, ssenariy va ovoz tasdiqlanadi.
2. `video.yml` har 10 daqiqada navbatni tekshiradi va videoni yig'adi.
3. Tayyor video Telegram'ga yuboriladi.

- `render.py`: ssenariy JSON va WAV'dan 1080x1920 video
- `worker.py`: navbat bilan aloqa
- `samples/1.json`: namuna, `python3 render.py samples/1.json namuna.mp4`

Repoda kalit yoki parol yo'q: kirish GitHub'ning bir martalik imzosi (OIDC) orqali tekshiriladi.
Shrift: Baloo 2 (SIL Open Font License).
