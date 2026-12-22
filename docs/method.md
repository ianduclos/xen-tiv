# The method behind xen-TIV

How the 31-EDO weights are derived, how the same method compares with the published weights at 12 tones, and what to keep in mind when reading the results. The sources are listed in the [README](../README.md).

## Deriving the weights

For two notes an interval *i* apart in *n* equal steps, the squared TIV consonance is

```
sum over k of  u_k cos²(π k i / n),    u_k = w_k² / Σ w²,    k = 1 … n/2
```

which is linear in the *u_k*. So, given a target consonance for every interval, finding the weights is a non-negative least-squares problem.

The targets come from roughness:

1. Each note is a harmonic tone: 12 partials, partial *k* with amplitude 1/*k*.
2. The roughness of two such tones, the lower on middle C (261.63 Hz), is computed with Sethares’ version of the Plomp and Levelt curve, for each interval and its inversion, and the two are averaged.
3. A straight line turns roughness into squared consonance: 1 for no roughness, 0.3 for the roughest interval (a *spread* of 0.7).

The partials, their fall-off, the spread, the reference pitch and the step count are assumptions. Each is an option of `check-weights`; see `xen-tiv check-weights --help`. `--csv FILE` writes the numbers unrounded.

## How it compares at 12 tones

As a check, the same method was applied to 12 tones and compared with the published weights for symbolic input, {2, 11, 17, 16, 19, 7}. Printed by `xen-tiv check-weights` with the default assumptions:

```
12-EDO weights, unit length
   k   derived  Bernardes
   1     0.000      0.061
   2     0.434      0.335
   3     0.445      0.517
   4     0.459      0.487
   5     0.561      0.578
   6     0.295      0.213
  correlation of the two sets of weights: 0.933

12-EDO two-note consonance (target: what the roughness asks for; ratings: Huron 1994)
       target  derived  Bernardes  ratings
  m2    0.548    0.561      0.550   -1.428
  M2    0.655    0.651      0.621   -0.582
  m3    0.709    0.684      0.735    0.594
  M3    0.727    0.681      0.696    0.386
  P4    0.820    0.766      0.768    1.240
  TT    0.730    0.698      0.628   -0.453
  correlation with the ratings: derived 0.890, Bernardes 0.995
  derived against target, typical miss: 0.034
```

The ratings are the composite of three listening studies that the published weights were fitted to (Huron 1994, as given in Table 3 of the 2016 paper).

Where the derived weights disagree:

- **The tritone comes out slightly more consonant than both thirds** (0.698 against 0.684 and 0.681). Listeners, and the published weights, rate the tritone clearly less consonant than the thirds. The cause is the roughness target, which already ranks it there, not the fit.
- **The two thirds are nearly equal.** The published weights put the minor third above the major, as the ratings do.
- **The first weight is exactly 0.** The fit would make it negative if it could.
- **The fit does not reach its targets.** It pulls the intervals together: the most consonant come out too low, the roughest too high.

A correlation over six numbers is weak evidence. It also moves with the assumptions: between 0.84 and 0.96 for the weights in two variations (`--reference 130.8` and `--spread 0.9`, each on its own). Both together bring it down to 0.78. The defaults were not chosen to raise it.

## At 31 steps

The typical miss is 0.043, with the same pull to the middle. Of the 145 three-note chords, 8:9:12 comes first (0.633), with the major and minor triads just behind (0.632 each; the TIV always scores mirror images alike). The harmonic seventh 4:5:6:7, listed in its closest position as 5:6:7:8, is 16th of 1015 four-note chords.

## Reading the results

- **Consonance here means the TIV score.** Its square is an average over all pairs of notes, so it says nothing about whether the whole chord matches one harmonic series.
- **Ratios** come from matching a chord to one harmonic series within 12 cents, with the odd members 1, 3, 5, 7, 9, 11, 15, 21, 25 and 27: an 11-limit, with no prime above 11. They have no say in which chords are chosen. 82 of the 145 three-note chords find a match; just intonation leaves the others in 31-EDO.
- **Just intonation** gives each chord its own exact ratios, placed so that its notes average zero cents from 31-EDO. The same chord always sounds the same.
- **Two ranges steer everything**: consonance, and the TIV distance between neighbouring chords.
- **Near in the TIV is not always near for the voices.** Close chords share notes, but in 31-EDO the note that does change may still be 6 or 7 steps away. A small cost for movement steers progressions away from such changes.
- **Voice leading** tries every way of giving the new notes to the voices, which includes every inversion, and takes the one whose biggest jump is smallest.
- **A progression is a loop**: its last chord leads back to the first, in the first one’s own voicing where it can. At most 60 chord shapes are tried, taken evenly from the consonance range, and repeated chords are avoided.
- **A chosen mode** keeps every chord inside it. In a mode with few consonant chords, the consonance range extends lower to include more.
- **The seven-note mode** around a chord is chosen by roughness, weighted by the ear’s sensitivity (the A curve). The roughness behind the weights is not. The difference is left over from the larger tool xen-TIV was reduced from, and was not a deliberate choice.
- **The bass is optional and off at first.** It is the implied fundamental: the note the chord’s ratios are overtones of. For a minor triad, 10:12:15, that is a major third below the root. For a chord without ratios, the lowest voice is doubled instead. When the bass is on, it counts as one of the notes the chord is centred on.

## More open questions

- The published weights were also chosen to keep a known order of triads. What would the equivalent be in 31?
- `check-weights --steps N` derives weights for other step counts. Which are worth comparing?
