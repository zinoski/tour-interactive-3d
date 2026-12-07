# Post-traitement "photo" du rendu Blender — 3D DOUR
# python post.py rendu_pro.png rendu_final  -> rendu_final.png + rendu_final.jpg (1080x1920)
import sys
import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1], sys.argv[2]
W, H = 1080, 1920
img = Image.open(src).convert("RGB")
rng = np.random.default_rng(3)

# 1) halo doux autour des hautes lumières (avant réduction, comme un objectif)
a = np.asarray(img).astype(np.float32) / 255
lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
hi = np.clip((lum - 0.78) / 0.22, 0, 1)[..., None] * a
bloom = np.asarray(Image.fromarray((hi * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=img.width / 90))).astype(np.float32) / 255
a = 1 - (1 - a) * (1 - bloom * 0.35)          # mélange "screen"

# 2) réduction à la taille finale (gain de netteté façon appareil photo)
img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
a = np.asarray(img).astype(np.float32) / 255

# 3) courbe de contraste douce + légère chaleur dans les hautes lumières
s_curve = a * a * (3 - 2 * a)
a = a * 0.72 + s_curve * 0.28
a[..., 0] *= 1.015; a[..., 2] *= 0.985

# 4) vignettage léger
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
a *= (1 - 0.16 * np.clip(r - 0.55, 0, 1) ** 1.6)[..., None]

# 5) grain photo (luminance)
a += rng.normal(0, 0.010, (H, W, 1)).astype(np.float32)

img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
img = img.filter(ImageFilter.UnsharpMask(radius=1.1, percent=55, threshold=2))
img.save(out + ".png"); img.save(out + ".jpg", quality=93)
print("ok", out)
