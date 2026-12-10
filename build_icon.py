# -*- coding: utf-8 -*-
"""
Extrai e processa o Logo Principal e o Ícone Oficial do App (Paleta Noite Âmbar / Alto Contraste AAA)
a partir da arte oficial do NeitanOtimizador.
Gera:
  - assets/neitan_icon.ico (multi-resolução 256, 128, 64, 48, 32, 16)
  - assets/neitan_app_icon.png (256x256 com cantos arredondados transparentes)
  - assets/neitan_logo.png (Logo Principal horizontal integrado ao fundo da sidebar #1B1B20)
  - assets/neitan_brand_sheet.jpg (Prancha oficial da identidade Noite Âmbar)
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# Rampa metálica Âmbar Dourado (Noite Âmbar AAA: #D97706 / #F59E0B / #FCD34D)
AMBER_RAMP = [
    (0.00, (18, 15, 13)),
    (0.14, (64, 32, 8)),
    (0.32, (145, 68, 9)),
    (0.54, (217, 119, 6)),     # #D97706
    (0.74, (245, 158, 11)),    # #F59E0B
    (0.90, (252, 211, 77)),    # #FCD34D
    (1.00, (254, 243, 199)),   # #FEF3C7
]

# Cor exata da sidebar (src/theme.py -> COLORS["bg_sidebar"] = "#1B1B20")
SIDEBAR_RGB = (27, 27, 32)


def _sample_ramp(t: float):
    t = max(0.0, min(1.0, t))
    for i in range(len(AMBER_RAMP) - 1):
        t0, c0 = AMBER_RAMP[i]
        t1, c1 = AMBER_RAMP[i + 1]
        if t <= t1:
            u = (t - t0) / max(1e-6, (t1 - t0))
            return (
                c0[0] + (c1[0] - c0[0]) * u,
                c0[1] + (c1[1] - c0[1]) * u,
                c0[2] + (c1[2] - c0[2]) * u,
            )
    return AMBER_RAMP[-1][1]


def _is_already_amber(img: Image.Image) -> bool:
    """Detecta se a prancha já foi convertida para a paleta Noite Âmbar (torna o script idempotente)."""
    sample = img.convert("RGB").crop((78, 168, 668, 378))
    px = sample.load()
    w, h = sample.size
    gb_diffs = []
    for y in range(0, h, 3):
        for x in range(0, w, 3):
            r, g, b = px[x, y]
            if r > 140 and (r - min(g, b)) > 70:
                gb_diffs.append(g - b)
    if not gb_diffs:
        return False
    return (sum(gb_diffs) / len(gb_diffs)) > 35.0


def _recolor_crimson_to_amber(img: Image.Image) -> Image.Image:
    """Converte a prancha original carmesim para acabamento metálico Âmbar Dourado."""
    rgba = img.convert("RGBA")
    px = rgba.load()
    w, h = rgba.size

    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue

            max_c = max(r, g, b)
            min_c = min(r, g, b)
            chroma = max_c - min_c

            if chroma > 3 and r > g and r > b:
                sat = chroma / max(1, max_c)
                red_excess = (r - max(g, b)) / 255.0

                base_val = r / 255.0
                spec_lift = min(g, b) / 255.0
                tone = min(1.0, base_val * 0.88 + spec_lift * 0.25)

                ar, ag, ab = _sample_ramp(tone)

                blend = min(1.0, max(0.0, (sat - 0.06) / 0.32))
                if max_c < 90 and red_excess > 0.03:
                    blend = max(blend, min(1.0, red_excess / 0.14))

                if spec_lift > 0.45:
                    w_mix = (spec_lift - 0.45) / 0.55
                    ar = ar * (1 - w_mix * 0.65) + 255 * (w_mix * 0.65)
                    ag = ag * (1 - w_mix * 0.65) + 250 * (w_mix * 0.65)
                    ab = ab * (1 - w_mix * 0.65) + 235 * (w_mix * 0.65)

                nr = int(round(r * (1.0 - blend) + ar * blend))
                ng = int(round(g * (1.0 - blend) + ag * blend))
                nb = int(round(b * (1.0 - blend) + ab * blend))
                px[x, y] = (max(0, min(255, nr)), max(0, min(255, ng)), max(0, min(255, nb)), a)

    return rgba


def _update_brand_sheet_header(amber_rgba: Image.Image) -> Image.Image:
    """Atualiza o título superior da prancha preservando o gradiente do fundo."""
    sheet = amber_rgba.copy().convert("RGB")
    spx = sheet.load()
    y0, y1 = 16, 74
    for x in range(150, min(880, sheet.width)):
        c_top = spx[x, y0]
        c_bot = spx[x, y1]
        for y in range(y0, y1 + 1):
            t = (y - y0) / (y1 - y0)
            spx[x, y] = (
                int(c_top[0] * (1 - t) + c_bot[0] * t),
                int(c_top[1] * (1 - t) + c_bot[1] * t),
                int(c_top[2] * (1 - t) + c_bot[2] * t),
            )

    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 21)
    except Exception:
        font = ImageFont.load_default()
    title = "NEITAN OTIMIZADOR — PALETA NOITE ÂMBAR (ALTO CONTRASTE)"
    bbox = draw.textbbox((0, 0), title, font=font)
    tw = bbox[2] - bbox[0]
    draw.text(((sheet.width - tw) // 2, 32), title, fill=(212, 215, 224), font=font)
    return sheet


def generate_icon() -> Path:
    assets_dir = Path(__file__).resolve().parent / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    ico_path = assets_dir / "neitan_icon.ico"
    app_icon_png = assets_dir / "neitan_app_icon.png"
    logo_png = assets_dir / "neitan_logo.png"
    brand_sheet_jpg = assets_dir / "neitan_brand_sheet.jpg"

    if not brand_sheet_jpg.exists():
        raise FileNotFoundError(f"Imagem base não encontrada em {brand_sheet_jpg}")

    full_img = Image.open(brand_sheet_jpg).convert("RGBA")
    if not _is_already_amber(full_img):
        full_img = _recolor_crimson_to_amber(full_img)
        sheet_rgb = _update_brand_sheet_header(full_img)
        sheet_rgb.save(brand_sheet_jpg, format="JPEG", quality=95)

    # 1. Extrair "Ícone do App" (lado direito: x=747..939, y=186..378 -> 192x192)
    icon_crop = full_img.crop((747, 186, 939, 378)).resize((256, 256), Image.Resampling.LANCZOS)

    # Máscara arredondada em alta resolução (supersampling 4x) para bordas perfeitas
    ss = 4
    mask_hi = Image.new("L", (256 * ss, 256 * ss), 0)
    mask_draw = ImageDraw.Draw(mask_hi)
    mask_draw.rounded_rectangle([(8, 8), (256 * ss - 8, 256 * ss - 8)], radius=48 * ss, fill=255)
    mask = mask_hi.resize((256, 256), Image.Resampling.LANCZOS)
    icon_crop.putalpha(mask)

    icon_crop.save(app_icon_png, format="PNG")
    icon_crop.save(
        ico_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )

    # 2. Extrair "Logo Principal" (lado esquerdo: x=78..668, y=168..378 -> 590x210)
    logo_raw = full_img.crop((78, 168, 668, 378)).convert("RGBA")
    w, h = logo_raw.size

    # Integra o fundo escuro e o brilho dourado suavemente ao fundo da sidebar (#1B1B20)
    sb_r, sb_g, sb_b = SIDEBAR_RGB
    raw_px = logo_raw.load()
    for y in range(h):
        for x in range(w):
            r, g, b, _ = raw_px[x, y]
            max_c = max(r, g, b)
            min_c = min(r, g, b)
            sat = max_c - min_c
            if max_c < 52 and sat < 14:
                raw_px[x, y] = (sb_r, sb_g, sb_b, 255)
            elif max_c < 75 and sat < 18:
                t = (max_c - 52) / 23.0
                raw_px[x, y] = (
                    int(sb_r * (1 - t) + r * t),
                    int(sb_g * (1 - t) + g * t),
                    int(sb_b * (1 - t) + b * t),
                    255,
                )
            elif b < sb_b and r < 115 and sat >= 14:
                glow_r = max(0, r - min_c)
                glow_g = max(0, g - min_c)
                fade = max(0.0, min(1.0, (115 - r) / 80.0))
                tr = min(255, int(sb_r + glow_r * 0.95))
                tg = min(255, int(sb_g + glow_g * 0.90))
                tb = min(255, int(sb_b + max(0, b - min_c)))
                raw_px[x, y] = (
                    int(r * (1 - fade) + tr * fade),
                    int(g * (1 - fade) + tg * fade),
                    int(b * (1 - fade) + tb * fade),
                    255,
                )

    # Aplica máscara de cantos arredondados suaves no banner do logo
    logo_mask_hi = Image.new("L", (w * 2, h * 2), 0)
    lm_draw = ImageDraw.Draw(logo_mask_hi)
    lm_draw.rounded_rectangle([(0, 0), (w * 2 - 1, h * 2 - 1)], radius=28 * 2, fill=255)
    logo_mask = logo_mask_hi.resize((w, h), Image.Resampling.LANCZOS)
    logo_raw.putalpha(logo_mask)

    logo_raw.save(logo_png, format="PNG")

    print(f"Prancha oficial atualizada em: {brand_sheet_jpg}")
    print(f"Ícone .ICO criado em: {ico_path}")
    print(f"Ícone .PNG criado em: {app_icon_png}")
    print(f"Logo Principal .PNG criado em: {logo_png}")
    return ico_path


if __name__ == "__main__":
    generate_icon()
