"""Make a texture pack of the player's own game, upscaled with a model of their choice (docs/MODS.md,
"Texture packs"): reads the textures from the installed game, enlarges them on the graphics card (or,
slowly, the CPU), compresses them to BC7 with mip levels and writes them under the names ss-delta's
texture import ([display] custom_textures) looks for.

usage:
  python -I tools/hd-textures.py SOURCE OUT --model MODEL.pth [options]

  SOURCE        the Vita file system with the game installed (ss-delta.ini's vita_fs), as
                tools/texture-hashes.py takes it; that script reads the archives and names the textures
  OUT           the pack's folder: ss-delta/textures/import/<title ID>/ to use it at once
  --model       an upscaling model file spandrel can load (ESRGAN and others: .pth, .safetensors);
                RealESRGAN_x4plus.pth, for example. Models have licences of their own
  --export DIR  only the textures in this export ([debug] export_textures:
                ss-delta/textures/export/<title ID>/), each under the one name the game used there.
                Without it, every texture is written under both of its names (gamma off and on), as the
                archives don't say which one the game looks for: twice the space
  --include R, --exclude R
                regular expressions on the archive path. Fonts, menus and the HUD are left out by
                default (--exclude '' takes them too: button prompts and text then come from the pack)
  --max-side N  the longest side of a result (default 2048)
  --detail X    how much of the original's fine grain is added back (default 0.6; 0: none). Models
                clean stone and cloth as if their grain were noise
  --device D    cuda (NVIDIA, and AMD with ROCm), mps (Apple), cpu; default: the first there is
  --tile N      textures larger than this are enlarged in pieces (default 512; halved when the
                graphics card runs out of memory)
  --jobs N      processes that compress (default: half of the processor's threads, at most 8)
  --limit N     stop after N textures, to try the settings
  --dry-run     count the textures and the space they take, and stop

Textures already in OUT are skipped, so a stopped run goes on where it was; delete them to make them
again with other settings. Needs: pip install torch spandrel etcpak pillow numpy xxhash (torch as
pytorch.org says for the graphics card). What it writes is made from the player's game and stays on
their machine (docs/decisions.md, D2).
"""
import argparse
import collections
import concurrent.futures
import multiprocessing
import os
import re
import struct
import subprocess
import sys
import tempfile
import time

try:
    import etcpak
    import numpy as np
    from PIL import Image, ImageFilter
except ImportError as e:
    sys.exit(f'hd-textures.py needs {e.name}: pip install torch spandrel etcpak pillow numpy xxhash')

HERE = os.path.dirname(os.path.abspath(__file__))
# fonts, menus, HUD, logos: sharp already, and a pack's copy would win over the prompts ss-delta draws
EXCLUDE = (r'/font/|/texture/(menu|com_|game_|up_|np_|loading|vitawarning|company_logo|voice_icon|ui_)')
BC7_UNORM, BC7_UNORM_SRGB = 98, 99


# --- a DDS: BC7 with every mip level ---

def dds_header(w, h, levels):
    """The header up to its DXGI format, which differs between the two names of a texture."""
    flags = 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000  # caps, sides, pixel format, mip count, linear size
    size = (w + 3) // 4 * ((h + 3) // 4) * 16
    return b'DDS ' + struct.pack('<7I', 124, flags, h, w, size, 0, levels) + b'\0' * 44 + \
        struct.pack('<II4s5I', 32, 0x4, b'DX10', 0, 0, 0, 0, 0) + \
        struct.pack('<5I', 0x1000 | 0x400000 | 0x8, 0, 0, 0, 0)


def compress(rgba, w, h, names, out):
    """Worker: RGBA8 bytes -> OUT/<name>.dds for each (name, DXGI format)."""
    image = Image.frombytes('RGBA', (w, h), rgba)
    opaque = image.getextrema()[3][0] == 255
    params = etcpak.BC7CompressBlockParams()
    params.init_linear_weights()  # by value: normal maps and masks aren't colours to look at
    levels, lw, lh = [], w, h
    while True:
        level = np.asarray(image)
        pad = ((0, -lh % 4), (0, -lw % 4), (0, 0))
        if pad[0][1] or pad[1][1]:
            level = np.pad(level, pad, mode='edge')
        levels.append(etcpak.compress_bc7(level.tobytes(), level.shape[1], level.shape[0], params))
        if lw == lh == 1:
            break
        lw, lh = max(lw // 2, 1), max(lh // 2, 1)
        if opaque:
            image = image.resize((lw, lh), Image.Resampling.BOX)
        else:  # by channel: resize() would weigh the colours by alpha, which here can be a mask
            image = Image.merge('RGBA', [c.resize((lw, lh), Image.Resampling.BOX) for c in image.split()])
    data = b''.join(levels)
    for name, dxgi in names:
        path = os.path.join(out, name + '.dds')
        with open(path + '.tmp', 'wb') as f:
            f.write(dds_header(w, h, len(levels)) + struct.pack('<5I', dxgi, 3, 0, 1, 0) + data)
        os.replace(path + '.tmp', path)
    return len(names) * (len(data) + 148)


# --- upscaling ---

class Upscaler:
    def __init__(self, model, device, tile):
        try:
            import torch
            from spandrel import ImageModelDescriptor, ModelLoader
        except ImportError as e:
            sys.exit(f'hd-textures.py needs {e.name}: pip install torch spandrel (torch: see pytorch.org)')
        self.torch, self.tile = torch, tile
        if not device:
            mps = getattr(torch.backends, 'mps', None)
            device = 'cuda' if torch.cuda.is_available() else 'mps' if mps and mps.is_available() else 'cpu'
        self.device = torch.device(device)
        self.model = ModelLoader(device=self.device).load_from_file(model)
        if not isinstance(self.model, ImageModelDescriptor) or self.model.input_channels != 3 \
                or self.model.scale < 2:
            sys.exit(f'{model} is not a model that enlarges a colour image')
        self.model.eval()
        self.half = self.device.type == 'cuda' and self.model.supports_half
        if self.half:
            self.model.half()
        self.scale = self.model.scale

    def pieces(self, x):
        """The model over x (1, 3, h, w), in tiles that overlap."""
        s, overlap = self.scale, 16
        h, w = x.shape[2:]
        if max(h, w) <= self.tile:
            return self.model(x)
        out = self.torch.zeros((1, 3, h * s, w * s), device=x.device, dtype=x.dtype)
        for y in range(0, h, self.tile):
            for x0 in range(0, w, self.tile):
                y1, x1 = min(y + self.tile, h), min(x0 + self.tile, w)
                ya, xa = max(y - overlap, 0), max(x0 - overlap, 0)
                part = self.model(x[:, :, ya:min(y1 + overlap, h), xa:min(x1 + overlap, w)])
                out[:, :, y * s:y1 * s, x0 * s:x1 * s] = \
                    part[:, :, (y - ya) * s:(y1 - ya) * s, (x0 - xa) * s:(x1 - xa) * s]
        return out

    def __call__(self, rgb):
        """float32 h x w x 3, 0..1 -> the same, `scale` times larger."""
        torch = self.torch
        while True:
            try:
                with torch.inference_mode():
                    x = torch.from_numpy(rgb).permute(2, 0, 1)[None].to(self.device)
                    out = self.pieces(x.half() if self.half else x)
                    return out[0].float().clamp(0, 1).permute(1, 2, 0).cpu().numpy()
            except torch.cuda.OutOfMemoryError:
                if self.tile <= 64:
                    raise
                self.tile //= 2
                print(f'out of graphics memory: tiles of {self.tile} from now on', flush=True)
            torch.cuda.empty_cache()  # after the except block, which holds the tensors


def tiles_itself(rgb):
    """The opposite edges match, as in a texture that repeats (floors, walls)."""
    across = np.abs(rgb[:, 0] - rgb[:, -1]).mean() + np.abs(rgb[0] - rgb[-1]).mean()
    inside = np.abs(rgb[:, 0] - rgb[:, 1]).mean() + np.abs(rgb[0] - rgb[1]).mean()
    return across < max(0.06, 2.5 * inside)


def is_normal_map(rgb):
    r, g, b = rgb.reshape(-1, 3).mean(0)
    return b > 0.7 and abs(r - 0.5) < 0.12 and abs(g - 0.5) < 0.12


def to8(a):
    return (a * 255 + 0.5).clip(0, 255).astype(np.uint8)


def target_side(w, h, scale, max_side):
    """How many times larger the result is: the model's scale, halved until it fits (1: left as it is)."""
    while scale > 1 and max(w, h) * scale > max_side:
        scale //= 2
    return scale


def upscale(up, image, scale, detail):
    """RGBA image -> RGBA8 array `scale` times larger."""
    rgba = np.asarray(image, dtype=np.float32) / 255
    rgb, alpha = rgba[..., :3], rgba[..., 3]
    h, w = alpha.shape
    size = (w * scale, h * scale)
    # a repeating texture gets its own opposite edges around it, so that it still meets itself
    pad = max(8, min(h, w) // 16) if min(h, w) >= 16 and tiles_itself(rgb) else 0
    around = ((pad, pad), (pad, pad), (0, 0))
    big = up(np.ascontiguousarray(np.pad(rgb, around, mode='wrap') if pad else rgb))
    if pad:
        big = big[pad * up.scale:-pad * up.scale, pad * up.scale:-pad * up.scale]
    if scale != up.scale:
        big = np.asarray(Image.fromarray(to8(big)).resize(size, Image.Resampling.LANCZOS), dtype=np.float32) / 255
    if is_normal_map(rgb):
        v = big * 2 - 1
        big = v / np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-4) * 0.5 + 0.5
    elif detail > 0:
        blur = np.asarray(Image.fromarray(to8(rgb)).filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255
        grain = np.stack([np.asarray(Image.fromarray((rgb - blur)[..., c]).resize(size, Image.Resampling.BICUBIC))
                          for c in range(3)], axis=2)
        big = big + detail * grain
    a = Image.fromarray(to8(alpha))
    a = np.asarray(a.resize(size, Image.Resampling.LANCZOS)) if alpha.min() < 1 else np.full(size[::-1], 255, np.uint8)
    return np.dstack([to8(big), a])


# --- what to make ---

def wanted(rows, a):
    """[(hash_gamma0, member, w, h, [(name, DXGI format)])] for index.tsv's rows, each texture once."""
    include, exclude = re.compile(a.include, re.I), re.compile(a.exclude, re.I) if a.exclude else None
    exported = None
    if a.export:
        exported = {os.path.splitext(n)[0].upper() for n in os.listdir(a.export)
                    if n.lower().endswith(('.png', '.dds'))}
    out, seen = [], set()
    for member, _index, _fmt, _type, size, h0, h1 in rows:
        # a member only a mod's archive has no name (#XXXXXXXX): it may be a font, so not by default
        if h0 in seen or not include.search(member) or exclude and (exclude.search(member) or member[0] == '#'):
            continue
        names = [(h0, BC7_UNORM), (h1, BC7_UNORM_SRGB)]
        if exported is not None:
            names = [n for n in names if n[0] in exported]
        if names:
            seen.add(h0)
            out.append((h0, member, *map(int, size.split('x')), names))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 usage='python -I tools/hd-textures.py SOURCE OUT --model MODEL.pth [options]')
    ap.add_argument('source')
    ap.add_argument('out')
    ap.add_argument('--model')
    ap.add_argument('--title')
    ap.add_argument('--no-mods', action='store_true')
    ap.add_argument('--export')
    ap.add_argument('--include', default='')
    ap.add_argument('--exclude', default=EXCLUDE)
    ap.add_argument('--max-side', type=int, default=2048)
    ap.add_argument('--detail', type=float, default=0.6)
    ap.add_argument('--device')
    ap.add_argument('--tile', type=int, default=512)
    ap.add_argument('--jobs', type=int, default=max(1, min(8, (os.cpu_count() or 2) // 2)))
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    if not a.model and not a.dry_run:
        ap.error('--model is needed (or --dry-run)')

    with tempfile.TemporaryDirectory(prefix='hd-textures-') as work:
        cmd = [sys.executable, '-I', os.path.join(HERE, 'texture-hashes.py'), a.source, '--out', work]
        cmd += ['--title', a.title] if a.title else []
        cmd += ['--no-mods'] if a.no_mods else []
        cmd += [] if a.dry_run else ['--extract']
        print('reading the game\'s textures ...', flush=True)
        if subprocess.run(cmd, stdout=subprocess.DEVNULL).returncode:
            sys.exit('tools/texture-hashes.py failed')
        with open(os.path.join(work, 'index.tsv'), encoding='utf-8') as f:
            rows = [line.rstrip('\n').split('\t') for line in f][1:]
        make(wanted(rows, a), work, a)


def make(todo, work, a):
    os.makedirs(a.out, exist_ok=True)
    skipped = collections.Counter()
    up = None if a.dry_run else Upscaler(a.model, a.device, a.tile)
    scale = up.scale if up else 4
    jobs, space = [], 0
    for h0, member, w, h, names in todo:
        s = target_side(w, h, scale, a.max_side)
        if s == 1:
            skipped[f'larger than --max-side {a.max_side} / 2 already'] += 1
            continue
        space += len(names) * (w * s * h * s * 4 // 3 + 148)
        names = [n for n in names if not os.path.isfile(os.path.join(a.out, n[0] + '.dds'))]
        if not names:
            skipped[f'in {a.out} already'] += 1
        elif not a.dry_run and not os.path.isfile(os.path.join(work, h0 + '.dds')):
            skipped['a format or layout texture-hashes.py --extract doesn\'t write'] += 1
        else:
            jobs.append((h0, member, s, names))
    jobs = jobs[:a.limit] if a.limit else jobs
    print(f'{len(todo)} textures, about {space / 1e9:.1f} GB in all; {len(jobs)} to make')
    for reason, n in skipped.items():
        print(f'  skipped {n}: {reason}')
    if a.dry_run or not jobs:
        return

    print(f'upscaling x{scale} on {up.device}, compressing in {a.jobs} processes', flush=True)
    start = shown = time.monotonic()
    done = failed = written = 0
    pending = {}

    def collect(some):
        nonlocal done, failed, written
        for future in some:
            member = pending.pop(future)
            try:
                written += future.result()
                done += 1
            except OSError as e:  # a full disk fails the rest too
                sys.exit(f'{member}: {e}')
            except Exception as e:  # one odd texture doesn't stop the rest
                failed += 1
                print(f'  failed: {member}: {e.__class__.__name__}: {e}', flush=True)

    # spawned, not forked: this process has threads and the graphics card open
    with concurrent.futures.ProcessPoolExecutor(a.jobs, multiprocessing.get_context('spawn')) as pool:
        for h0, member, s, names in jobs:
            try:
                with Image.open(os.path.join(work, h0 + '.dds')) as f:
                    image = f.convert('RGBA')
                big = upscale(up, image, s, a.detail)
            except (OSError, ValueError, RuntimeError) as e:
                failed += 1
                print(f'  failed: {member}: {e.__class__.__name__}: {e}', flush=True)
                continue
            pending[pool.submit(compress, big.tobytes(), big.shape[1], big.shape[0], names, a.out)] = member
            finished, _ = concurrent.futures.wait(
                pending, timeout=0 if len(pending) < 2 * a.jobs else None,
                return_when=concurrent.futures.FIRST_COMPLETED)
            collect(finished)
            now = time.monotonic()
            if now - shown > 10 and done:
                shown = now
                left = (now - start) / done * (len(jobs) - done)
                print(f'{done}/{len(jobs)}, {written / 1e9:.2f} GB, about {left / 60:.0f} min left', flush=True)
        collect(concurrent.futures.as_completed(list(pending)))
    print(f'{done} textures, {written / 1e9:.2f} GB in {a.out} ({time.monotonic() - start:.0f} s)'
          + (f'; {failed} failed' if failed else ''))


if __name__ == '__main__':
    main()
