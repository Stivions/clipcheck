# ClipCheck

Catch bad subtitle timing and hard-to-read captions before you publish a Short. ClipCheck checks UTF-8 SRT files locally: it does not upload, edit, or collect anything. Requires Python 3.10 or newer; no packages to install.

```sh
python clipcheck.py short.srt
python clipcheck.py captions.srt --max-cps 18 --max-line 30 --json
python -m unittest -v
```

The sample intentionally contains an overlap and a fast, long line. Reports flag malformed cues, out-of-order timestamps, overlaps, long durations, long lines, and fast reading speed. Defaults are editing heuristics, not YouTube rules. The text report points to source line numbers. JSON reports contain a version number and stable finding codes. Exit codes: 0 clean, 1 findings, 2 bad arguments/unreadable input. ClipCheck counts Unicode code points after normalization, not visual width; preview the actual video for final decisions.

## Español

Revisa tus subtítulos SRT antes de publicar. Detecta cruces de tiempo, marcas fuera de orden, líneas largas y texto que pasa demasiado rápido. Todo se hace en tu equipo: ClipCheck no sube ni modifica tu archivo.

En Windows usa `py -3 clipcheck.py short.srt` si `python` no está en el PATH. Agrega `--json` para integrar la revisión en un flujo automático. Ajusta los límites con `--max-cps`, `--max-line`, `--max-lines` y `--max-duration`.

[MIT License](LICENSE)
