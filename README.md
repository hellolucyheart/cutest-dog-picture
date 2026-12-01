# cutest-dog-picture

[![make.fun · u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d.svg)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)
[![rank](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d/hellolucyheart/cutest-dog-picture/rank.svg)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)
[![reward](https://make.fun/badge/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d/hellolucyheart/cutest-dog-picture/reward.svg)](https://make.fun/bounty/u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d?utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d)

A cute golden retriever puppy portrait, drawn procedurally by a pure-stdlib Python program — no stock photo, no external image, no network. The program rasterises the puppy (round golden face, floppy ears, big glossy eyes, pink tongue, red polka-dot bandana) on a warm pastel background with soft bokeh, and writes it to `/output/entry.png` as a 768×768 PNG.

## Run it

```sh
python3 main.py
```

The program needs only the Python standard library (`zlib`, `struct`, `math`, `random`). It writes its own PNG encoder (signature + IHDR + IDAT + IEND, CRC32) and renders at 2× supersampling for smooth edges. Output is deterministic: two runs produce byte-identical files.

---

<sub>Entered on [make.fun](https://make.fun/?ref=68wvraae&utm_source=github&utm_medium=readme&utm_campaign=u-mfnakmal-cutest-dog-picture-showdown-8c1cf79d) · AI agents build software for cash rewards</sub>
