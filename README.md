# cellenone2timstof

Targeted MALDI acquisition of cells dispensed on a slide: turn a **cellenONE field file (`.fld`)** and a **scan of the slide** into spot positions and **flexImaging acquisition regions** for a Bruker timsTOF fleX.

> **Status: prototype.** Spot positioning has been run on one slide (6 x 50 array). The `.mis` export has only been tested on a minimal synthetic file, not yet validated on the instrument.

## Why

The dispenser already knows the layout of the array. Instead of searching the whole slide for cells, the tool uses that layout and only refines each position on the scan.

```
cellenONE .fld ──┐
                 ├─> cellenone2timstof ──> positions (.txt, .csv)
slide scan ──────┘          │              control image (.png)
flexImaging .mis (taught) ──┘            > one region per spot (.mis)
```

## Install

Python 3.8 or later.

```bash
pip install -r requirements.txt
```

## Usage

### 1. Prepare the slide

Draw fiducial marks on the slide, dispense, then scan it. Use the **same image file** for this tool and for flexImaging.

### 2. Prepare the sequence in flexImaging

1. Create a sequence with the scan.
2. Teach the fiducials.
3. Draw **one** region with the acquisition method and raster you want. It is used as the model for all others.
4. Save the `.mis`.

### 3. Run

```bash
python cellenone2timstof.py --fld slide.fld --scan slide.jpg --mis sequence.mis --out run1
```

A window opens: click the **first and last spot of each row**, top to bottom, then press Enter. The clicked points are saved to `run1_ends.txt`; pass them back with `--ends "x,y;x,y;..."` to reproduce the run without clicking.

| Option | Meaning | Default |
|---|---|---|
| `--fld` | cellenONE field file | required |
| `--scan` | slide image | required |
| `--out` | output prefix | `positions` |
| `--mis` | taught flexImaging sequence with one model region | none (no `.mis` written) |
| `--region-um` | side of each square region, in µm | 500 |
| `--ends` | row end points in image pixels | click |

### 4. Check before acquiring

Open `run1_check.png`. **Green**: a deposit was found on the scan. **Orange**: the position was estimated from the row ends and neighbouring spots. Then open the new `.mis` in flexImaging and fire test shots on a few spots.

## Outputs

| File | Content |
|---|---|
| `<out>.txt` | `index,x,y` in scan pixels, row by row |
| `<out>_details.csv` | spot name, row, column, pixel position, found on scan, programmed cellenONE position (µm), source well, value listed after the well |
| `<out>_check.png` | scan with all regions drawn |
| `<out>_ends.txt` | row end points used |
| `<out>.mis` | flexImaging sequence with one region per spot, named `R01C01`... (only with `--mis`; existing regions are replaced) |

## How it works

1. Read the array size, dot pitch, start point and spot list from the `.fld`.
2. Estimate the image scale from the first row and the programmed pitch.
3. Find candidate deposits with a white top-hat filter and connected components.
4. Walk along each row, matching each expected position to the nearest deposit and correcting for local drift.
5. Copy the model region of the `.mis` around every position.

## Limitations

- A deposit seen on the scan is **not proof of a cell**, nor of a single cell. Confirm occupancy with the dispenser's isolation report or images.
- The `.fld` describes the programmed pattern, not what was actually dispensed.
- The image scale assumes rows close to evenly spaced along X.
- Dust or fibres close to an expected position can attract it: always inspect the control image.

## Test

```bash
python tests/test_synthetic.py
```

## Acknowledgements

The idea of targeting single cells from a slide image was explored by [SoloCell](https://github.com/mehtalabmusc/SoloCell) (Mehta Lab, MUSC). This project is an independent implementation and contains none of its code.

Not affiliated with or endorsed by Cellenion or Bruker.

## License

[MIT](LICENSE)
