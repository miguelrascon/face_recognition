# Christmas face recognition greeter

A small Christmas project: a webcam recognizes whoever walks in, greets them out loud with their own phrase and plays their song.

Windows only (it uses the SAPI voices through pyttsx3).

## Setup

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

`dlib` needs CMake and the Visual Studio C++ Build Tools to install. I used Python 3.8.

## How to use it

1. Put a few photos of each person in `fotos/<name>/`.
2. Copy `personas.ejemplo.json` to `personas.json` and set each person's phrase and song (mp3 files in `musica/`). The keys must match the folder names in `fotos/`.
3. Optionally add a short beep at `sfx/beep.mp3` for the scanning sound.
4. Encode the faces (creates `caras_codificadas.dat`):
   ```
   python face_recognition_test_02.py
   ```
5. Run it:
   ```
   python musica_02.py
   ```

Keys: `q` quit, `m` stop the music, `5` / `6` lower / raise how many detections are needed before greeting someone.

## Note

Photos, face encodings and `personas.json` are personal data and are ignored by git. Don't upload them.
