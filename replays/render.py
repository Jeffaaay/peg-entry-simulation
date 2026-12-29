"""Make the three silent 1080p science replays from simulated poses."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from camera import Camera

HERE = Path(__file__).resolve().parent
MEDIA = HERE / "media"
FONT_DIR = Path("/usr/share/fonts/truetype/ubuntu")
FPS, FRAMES = 30, 465
W, H = 1920, 1080
BG, PANEL, RULE = "#09131f", "#112132", "#36485a"
TEXT, MUTED, FAINT = "#f3f6f9", "#b2c3d3", "#89a0b8"
GOLD, MINT, RED = "#ffc165", "#65e8c6", "#ff937e"
SCENES = {
    "alignment": ("Why can a peg look centered and miss?", 40, [
        ("p61", "Trial 61", 0), ("p9", "Trial 9", 0)]),
    "timing": ("Same start, three release times", 90, [
        ("t0", "No wait", 0), ("t20", "Wait 20 ms", 20), ("t40", "Wait 40 ms", 40)]),
    "calibration": ("When the support gets stiffer", 90, [
        ("old", "Original fit   /   No wait", 0), ("refit", "Local refit   /   Wait 40 ms", 40)]),
}
# One shared clock for all columns, with more screen time near first contact.
def clock(frame, end):
    t = np.interp(frame, [0, 18, 81, 108, 132, 258, 365, FRAMES - 1],
                  [-100, -100, -20, -20, 0, 100, end, end])
    return round(t*2)/2


@lru_cache(None)
def font(size, weight, mono):
    if mono:
        f = ImageFont.truetype(str(FONT_DIR / "UbuntuSansMono[wght].ttf"), size)
        f.set_variation_by_axes([min(700, weight)])
    else:
        f = ImageFont.truetype(str(FONT_DIR / "UbuntuSans[wdth,wght].ttf"), size)
        f.set_variation_by_axes([100, weight])
    return f


def label(draw, x, y, value, size, fill=TEXT, weight=500, mono=False, anchor="lm"):
    draw.text((x, y), value, fill=fill, font=font(size, weight, mono), anchor=anchor)


def caption(name, f):
    cue = 0 if f < 72 else 1 if f < 145 else 2 if f < 260 else 3 if f < 365 else 4
    return {
        "alignment": [
            "A 4 mm square peg has 1 mm of clearance on each side when centered.",
            "At −20 ms, both measured centers are within 0.40 mm of the target on each axis.",
            "Both descend at t = 0. Trial 9 drifts beyond the opening before contact.",
            "Watch the depth traces. The dashed line marks the 3.5 mm threshold.",
            "Trial 61 clears the rim. Trial 9 stops at the surface despite its near-center reading."],
        "timing": [
            "Three copies of the same moving peg start above a 6 mm square opening.",
            "The peg moves sideways while it hovers. Only the descent time will change.",
            "The tip takes about 50 ms to reach the rim after each descent begins.",
            "Check depth at 230, 240 and 250 ms after each descent starts.",
            "Only the 20 ms wait passes here. With a 40 ms wait, the peg catches a different edge."],
        "calibration": [
            "The support changed from 40 to 90 N/m. Both runs use the stiffer support.",
            "One predictor keeps the old fit. The other learns from 20 local hover trials.",
            "Both see the same readings. The local fit chooses to wait 40 ms.",
            "The immediate descent hits the rim. Waiting lets this peg enter the opening.",
            "On 4,000 paired starts, the old fit passed 34.35%. The mean over 100 local refits was 60.39%."],
    }[name][cue]


def top_view(row, observed=None):
    """True x-y footprint. An optional cross marks the delayed noisy observation."""
    s, n, mm = 3, 144, 15
    half = n*s/2
    def pt(x, y):
        return round(half+x*s*mm), round(half-y*s*mm)
    def box(x, y, r):
        return (*pt(x-r, y+r), *pt(x+r, y-r))
    pic = Image.new("RGB", (n*s, n*s), PANEL)
    d = ImageDraw.Draw(pic)
    x, y = row[1:3]
    d.rectangle(box(0, 0, 3), fill=BG, outline="#d1e1eb", width=2*s)
    # Coral indicates the projected part of the peg outside the aperture.
    d.rectangle(box(x, y, 2), fill="#be6452")
    l, t, r, b = box(x, y, 2)
    l0, t0, r0, b0 = box(0, 0, 3)
    d.rectangle((max(l, l0), max(t, t0), min(r, r0), min(b, b0)), fill="#8f6a38")
    d.rectangle(box(x, y, 2), outline=GOLD, width=2*s)
    d.rectangle(box(0, 0, 3), outline="#dae5ee", width=2*s)
    d.ellipse(box(x, y, .16), fill=GOLD)
    if observed is not None:
        a, b = observed
        d.line([pt(a-.48, b), pt(a+.48, b)], fill=MINT, width=3*s)
        d.line([pt(a, b-.48), pt(a, b+.48)], fill=MINT, width=3*s)
    return pic.resize((n, n), Image.Resampling.LANCZOS)


def chart(canvas, x, width, track, index, end, observed):
    row, done = track[index], index == len(track)-1
    score = min(track[-41::20, 3])
    accent = (MINT if score >= 3.5 else RED) if done else GOLD
    d = ImageDraw.Draw(canvas)
    canvas.paste(top_view(row, observed), (x+10, 781))
    label(d, x+82, 768, "TOP VIEW", 19, MUTED, 650, True, "mm")
    d.line((x+165, 759, x+165, 912), RULE, 2)
    left, right = x+188, x+width-24
    label(d, left, 772, "MIN OF 3" if done else "DEPTH", 21, MUTED, 600, True)
    val = score if done else row[3]
    label(d, right, 771, f"{val:.2f} mm", 31, accent, 650, True, "rm")
    start = left+45
    def y(dep):
        return round(887 - 13*dep)
    def horiz(t):
        return round(start + (right-start)*(t+100)/(end+100))
    for dep in (0., 3.5):
        yp = y(dep)
        label(d, left+32, yp, f"{dep:g}", 19, MUTED, 500, True, "rm")
        if dep == 0:
            d.line((start, yp, right, yp), RULE, 2)
        else:
            for a in range(start, right-2, 15):
                d.line((a, yp, min(right, a+8), yp), FAINT, 2)
    path = [(horiz(t), y(z)) for t, _, _, z in track[:index+1:2]]
    xp, yp = horiz(row[0]), y(row[3])
    path.append((xp, yp))
    d.line(path, accent, 4, joint="curve")
    d.ellipse((xp-5, yp-5, xp+5, yp+5), fill=accent)
    for t, _, _, z in track[-41::20]:
        if t <= row[0]:
            a, b = horiz(t), y(z)
            d.ellipse((a-4, b-4, a+4, b+4), fill=TEXT, outline=BG, width=1)


class Replay:
    def __init__(self, name, tracks):
        self.name, self.tracks = name, tracks
        self.title, self.stiffness, self.panels = SCENES[name]
        self.width = (1800 - 18*(len(self.panels)-1)) // len(self.panels)
        self.end = 250 + max(w for _, _, w in self.panels)
        self.camera = Camera(self.width, 510, 51)
        summary = json.loads((HERE.parent/"results"/"summary.json").read_text())
        self.obs = {f"p{r['id']}": r["obs"][8] for r in summary["examples"]}

    def frame(self, f):
        t = clock(f, self.end)
        canvas = Image.new("RGB", (W,H), BG)
        d = ImageDraw.Draw(canvas)
        number = list(SCENES).index(self.name)+1
        for k in range(3):
            x = 62 + 19*k
            d.polygon([(x,56),(x+8,34),(x+19,34),(x+11,56)], GOLD if k<number else RULE)
        label(d, 141, 45, f"PEG ENTRY   /   {number:02d} OF 03", 23, MUTED, 600, True)
        label(d, 1860, 45, f"MUJOCO SIMULATION    /    {self.stiffness} N/m SUPPORT", 23, MUTED, 600, True, "rm")
        label(d, 58, 104, self.title, 61, TEXT, 650)
        label(d, 1860, 106, f"t = {t:+.1f} ms".replace("-", "−"), 40, GOLD, 550, True, "rm")
        for j, (key, title, wait) in enumerate(self.panels):
            x, w = 60+j*(self.width+18), self.width
            data = self.tracks[key]
            i = min(round((t+100)*2), len(data)-1)
            row = data[i]
            done = i == len(data)-1
            passed = min(data[-41::20, 3]) >= 3.5
            d.rectangle((x,158,x+w-1,931), fill=PANEL)
            status = "HOVER" if t < 0 else "WAIT" if t < wait else "DESCENT"
            if t >= wait+51:
                status = "AT RIM" if row[3] < .06 else "ENTERING"
            if done:
                status = "PASS" if passed else "MISS"
                label(d, x+w-114, 193, f"END +{wait+250} ms", 20, MUTED, 550, True, "rm")
            color = (MINT if passed else RED) if done else (MUTED if t < wait else GOLD)
            label(d,x+23,193,title,34,TEXT,600)
            label(d,x+w-22,193,status,26,color,700,True,"rm")
            canvas.paste(self.camera.render(*row[1:4]), (x,227))
            obs = self.obs.get(key) if t >= -20 else None
            chart(canvas, x, w, data, i, self.end, obs)
        label(d, 60, 984, caption(self.name, f), 34, TEXT, 500)
        legend = "Coral marks the part of the peg outside the opening."
        if self.name == "alignment":
            legend = "The mint cross marks the last reading at −20 ms." if t >= -20 else "The sensor has a 20 ms delay."
        label(d, 61, 1037, legend, 23, MUTED)
        label(d, 1860, 1037, "Pass ≥ 3.5 mm at 230, 240 and 250 ms after descent begins.", 23, MUTED, 450, False, "rm")
        return canvas


def encode(name, tracks, posters_only=False):
    scene = Replay(name, tracks)
    try:
        poster = scene.frame(FRAMES-1).resize((1280, 720), Image.Resampling.LANCZOS)
        poster.save(MEDIA/f"{name}.png", optimize=True)
        if posters_only:
            return
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-s", f"{W}x{H}",
               "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
               "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-crf", "18",
               "-preset", "medium", "-movflags", "+faststart", str(MEDIA/f"{name}.mp4")]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            for frame in range(FRAMES):
                proc.stdin.write(scene.frame(frame).tobytes())
        if proc.returncode:
            raise RuntimeError(f"Encoding {name} failed")
        # Keep the embedded preview and the two click-through previews compact.
        width = 864 if name == "timing" else 800
        graph = (f"fps=8,scale={width}:-2:flags=lanczos,split[a][b];"
                 "[a]palettegen=stats_mode=full[p];"
                 "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(MEDIA/f"{name}.mp4"),
                        "-filter_complex", graph, "-loop", "0", str(MEDIA/f"{name}.gif")],
                       check=True)
    finally:
        scene.camera.close()


if __name__ == "__main__":
    from traces import build
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", choices=list(SCENES), help="Default renders all three")
    parser.add_argument("--posters", action="store_true", help="Skip video encoding")
    args = parser.parse_args()
    MEDIA.mkdir(exist_ok=True)
    tracks = build()
    for key in ([args.scene] if args.scene else SCENES):
        encode(key, tracks, args.posters)
