# xen-TIV

xen-TIV adapts the Tonal Interval Vector (TIV) of [Bernardes et al. (2016)](https://doi.org/10.1080/09298215.2016.1182192) from 12 tones to 31 equal steps per octave (31-EDO). The TIV represents chords as points in a space: the further from the centre, the more consonant the chord, and the closer two chords are, the more related.

xen-TIV also offers optional retuning of each chord to just intonation where its ratios allow it, a voice-leading algorithm for writing chord progressions, and a search for the least rough seven-note mode around a chord.

It ranks chords by consonance, finds chords that are close to each other, and writes voice-led progressions that can be played, saved or sent to other programs.

**Try it in your browser: <https://ianduclos.github.io/xen-tiv/>**. Nothing to install.

<img src="docs/page.png" width="640" alt="The Progression tab: a loop of chords, its tension and its voices">

## Features

- Browse every 3-, 4- and 5-note chord in 31-EDO, ranked by consonance.
- Move from chord to chord, or generate a whole progression and redraw its tension curve.
- Stay inside a mode, such as Rast, Slendro or Orwell.
- Switch between 31-EDO and adaptive just intonation.
- Save progressions as WAV or JSON, import the JSON again, or send chords to Max or Pure Data over OSC.

The Help button explains every control.

## Run it

The [web version](https://ianduclos.github.io/xen-tiv/) is the whole program except OSC. Download it for OSC, to work offline, or to read and change the code. With [uv](https://docs.astral.sh/uv/):

```
git clone https://github.com/ianduclos/xen-tiv
cd xen-tiv
uv run xen-tiv serve            # then open http://127.0.0.1:57180/
```

With pip (Python 3.11 or later), run `pip install .`, then `xen-tiv serve`.

## OSC

While the downloaded page plays, it sends every chord to port 57187 on the same computer, one message per voice:

```
/xentiv/voice 1 261.63 1        voice 1 plays this pitch, in Hz
/xentiv/voice 1 261.63 0        voice 1 ends
/xentiv/off                     every voice ends
```

Voices 1 to 5 are the chord, from the lowest up. Voice 0 is the bass. One oscillator per voice is enough to follow it in Max or Pure Data.

Messages sent to port 57186 control the page. The Settings tab lists them all, with examples to copy. The page must be open, and clicked once, because browsers allow sound only after a click.

## Method

The TIV is a Fourier transform of a chord’s notes, with one weight per coefficient. For 12 tones, the weights were derived from listeners’ ratings of two-note intervals ([Huron, 1994](https://doi.org/10.2307/40285624)). No such ratings are known for 31, so xen-TIV fits the weights to a psychoacoustic model of roughness ([Sethares, 1993](https://doi.org/10.1121/1.408175)): how much the overtones of two notes beat against each other.

As a check, the same method was applied to 12 tones. The weights it gives correlate with the published ones at 0.93, or between 0.78 and 0.96 when the assumptions are varied. That is only six numbers, so it is weak evidence. The clearest difference is the tritone: the derived weights rate it as slightly more consonant than both thirds, while listeners rate it clearly less consonant than the thirds.

The full comparison is printed by `uv run xen-tiv check-weights`; `--help` lists the assumptions that can be changed. The derivation is explained in [docs/method.md](docs/method.md).

## Things worth knowing when reading results

- **Consonance here means the TIV score.** It asks whether a chord’s intervals are smooth, two at a time, so a chord and its mirror image, such as major and minor, always tie. It does not account for harmonicity or familiarity, which also shape consonance ([Harrison and Pearce, 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7032667/)).
- **One chord size at a time**, because the TIV scores larger chords lower.
- **Just intonation is adaptive.** Each chord takes its own exact ratios, so a note’s pitch depends on the chord it is in. Chords without ratios stay in 31-EDO.
- **Roughness is measured in both tunings**; TIV consonance, which ranks the chords, is scored in 31-EDO.
- **The maqam and gamelan modes** are 31-EDO’s nearest shapes, not a standard.

## Open questions

- No listeners’ ratings of two-note intervals in 31-EDO are known. Even a small set would allow fitting the weights as in 12 tones, and testing the roughness model used here instead.
- Would another roughness model, or one that includes harmonicity, place the tritone where listeners do?
- Should harmonicity be part of the measure, or stay separate from it? The TIV scores how smooth a chord’s intervals are, not whether the whole chord fits one harmonic series.
- The TIV gives a chord and its mirror image the same consonance. In 31 there are many more such pairs. Does that matter to listeners?

Ideas and corrections are welcome: [open an issue](https://github.com/ianduclos/xen-tiv/issues).

## Background

The project was inspired by a Pure Data patch shown by Gilberto Bernardes in a master’s course at the Faculdade de Engenharia da Universidade do Porto (FEUP), which combined chord consonance with voice leading to generate progressions. The idea was to select a range of chords, neither too consonant nor too dissonant, and connect them with smooth voice leading, so that the generated progressions were both interesting and coherent.

xen-TIV began as a compositional tool for applying this idea to microtonal harmony, from non-Western musical traditions to experiments with tuning and timbre. This version reduces the tool to its core so other musicians and researchers can use it and build on it.

xen-TIV is made by Ian Duclos.

## The code

Every file in `xen_tiv/` opens with a description of what it does. Good places to start:

- `tiv.py`: the TIV, consonance and distance
- `roughness.py` and `weights.py`: where the 31-EDO weights come from
- `voice_leading.py` and `progression.py`: how chords are connected
- `tunings.py` and `scales.py`: just intonation and the modes

Run the tests with `uv run pytest`.

## Sources

- G. Bernardes, D. Cocharro, M. Caetano, C. Guedes and M. E. P. Davies (2016). A multi-level tonal interval space for modelling pitch relatedness and musical consonance. *Journal of New Music Research* 45(4), 281–294. [doi:10.1080/09298215.2016.1182192](https://doi.org/10.1080/09298215.2016.1182192).
- A. Ramires, G. Bernardes, M. E. P. Davies and X. Serra (2020). TIV.lib: an open-source library for the tonal description of musical audio. *Proceedings of the 23rd International Conference on Digital Audio Effects (DAFx-20)*, Vienna. [arXiv:2008.11529](https://arxiv.org/abs/2008.11529), code at [aframires/TIVlib](https://github.com/aframires/TIVlib). xen-TIV is an independent implementation based on the 2016 paper.
- P. M. C. Harrison and M. T. Pearce (2020). Simultaneous consonance in music perception and composition. *Psychological Review* 127(2). [PMC7032667](https://pmc.ncbi.nlm.nih.gov/articles/PMC7032667/).
- D. Huron (1994). Interval-class content in equally tempered pitch-class sets: common scales exhibit optimum tonal consonance. *Music Perception* 11(3), 289–305. [doi:10.2307/40285624](https://doi.org/10.2307/40285624).
- R. Plomp and W. J. M. Levelt (1965). Tonal consonance and critical bandwidth. *Journal of the Acoustical Society of America* 38(4), 548–560. [doi:10.1121/1.1909741](https://doi.org/10.1121/1.1909741).
- W. A. Sethares (1993). Local consonance and the relationship between timbre and scale. *Journal of the Acoustical Society of America* 94(3), 1218–1228. [doi:10.1121/1.408175](https://doi.org/10.1121/1.408175).

## Licence

MIT, see [`LICENSE`](LICENSE). The piano recordings are Salamander Grand Piano by Alexander Holm, CC-BY 3.0: see `xen_tiv/page/piano/CREDITS.txt`. The colours are [Flexoki](https://github.com/kepano/flexoki) by Steph Ango (MIT).
