#!/usr/bin/env python3
"""cellenONE field file (.fld) + slide scan -> spot positions (.txt) and flexImaging regions (.mis).
Needs: numpy, opencv-python."""
import argparse, csv, itertools, math, os, re, sys
import cv2
import numpy as np

def read_fld(path):
    t = open(path, encoding="latin-1").read().replace("\r", "")
    def pair(label):
        m = re.search(label + r":\s*\n\s*X = (\d+)\s*\n\s*Y = (\d+)", t)
        if not m: sys.exit(f"'{label}' not found in {path}")
        return int(m[1]), int(m[2])
    nx, ny = pair("Pattern Size")
    px, py = pair("Dot Pitch")
    left = int(re.search(r"Left:\s*(\d+)", t)[1])
    up = int(re.search(r"Up:\s*(\d+)", t)[1])
    spots = [(int(r), int(c), w, int(n)) for r, c, w, n in
             re.findall(r"^(\d+)/(\d+)\t(\w+),\s*(\d+),", t, re.M)]
    if len(spots) != nx * ny: sys.exit(f"{len(spots)} spots listed, {nx*ny} expected")
    return nx, ny, px, py, left, up, spots

def click_ends(img, ny):
    pts, s = [], min(1.0, 1800 / img.shape[1])
    small = cv2.resize(img, None, fx=s, fy=s)
    def on(ev, x, y, *_):
        if ev == cv2.EVENT_LBUTTONDOWN and len(pts) < 2 * ny:
            pts.append((x / s, y / s)); cv2.drawMarker(small, (x, y), (0, 255, 255), 0, 15)
    title = "Click FIRST then LAST spot of each row, top to bottom - then Enter"
    cv2.namedWindow(title); cv2.setMouseCallback(title, on)
    while True:
        cv2.imshow(title, small)
        if cv2.waitKey(30) in (13, 10) and len(pts) == 2 * ny: break
    cv2.destroyAllWindows()
    return pts

def blobs(gray):
    k = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
    top = cv2.morphologyEx(cv2.GaussianBlur(gray, (3, 3), 0), cv2.MORPH_TOPHAT, k(31))
    bw = cv2.morphologyEx((top > 9).astype(np.uint8), cv2.MORPH_CLOSE, k(9))
    n, _, st, cen = cv2.connectedComponentsWithStats(bw)
    keep = [i for i in range(1, n) if 6 <= st[i, 4] <= 900
            and max(st[i, 2], st[i, 3]) <= 36]
    return cen[keep], st[keep, 4]

def track(cen, area, ends, nx, ny, radius):
    """Walk along each row: straight line between its two ends + local drift of the last spots."""
    res = {}
    for r in range(ny):
        a, b = np.array(ends[2*r]), np.array(ends[2*r+1])
        drift = [np.zeros(2)]
        for c in range(nx):
            line = a + (b - a) * c / (nx - 1)
            pred = line if c in (0, nx - 1) else line + np.median(drift[-3:], axis=0)
            d = np.linalg.norm(cen - pred, axis=1)
            i = int(np.argmin(d))
            found = d[i] <= radius
            new = cen[i] if found else pred
            if found: drift.append(new - line)
            res[(r + 1, c + 1)] = (new[0], new[1], int(found), int(area[i]) if found else 0)
    return res

def check_mis(path, scan, width, height, um_per_px):
    """flexImaging stores coordinates as image pixels times a whole factor (4, 8... seen).
    Return that factor, deduced from the teaching scale and the array pitch."""
    t = open(path, encoding="utf-8", errors="replace").read()
    used = re.search(r"<ImageFile>(.+?)</ImageFile>", t)
    if used and os.path.basename(scan).lower() != used[1].lower():
        sys.exit(f"--scan must be '{used[1]}', the copy flexImaging created next to the .mis "
                 "(it is rotated and rescaled: the original scan gives shifted regions)")
    pts = [tuple(map(float, re.split("[,;]", m))) for m in re.findall(r"<TeachPoint>(.*?)</TeachPoint>", t)]
    if len(pts) < 3: sys.exit("The .mis has fewer than 3 teach points: teach it in flexImaging first")
    taught = np.median([math.dist(p[2:], q[2:]) / math.dist(p[:2], q[:2])
                        for p, q in itertools.combinations(pts, 2)])
    ratio = um_per_px / taught
    factor = round(ratio)
    if factor < 1 or abs(ratio / factor - 1) > 0.10:
        sys.exit(f"Scale mismatch: the .mis says {taught:.2f} um/unit, --scan and the .fld say "
                 f"{um_per_px:.2f} um/px (ratio {ratio:.2f}). Is --scan the image of this .mis?")
    if any(p[0] >= width * factor or p[1] >= height * factor for p in pts):
        sys.exit("Teach points fall outside --scan: use the same image as in flexImaging")
    return factor

def write_mis(template, out, res, side, factor=1, raster=10):
    """Text splice: everything outside the <Area> blocks is kept byte for byte."""
    t = open(template, "rb").read().decode("utf-8")
    areas = list(re.finditer(r"[ \t]*<Area\b.*?</Area>[ \t]*\r?\n?", t, re.S))
    nl = "\r\n" if "\r\n" in t else "\n"
    if areas:
        model = areas[0].group(0)
    else:                                          # taught sequence without any region yet
        method = re.search(r"<Method>.*?</Method>", t)
        model = nl.join(['<Area Type="0" Name="01" Enabled="0" ShowSpectra="0" SpectrumColor="#993333">',
                         f"<Raster>{raster},{raster}</Raster>", method.group(0) if method else "",
                         "<Point>0,0</Point>", "<Point>0,0</Point>", "</Area>", ""])
    rect = len(re.findall(r"<Point>", model)) == 2
    body = re.sub(r"[ \t]*<Point>.*?</Point>\r?\n?", "", model)
    h, blocks = side / 2, []
    for (r, c), (x, y, *_) in sorted(res.items()):
        corners = [(x-h, y-h), (x+h, y+h)] if rect else [(x-h, y-h), (x+h, y-h), (x+h, y+h), (x-h, y+h)]
        points = "".join(f"<Point>{round(px*factor)},{round(py*factor)}</Point>{nl}" for px, py in corners)
        block = re.sub(r'\bName="[^"]*"', f'Name="R{r:02d}C{c:02d}"', body, count=1)
        blocks.append(block.replace("</Area>", points + "</Area>"))
    if areas:
        rest = "".join(t[i.end():j.start()] for i, j in zip(areas, areas[1:]))
        new = t[:areas[0].start()] + "".join(blocks) + rest + t[areas[-1].end():]
    else:
        end = t.rindex("</ImagingSequence>")
        new = t[:end] + "".join(blocks) + t[end:]
    open(out, "wb").write(new.encode("utf-8"))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fld", required=True)
    p.add_argument("--scan", required=True)
    p.add_argument("--out", default="positions")
    p.add_argument("--ends", help="x,y;x,y;... first and last spot of each row, top to bottom. Omit to click.")
    p.add_argument("--mis", help=".mis saved by flexImaging (same scan, taught; a drawn region is used as model)")
    p.add_argument("--only-seen", action="store_true",
                   help="write to the .mis only the spots found on the scan (green squares)")
    p.add_argument("--raster", type=int, default=10, help="raster in um, if the .mis has no region")
    p.add_argument("--region-um", type=float, default=500, help="side of each square region")
    a = p.parse_args()
    nx, ny, pitch_x, pitch_y, left, up, spots = read_fld(a.fld)
    img = cv2.imread(a.scan)
    if img is None: sys.exit("Cannot read scan")
    ends = ([tuple(map(float, c.split(","))) for c in a.ends.split(";")]
            if a.ends else click_ends(img, ny))
    if len(ends) != 2 * ny: sys.exit(f"--ends needs {2*ny} points")
    with open(a.out + "_ends.txt", "w") as f:       # reuse with --ends to reproduce a run
        f.write(";".join(f"{round(x)},{round(y)}" for x, y in ends) + "\n")
    ppx = np.linalg.norm(np.subtract(ends[1], ends[0])) / ((nx - 1) * pitch_x)  # px per um
    factor = check_mis(a.mis, a.scan, img.shape[1], img.shape[0], 1 / ppx) if a.mis else 1
    # detection filters are tuned for 1200 dpi: detect at that scale, report in full-resolution pixels
    zoom = min(1.0, 0.047 / ppx)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if zoom < 1: gray = cv2.resize(gray, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_AREA)
    cen, area = blobs(gray)
    res = track(cen / zoom, area, ends, nx, ny, radius=0.33 * pitch_x * ppx)
    info = {(r, c): (w, n) for r, c, w, n in spots}

    with open(a.out + ".txt", "w") as f:           # index,x,y in scan pixels
        for k, (key, v) in enumerate(sorted(res.items()), 1):
            f.write(f"{k},{round(v[0])},{round(v[1])}\n")
    with open(a.out + "_details.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("index name row col x_px y_px seen_on_scan area_px x_cellenone_um y_cellenone_um source_well drops".split())
        for k, ((r, c), (x, y, ok, ar)) in enumerate(sorted(res.items()), 1):
            w.writerow([k, f"R{r:02d}C{c:02d}", r, c, round(x), round(y), ok, ar,
                        left + (c-1)*pitch_x, up + (r-1)*pitch_y, *info[(r, c)]])
    side = a.region_um * ppx
    k = max(1, round(1 / zoom))                      # line width and labels follow the resolution
    for (r, c), (x, y, ok, _) in res.items():
        col = (0, 255, 0) if ok else (0, 140, 255)
        cv2.rectangle(img, (round(x-side/2), round(y-side/2)), (round(x+side/2), round(y+side/2)), col, k)
        if c == 1 or c % 10 == 0:
            cv2.putText(img, f"{r}/{c}", (round(x)-14*k, round(y)-13*k), 0, 0.35*k, (0, 255, 255), k)
    view = min(1.0, 3600 / img.shape[1])
    cv2.imwrite(a.out + "_check.png", cv2.resize(img, None, fx=view, fy=view, interpolation=cv2.INTER_AREA))
    if a.mis:
        keep = {key: v for key, v in res.items() if v[2] or not a.only_seen}
        write_mis(a.mis, a.out + ".mis", keep, side, factor, a.raster)
        print(f"{len(keep)} regions written to {a.out}.mis (flexImaging factor x{factor})")
    n = sum(v[2] for v in res.values())
    print(f"{n}/{len(res)} spots seen, {len(res)-n} interpolated; scale {ppx*1000:.1f} px/mm")

if __name__ == "__main__":
    main()
