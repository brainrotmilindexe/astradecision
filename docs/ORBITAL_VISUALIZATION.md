# Orbital visualization

Two drawing surfaces use the same geometry:

| Surface | Route | Component |
| --- | --- | --- |
| Single orbit, on an object profile | `/catalog/:spkid` | `components/OrbitPlot.tsx` |
| Multi-orbit comparison | `/orbits` | `pages/Orbits.tsx` |

## Geometry

For semi-major axis `a`, eccentricity `e` and true anomaly `ν`:

```
r(ν) = a (1 − e²) / (1 + e cos ν)
x    = r cos ν
y    = r sin ν · cos i
```

- The Sun is at the focus, at the origin.
- Perihelion lies along `+x`.
- The `cos i` factor foreshortens the orbital plane so inclination is visible. It is a
  display transform only.
- Earth's orbit is drawn as a 1 AU circle for scale.
- The scale is chosen so that the largest aphelion in the view fits, with room for labels.

Both surfaces state the epoch, the elements used and the fact that the drawing is
static.

## What the drawing is not

- Not a propagation: no positions are integrated forward in time.
- Not an ephemeris: no object is placed at a date.
- Not a sky projection: the view is heliocentric and face-on, not what an observer
  would see.
- Not a collision or close-approach statement: two curves crossing on screen carries no
  physical meaning, because the third dimension and the position along each orbit are
  not shown.

These limits appear as captions under both plots, not only in this document.

## Controls (multi-orbit view)

| Control | Effect |
| --- | --- |
| Search and add | Adds a catalogue object by designation, name or SPK-ID |
| Clear all | Removes every orbit |
| Hide/Show Earth | Toggles the reference circle |
| Hide/Show apsides | Marks perihelion and aphelion of every drawn orbit |
| Hide/Show labels | Toggles designation labels |
| Reset view | Restores the default toggles |

Removing an object is possible from the legend chip or by clearing all.

## Data requirements

The view uses the catalogue record only: `a_au`, `e`, `i_deg`, `q_au`, `ad_au` and
`period_years`. No extra request is made per orbit. Objects with incomplete or
non-elliptical elements are not drawn, and the counter in the panel header shows how
many orbits are actually plotted.

## Why no animation

Animating an orbit means placing an object at a time. That requires a state vector and
a propagator, and it would carry an accuracy claim the data cannot support at this
level. A static element drawing is the honest representation of what is stored.
