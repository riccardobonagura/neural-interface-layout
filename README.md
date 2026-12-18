# Neural interface assembly

Open [sections/index.html](sections/index.html) offline for the [cross section](sections/cross_section.png), [XY placement](sections/xy_placement.png) and [30 conductor planes](sections/routing.png).

## Components

- 16 recording channels, 10 GΩ bias resistors, one 16:1 multiplexer and a shared ADC.
- 25 LEDs, 14 × 4.7 µF reservoirs modeled at 0.4 µF each, and four 100 nF capacitors.
- 13.56 MHz receiver with eight turns, 5.6 mm diameter, 35 µm copper and 1,500/750 pF tuning.

[Component specifications](design/components.csv) · [Placements](design/placements.csv)

## Layout

**5.80 × 5.80 × 0.8175 mm** electrical, **6.40 × 6.40 × 1.6425 mm** enclosed. The carrier holds power and the 2.25 mm square Yang die. The interposer carries the bias resistors below and recording die above. Fit assumes 50 µm dies, height-selected parts and fitted supports.

Open [assembly.gds](design/assembly.gds) in KLayout with the [layer key](design/gds_layers.csv). [host.gds](design/host.gds) shows the recording die floorplan.

## Power test

Run from the extracted folder with Python 3.11+. Only simulation needs [ngspice](https://ngspice.sourceforge.io/download.html) on PATH. Tested with version 47.

```sh
python review.py
python -m pip install -r requirements.txt
python geometry.py
python simulate.py --all
python render.py
```

The first command checks saved data without dependencies. Omit `--all` for nominal simulation. Rebuilt GDS and fresh results go to `out/`. Rendering refreshes `sections/`.

At 15 mm alignment and 3.5/1.1 A RMS, **296.270 mW available** covered **251.604 mW peak demand** with 6.925 mW above the 15% reserve target. All 60 pulses passed at 10 ms, 20 Hz and 10 µs handoff. Minimums were 3.722 V and 2.547 mA per LED. A 100 µs handoff triggered cutoff at 11.91 µs. [All eight cases](results/trains.csv).

Fabrication and simultaneous RF-powered recording remain unverified.
