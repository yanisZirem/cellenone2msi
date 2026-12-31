# cellenone2msi

Targeted MALDI acquisition of cells dispensed on a slide: turn a **cellenONE field file (`.fld`)** and a **scan of the slide** into spot positions and **flexImaging acquisition regions** for a Bruker timsTOF fleX.

> This tool was used in a study currently under revision at *Analytical Chemistry*.

## Why

The dispenser already knows the layout of the array. Instead of searching the whole slide for cells, the tool uses that layout and only refines each position on the scan.

```
cellenONE .fld ──────────────┐
slide image ─────────────────┼─> cellenone2msi ──> positions (.txt, .csv)
flexImaging .mis (taught) ───┘                     control image (.png)
                                                   one region per spot (.mis)
```

## Install

Python 3.8 or later.

```bash
git clone https://github.com/yanisZirem/cellenone2msi.git
cd cellenone2msi
pip install -r requirements.txt
```

## Quick start with the example data

No flexImaging needed. This produces the files shown in `example_output/`.

```bash
python cellenone2msi.py --fld data_test/1MicroscopicSlide_50X_6Y_Boarders.fld --scan data_test/a172nch82lipidopok0000.jpg --ends "1002,729;3072,682;998,774;3073,776;1001,842;3080,809;1007,899;3080,868;1006,958;3080,925;1006,1014;3081,982" --out example_output/positions
```

## Acquisition workflow

### 1. Prepare the slide

Draw fiducial marks on the slide, dispense, then scan it.

### 2. Prepare the sequence in flexImaging

1. Create a sequence with the scan.
2. Teach the fiducials.
3. Optionally draw **one** region with the method and raster you want: it is used as the model for all others. Without it, the sequence method and `--raster` are used.
4. Save the `.mis`.

### 3. Run

> **Important:** `--scan` must be the image named in the `<ImageFile>` field of the `.mis`: the copy flexImaging creates next to it (for example `slide0002.jpg`). It is rotated and rescaled to match the teaching, so the original scan gives shifted regions. The tool refuses any other file name.

```bash
python cellenone2msi.py --fld slide.fld --scan slide0002.jpg --mis sequence.mis --only-seen --out run1
```

A window opens: click the **first and last spot of each row**, top to bottom, then press Enter. The clicked points are saved to `run1_ends.txt`; pass them back with `--ends` to reproduce the run.

The flexImaging copy can be very large (28192 x 10592 pixels for our slide): loading takes longer and needs several GB of memory.

| Option | Meaning | Default |
|---|---|---|
| `--fld` | cellenONE field file | required |
| `--scan` | slide image | required |
| `--out` | output prefix | `positions` |
| `--mis` | taught flexImaging sequence | none (no `.mis` written) |
| `--only-seen` | write only the spots found on the scan to the `.mis` | all spots |
| `--region-um` | side of each square region, in µm | 500 |
| `--raster` | raster in µm when the `.mis` has no region | 10 |
| `--ends` | row end points in image pixels | click |

### 4. Check before acquiring

Open `run1_check.png`. **Green**: a deposit was found on the scan. **Orange**: the position was estimated from the row ends and neighbouring spots. Then open `run1.mis` in flexImaging (keep it next to the original `.mis` and its image), check the regions and the estimated time, and fire test shots on a few spots.

Acquisition size grows quickly: 276 regions of 500 µm at a 10 µm raster are about 690,000 positions. Reduce `--region-um` if your deposits fit in a smaller square.

## Outputs

| File | Content |
|---|---|
| `<out>.txt` | `index,x,y` in image pixels, row by row |
| `<out>_details.csv` | spot name, row, column, pixel position, found on scan, programmed cellenONE position (µm), source well, value listed after the well |
| `<out>_check.png` | image with all regions drawn |
| `<out>_ends.txt` | row end points used |
| `<out>.mis` | flexImaging sequence with one region per spot, named `R01C01`... (only with `--mis`; existing regions are replaced) |

## How it works

1. Read the array size, dot pitch, start point and spot list from the `.fld`.
2. Estimate the image scale from the first row and the programmed pitch.
3. Find candidate deposits with a white top-hat filter and connected components.
4. Walk along each row, matching each expected position to the nearest deposit and correcting for local drift.
5. Write one region per position into the `.mis`, using the coordinate scale deduced from the teach points.

## Limitations

- A deposit seen on the image is **not proof of a cell**, nor of a single cell. Confirm occupancy with the dispenser's isolation report or images.
- Some visible deposits can be missed; without `--only-seen`, all programmed positions are written.
- The `.fld` describes the programmed pattern, not what was actually dispensed.
- The image scale assumes rows close to evenly spaced along X.
- Dust or fibres close to an expected position can attract it: always inspect the control image.

## Test

```bash
python tests/test_synthetic.py
```

## Citation

See [CITATION.cff](CITATION.cff).

## License

[MIT](LICENSE)

Not affiliated with or endorsed by Cellenion or Bruker.
