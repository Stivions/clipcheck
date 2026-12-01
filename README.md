# ClipCheck

**Catch subtitle timing and readability problems before you publish.**

![ClipCheck terminal demo: one overlap error and two readability warnings in the sample SRT](demo.gif)

```sh
python clipcheck.py short.srt
```

Try the included sample, then replace `short.srt` with your own UTF-8 subtitle file. ClipCheck runs offline, does not change the input, and needs only Python 3.10+.

### What it catches

- ⏱️ **Timing:** overlapping, out-of-order, or invalid cues.
- 👀 **Readability:** lines that run long, cues that stay on screen too long, and text that goes by too fast.
- 📄 **Structure:** malformed timestamps or missing cue text, with line numbers for fixes.

### Make it yours

```sh
python clipcheck.py captions.srt --max-cps 18 --max-line 30 --json
python -m unittest -v
```

JSON reports use stable finding codes. Exit status: `0` clean, `1` findings, `2` invalid options or unreadable input. Limits are editing defaults, not YouTube rules. Text length is counted in Unicode code points, so check the final video for visual fit.

### En español

Pon tu archivo `.srt` en la carpeta y ejecuta el comando de arriba. Si usas Windows y `python` no funciona, prueba `py -3 clipcheck.py short.srt`. El resultado te dice en qué línea mirar y no modifica tus subtítulos.

[MIT License](LICENSE)
