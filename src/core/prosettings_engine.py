# -*- coding: utf-8 -*-
"""
NeitanOtimizador - Motor ProSettings CS2
Importa configurações reais de jogadores profissionais de CS2 direto do ProSettings.net
(Top 5 Mundo + 5 jogadores da FURIA) e aplica individualmente em 1 clique no CS2 instalado,
com backup automático e restauração segura.
"""

import concurrent.futures
import html as html_lib
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
import winreg
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import psutil
except ImportError:
    psutil = None

from src.core.logger import logger

PROSETTINGS_GAMES_URL = "https://prosettings.net/games/cs2/"
PROSETTINGS_LISTS_URL = "https://prosettings.net/lists/cs2/"
PROSETTINGS_FURIA_URL = "https://prosettings.net/teams/furia/"
PROSETTINGS_FURIA_FILTER_URL = "https://prosettings.net/games/cs2/#team=106550"

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,pt-BR;q=0.8",
}

FALLBACK_TOP5 = [
    {"slug": "donk", "name": "donk", "team": "Team Spirit", "url": "https://prosettings.net/players/donk/"},
    {"slug": "s1mple", "name": "s1mple", "team": "BC.Game", "url": "https://prosettings.net/players/s1mple/"},
    {"slug": "m0nesy", "name": "m0NESY", "team": "Falcons Esports", "url": "https://prosettings.net/players/m0nesy/"},
    {"slug": "niko", "name": "NiKo", "team": "Falcons Esports", "url": "https://prosettings.net/players/niko/"},
    {"slug": "zywoo", "name": "ZywOo", "team": "Team Vitality", "url": "https://prosettings.net/players/zywoo/"},
]

FALLBACK_FURIA = [
    {"slug": "fallen", "name": "FalleN", "team": "FURIA", "url": "https://prosettings.net/players/fallen/"},
    {"slug": "yekindar", "name": "YEKINDAR", "team": "FURIA", "url": "https://prosettings.net/players/yekindar/"},
    {"slug": "kscerato", "name": "kscerato", "team": "FURIA", "url": "https://prosettings.net/players/kscerato/"},
    {"slug": "yuurih", "name": "yuurih", "team": "FURIA", "url": "https://prosettings.net/players/yuurih/"},
    {"slug": "molodoy", "name": "molodoy", "team": "FURIA", "url": "https://prosettings.net/players/molodoy/"},
]

AUTOEXEC_START_MARKER = "// >>> NEITAN_OTIMIZADOR_PROSETTINGS_START >>>"
AUTOEXEC_END_MARKER = "// <<< NEITAN_OTIMIZADOR_PROSETTINGS_END <<<"

CATEGORY_LABELS: Dict[str, str] = {
    "crosshair": "Mira (Crosshair)",
    "viewmodel": "Viewmodel",
    "mouse": "Mouse & Sensibilidade",
    "hud_radar": "HUD & Radar",
    "video": "Vídeo & Otimização FPS",
    "launch_options": "Opções de Inicialização",
}

CATEGORY_CFG_FILES: Dict[str, str] = {
    "crosshair": "neitan_cs2_crosshair.cfg",
    "viewmodel": "neitan_cs2_viewmodel.cfg",
    "mouse": "neitan_cs2_mouse.cfg",
    "hud_radar": "neitan_cs2_hud_radar.cfg",
    "video": "neitan_cs2_video.cfg",
}

# Mapeamento oficial CS2 cl_hud_color
HUD_COLOR_MAP: Dict[str, str] = {
    "team color": "0",
    "default": "0",
    "white": "1",
    "soft white": "1",
    "bright white": "2",
    "light gray": "2",
    "light blue": "3",
    "blue": "4",
    "dark blue": "4",
    "purple": "5",
    "red": "6",
    "orange": "7",
    "yellow": "8",
    "green": "9",
    "aqua": "10",
    "cyan": "10",
    "pink": "11",
    "light yellow": "12",
}

CROSSHAIR_STYLE_MAP: Dict[str, str] = {
    "default": "0",
    "default static": "1",
    "classic": "2",
    "classic dynamic": "2",
    "dynamic": "2",
    "dynamic cross": "2",
    "classic static": "4",
    "static": "4",
    "static cross": "4",
    "legacy": "5",
}


# =============================================================================
# CAMINHOS DE CACHE, ESTADO E BACKUP
# =============================================================================
def _cache_file() -> Path:
    return logger.base_dir / "cs2_prosettings.json"


def _bundled_cache_file() -> Optional[Path]:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "data" / "cs2_prosettings.json"
        if candidate.exists():
            return candidate
    project_data = Path(__file__).resolve().parent.parent.parent / "data" / "cs2_prosettings.json"
    if project_data.exists():
        return project_data
    return None


def _state_file() -> Path:
    return logger.base_dir / "cs2_prosettings_state.json"


def _backup_root() -> Path:
    root = logger.base_dir / "cs2_backups"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _zips_root() -> Path:
    root = logger.base_dir / "cs2_pro_zips"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _avatars_root() -> Path:
    root = logger.base_dir / "cs2_avatars"
    root.mkdir(parents=True, exist_ok=True)
    return root


def get_player_avatar_path(slug: str) -> Optional[Path]:
    """Retorna o caminho local da foto PNG do jogador (cache local ou embutida no .exe)."""
    clean_slug = re.sub(r"[^a-z0-9_-]", "", str(slug or "").lower())
    if not clean_slug:
        return None
    local_img = _avatars_root() / f"{clean_slug}.png"
    if local_img.exists() and local_img.stat().st_size > 200:
        return local_img

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "data" / "cs2_avatars" / f"{clean_slug}.png"
        if bundled.exists() and bundled.stat().st_size > 200:
            return bundled

    project_img = Path(__file__).resolve().parent.parent.parent / "data" / "cs2_avatars" / f"{clean_slug}.png"
    if project_img.exists() and project_img.stat().st_size > 200:
        return project_img
    return None


def download_player_avatar(slug: str, avatar_url: str, force: bool = False) -> Optional[Path]:
    """Baixa e salva em cache local a foto oficial do jogador do ProSettings.net."""
    clean_slug = re.sub(r"[^a-z0-9_-]", "", str(slug or "").lower())
    if not clean_slug or not avatar_url:
        return None
    dest = _avatars_root() / f"{clean_slug}.png"
    if dest.exists() and dest.stat().st_size > 200 and not force:
        return dest
    try:
        req = urllib.request.Request(avatar_url, headers=HTTP_HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        if raw and len(raw) > 200:
            dest.write_bytes(raw)
            return dest
    except Exception:
        pass
    return get_player_avatar_path(clean_slug)


def get_cs2_state() -> Dict[str, Any]:
    default = {
        "custom_cs2_dir": "",
        "custom_steam_dir": "",
        "selected_account_id": "",
        "applied": {},  # {category: {"player": name, "slug": slug, "at": timestamp}}
    }
    data = logger._read_json(_state_file(), default)
    if not isinstance(data, dict):
        return default
    for k, v in default.items():
        data.setdefault(k, v)
    return data


def save_cs2_state(state: Dict[str, Any]) -> None:
    logger._write_json(_state_file(), state)


def load_cached_prosettings() -> Dict[str, Any]:
    """Carrega o cache local de jogadores (ou o snapshot embutido se ainda não existir cache)."""
    cache_path = _cache_file()
    if cache_path.exists():
        data = logger._read_json(cache_path, {})
        if data and data.get("players"):
            return data

    bundled = _bundled_cache_file()
    if bundled and bundled.exists():
        try:
            with open(bundled, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data and data.get("players"):
                return data
        except Exception:
            pass

    return {"synced_at": None, "top5_slugs": [], "furia_slugs": [], "players": {}}


# =============================================================================
# UTILITÁRIOS HTTP & PARSER HTML (PURO STDLIB)
# =============================================================================
def _fetch_html(url: str, timeout: int = 18) -> str:
    req = urllib.request.Request(url, headers=HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def _strip_tags(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw)
    txt = html_lib.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def _slug_from_url(url: str) -> str:
    m = re.search(r"/players/([^/#?]+)", url)
    return m.group(1).strip().lower() if m else ""


def _parse_top5_cs2_from_games_html(page_html: str) -> List[Dict[str, str]]:
    """Extrai os 5 melhores jogadores cujo jogo principal é CS2 em prosettings.net/games/cs2/."""
    start = page_html.find("js-players-list")
    if start == -1:
        return list(FALLBACK_TOP5)
    end = page_html.find("Posts pagination", start)
    chunk = page_html[start : end if end != -1 else start + 60000]

    parts = re.split(r'class="[^"]*cta-box player[^"]*"', chunk)
    pure_cs2: List[Dict[str, str]] = []
    any_cs2: List[Dict[str, str]] = []
    seen_slugs = set()

    for card in parts[1:]:
        h4 = re.search(r'<h4[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', card, re.S | re.I)
        if not h4:
            continue
        url = h4.group(1).split("#")[0].rstrip("/") + "/"
        name = _strip_tags(h4.group(2))
        slug = _slug_from_url(url)
        if not slug or slug in seen_slugs:
            continue
        seen_slugs.add(slug)

        team_m = re.search(r'class="player_team"[^>]*>(.*?)</div>', card, re.S | re.I)
        team = _strip_tags(team_m.group(1)) if team_m else ""
        games = re.findall(r"player_game--([a-z0-9_-]+)", card, re.I)
        avatar_m = re.search(r'class="player_avatar".*?src="([^"]+)"', card, re.S | re.I)
        avatar = avatar_m.group(1) if avatar_m else ""

        entry = {"slug": slug, "name": name, "team": team, "url": url, "avatar": avatar}
        any_cs2.append(entry)
        # Somente jogadores cujo jogo principal (primeiro listado) é CS2
        if games and games[0].lower() == "cs2":
            pure_cs2.append(entry)
        elif not games and "#cs2" not in h4.group(1):
            pure_cs2.append(entry)

    chosen = pure_cs2[:5]
    if len(chosen) < 5:
        for item in any_cs2:
            if item["slug"] not in {c["slug"] for c in chosen}:
                chosen.append(item)
            if len(chosen) >= 5:
                break
    return chosen if chosen else list(FALLBACK_TOP5)


def _parse_lists_cs2_html(page_html: str) -> Tuple[List[Dict[str, str]], Dict[str, Dict[str, str]]]:
    """
    Analisa prosettings.net/lists/cs2/ retornando:
    1) Os 5 jogadores ativos da FURIA
    2) Mapa de metadados extras (team, role, gear) por slug para todos os jogadores da tabela.
    """
    headers = [_strip_tags(m.group(1)).lower() for m in re.finditer(r"<th[^>]*>(.*?)</th>", page_html, re.S | re.I)]
    tbody_m = re.search(r"<tbody[^>]*>(.*?)</tbody>", page_html, re.S | re.I)
    if not tbody_m:
        return list(FALLBACK_FURIA), {}

    def col_idx(key: str, default_idx: int) -> int:
        for i, h in enumerate(headers):
            if h == key:
                return i
        return default_idx

    idx_team = col_idx("team", 1)
    idx_player = col_idx("player", 2)
    idx_role = col_idx("role", 3)
    idx_mouse = col_idx("mouse", 4)
    idx_monitor = col_idx("monitor", 10)
    idx_gpu = col_idx("gpu", 11)
    idx_mousepad = col_idx("mousepad", 16)
    idx_keyboard = col_idx("keyboard", 17)
    idx_headset = col_idx("headset", 18)

    furia_players: List[Dict[str, str]] = []
    meta_by_slug: Dict[str, Dict[str, str]] = {}

    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tbody_m.group(1), re.S | re.I):
        link_m = re.search(r'href="(https://prosettings\.net/players/[^"]+)"', tr)
        if not link_m:
            continue
        url = link_m.group(1).split("#")[0].rstrip("/") + "/"
        slug = _slug_from_url(url)
        if not slug:
            continue
        cells = [_strip_tags(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
        if len(cells) < 5:
            continue

        def cell(i: int) -> str:
            return cells[i] if 0 <= i < len(cells) else ""

        team = cell(idx_team)
        name = cell(idx_player) or slug
        role = cell(idx_role)
        gear = {
            "mouse": cell(idx_mouse),
            "monitor": cell(idx_monitor),
            "gpu": cell(idx_gpu),
            "mousepad": cell(idx_mousepad),
            "keyboard": cell(idx_keyboard),
            "headset": cell(idx_headset),
        }
        meta_by_slug[slug] = {
            "name": name,
            "team": team,
            "role": role,
            "url": url,
            "gear": {k: v for k, v in gear.items() if v},
        }
        if team.strip().lower() == "furia" and len(furia_players) < 5:
            furia_players.append({
                "slug": slug,
                "name": name,
                "team": "FURIA",
                "role": role,
                "url": url,
            })

    return (furia_players if furia_players else list(FALLBACK_FURIA)), meta_by_slug


def _extract_section_chunk(page_html: str, section_id: str) -> str:
    marker = f'id="{section_id}"'
    pos = page_html.find(marker)
    if pos == -1:
        return ""
    # Vai até a próxima seção irmã cs2_ ou até </section> apropriado
    tail = page_html[pos:]
    if section_id == "cs2_video_settings":
        # cs2_video_settings tem sub-seções internas (<section id="video"> e <section id="advanced_video">)
        next_sec = re.search(r'<section\s+id="cs2_(?!video_settings)', tail[30:])
        return tail[: 30 + next_sec.start()] if next_sec else tail[:15000]
    end_m = re.search(r"</section>", tail, re.I)
    return tail[: end_m.end()] if end_m else tail[:8000]


def _extract_data_fields(chunk: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for m in re.finditer(r'<tr[^>]*data-field="([^"]+)"[^>]*>(.*?)</tr>', chunk, re.S | re.I):
        key = m.group(1).strip()
        td_m = re.search(r"<td[^>]*>(.*?)</td>", m.group(2), re.S | re.I)
        if td_m:
            fields[key] = _strip_tags(td_m.group(1))
    return fields


def _extract_named_table_after_h3(page_html: str, h3_title: str) -> Dict[str, str]:
    m = re.search(rf"<h3[^>]*>\s*{re.escape(h3_title)}\s*</h3>(.*?)</section>", page_html, re.S | re.I)
    if not m:
        return {}
    chunk = m.group(1)
    result: Dict[str, str] = {}
    for rm in re.finditer(r"<tr[^>]*>(.*?)</tr>", chunk, re.S | re.I):
        th = re.search(r"<th[^>]*>(.*?)</th>", rm.group(1), re.S | re.I)
        td = re.search(r"<td[^>]*>(.*?)</td>", rm.group(1), re.S | re.I)
        if th and td:
            k = _strip_tags(th.group(1))
            v = _strip_tags(td.group(1))
            if k and v:
                result[k] = v
    return result


def parse_player_profile_html(page_html: str, base_info: Dict[str, Any], list_meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Extrai todas as configurações CS2 estruturadas do HTML de um jogador no ProSettings."""
    slug = base_info["slug"]
    list_meta = list_meta or {}

    # Bio (Nome real, País, Time, Nascimento)
    bio: Dict[str, str] = {}
    bio_m = re.search(r'<table[^>]*class="[^"]*\bdata\b[^"]*"[^>]*>(.*?)</table>', page_html, re.S | re.I)
    if bio_m:
        for rm in re.finditer(r"<tr[^>]*>(.*?)</tr>", bio_m.group(1), re.S | re.I):
            th = re.search(r"<th[^>]*>(.*?)</th>", rm.group(1), re.S | re.I)
            td = re.search(r"<td[^>]*>(.*?)</td>", rm.group(1), re.S | re.I)
            if th and td:
                bio[_strip_tags(th.group(1)).lower()] = _strip_tags(td.group(1))

    # Título principal / apelido
    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", page_html, re.S | re.I)
    display_name = base_info.get("name") or (_strip_tags(h1_m.group(1)) if h1_m else slug)

    # Data de atualização
    dt_m = re.search(r'datetime="(\d{4}-\d{2}-\d{2})', page_html)
    last_updated = dt_m.group(1) if dt_m else ""

    # Foto oficial do jogador (retrato quadrado 220x220 / 440w de alta nitidez)
    avatar_url = ""
    preload_m = re.search(
        r'<link[^>]+rel="preload"[^>]+as="image"[^>]+href="([^"]+)"(?:[^>]+imagesrcset="([^"]+)")?',
        page_html,
        re.I,
    )
    if preload_m:
        avatar_url = html_lib.unescape(preload_m.group(1))
        srcset = preload_m.group(2) or ""
        hi_m = re.search(r"(https://prosettings\.net/[^\s,\"]+2x[^\s,\"]+)", srcset, re.I)
        if hi_m:
            avatar_url = html_lib.unescape(hi_m.group(1))
    if not avatar_url:
        img220_m = re.search(r'(https://prosettings\.net/wp-content/uploads/[^"\s]+220x220[^"\s]+\.(?:png|webp|jpg))', page_html, re.I)
        if img220_m:
            avatar_url = html_lib.unescape(img220_m.group(1))
    if not avatar_url and base_info.get("avatar"):
        avatar_url = str(base_info["avatar"])
    if not avatar_url:
        og_m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', page_html, re.I)
        if og_m:
            avatar_url = html_lib.unescape(og_m.group(1))

    # Seções CS2
    mouse = _extract_data_fields(_extract_section_chunk(page_html, "cs2_mouse"))
    crosshair_chunk = _extract_section_chunk(page_html, "cs2_crosshair")
    crosshair = _extract_data_fields(crosshair_chunk)
    viewmodel = _extract_data_fields(_extract_section_chunk(page_html, "cs2_viewmodel"))
    bob = _extract_data_fields(_extract_section_chunk(page_html, "cs2_bob"))
    video = _extract_data_fields(_extract_section_chunk(page_html, "cs2_video_settings"))
    hud = _extract_data_fields(_extract_section_chunk(page_html, "cs2_hud"))
    radar = _extract_data_fields(_extract_section_chunk(page_html, "cs2_radar"))

    # Match onde a mira foi usada (se presente)
    match_info = ""
    match_m = re.search(r'class="crosshair-match"[^>]*>(.*?)</div>', crosshair_chunk, re.S | re.I)
    if match_m:
        match_info = _strip_tags(match_m.group(1))

    # Launch Options
    lo_chunk = _extract_section_chunk(page_html, "cs2_launch_options")
    launch_options = ""
    pre_m = re.search(r"<pre[^>]*>(.*?)</pre>", lo_chunk, re.S | re.I)
    if pre_m:
        lo_txt = _strip_tags(pre_m.group(1))
        if lo_txt and "does not use" not in lo_txt.lower() and "unknown" not in lo_txt.lower():
            launch_options = lo_txt

    # Link direto de download do .zip oficial
    cfg_chunk = _extract_section_chunk(page_html, "cs2_config")
    config_zip_url = ""
    zip_m = re.search(r'href="(https://prosettings\.net/[^"]+\.zip[^"]*)"', cfg_chunk, re.I)
    if zip_m:
        config_zip_url = html_lib.unescape(zip_m.group(1))

    # Configurações extras (Monitor & GPU)
    monitor_settings = _extract_named_table_after_h3(page_html, "Monitor settings")
    gpu_settings = _extract_named_table_after_h3(page_html, "Graphics Card settings")

    profile: Dict[str, Any] = {
        "slug": slug,
        "name": display_name,
        "real_name": bio.get("name", ""),
        "country": bio.get("country", ""),
        "team": bio.get("team") or list_meta.get("team") or base_info.get("team", ""),
        "role": list_meta.get("role") or base_info.get("role", ""),
        "profile_url": base_info.get("url", f"https://prosettings.net/players/{slug}/"),
        "avatar_url": avatar_url,
        "last_updated": last_updated,
        "crosshair_match_info": match_info,
        "mouse": mouse,
        "crosshair": crosshair,
        "viewmodel": viewmodel,
        "bob": bob,
        "launch_options": launch_options,
        "video": video,
        "hud": hud,
        "radar": radar,
        "monitor_settings": monitor_settings,
        "gpu_settings": gpu_settings,
        "gear": list_meta.get("gear", {}),
        "config_zip_url": config_zip_url,
    }
    return profile


def sync_prosettings(on_progress: Optional[Callable[[int, int, str], None]] = None) -> Dict[str, Any]:
    """
    Sincroniza ao vivo do ProSettings.net:
    - Top 5 jogadores principais de CS2 (https://prosettings.net/games/cs2/)
    - 5 jogadores ativos da FURIA (https://prosettings.net/lists/cs2/ · team=106550)
    Salva o resultado no cache local data/cs2_prosettings.json.
    """
    try:
        if on_progress:
            on_progress(0, 12, "Buscando ranking Top 5 CS2 no ProSettings...")
        games_html = _fetch_html(PROSETTINGS_GAMES_URL)
        top5_list = _parse_top5_cs2_from_games_html(games_html)

        if on_progress:
            on_progress(1, 12, "Buscando elenco ativo da FURIA (team=106550)...")
        lists_html = _fetch_html(PROSETTINGS_LISTS_URL)
        furia_list, list_meta = _parse_lists_cs2_html(lists_html)

        # Lista única de jogadores a baixar mantendo a ordem
        to_fetch: List[Dict[str, str]] = []
        seen = set()
        for item in top5_list + furia_list:
            if item["slug"] not in seen:
                seen.add(item["slug"])
                to_fetch.append(item)

        total_steps = len(to_fetch) + 2
        players_map: Dict[str, Dict[str, Any]] = {}
        existing_cache = load_cached_prosettings().get("players", {})
        errors: List[str] = []

        def _fetch_one(item: Dict[str, str]) -> Tuple[str, Optional[Dict[str, Any]], Optional[str]]:
            slug = item["slug"]
            try:
                p_html = _fetch_html(item["url"])
                prof = parse_player_profile_html(p_html, item, list_meta.get(slug))
                if prof.get("avatar_url"):
                    download_player_avatar(slug, prof["avatar_url"], force=True)
                return slug, prof, None
            except Exception as exc:
                return slug, existing_cache.get(slug), f"{item['name']}: {exc}"

        completed = 2
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            fut_map = {pool.submit(_fetch_one, it): it for it in to_fetch}
            for fut in concurrent.futures.as_completed(fut_map):
                item = fut_map[fut]
                slug, prof, err = fut.result()
                if prof:
                    players_map[slug] = prof
                if err:
                    errors.append(err)
                completed += 1
                if on_progress:
                    on_progress(completed, total_steps, f"Importado: {item['name']} ({completed - 2}/{len(to_fetch)})")

        payload = {
            "synced_at": datetime.now().strftime("%d/%m/%Y às %H:%M"),
            "source_top5": PROSETTINGS_GAMES_URL,
            "source_furia": PROSETTINGS_FURIA_FILTER_URL,
            "top5_slugs": [p["slug"] for p in top5_list if p["slug"] in players_map],
            "furia_slugs": [p["slug"] for p in furia_list if p["slug"] in players_map],
            "players": players_map,
        }

        if players_map:
            logger._write_json(_cache_file(), payload)
            logger.log(
                "ProSettings CS2",
                "Sincronização Top 5 + FURIA concluída",
                True,
                f"{len(players_map)} jogadores importados do ProSettings.net",
            )
            return {"success": True, "data": payload, "count": len(players_map), "errors": errors}

        return {"success": False, "error": "Nenhum perfil pôde ser importado.", "errors": errors}
    except Exception as e:
        logger.log("ProSettings CS2", "Falha na sincronização com ProSettings.net", False, str(e))
        return {"success": False, "error": str(e)}


# =============================================================================
# CONVERSORES DE CONFIGURAÇÕES -> CONVARS & CS2_VIDEO.TXT
# =============================================================================
def _bool_to_01(val: str, default: str = "0") -> str:
    v = str(val or "").strip().lower()
    if v in ("yes", "true", "1", "enabled", "on"):
        return "1"
    if v in ("no", "false", "0", "disabled", "off"):
        return "0"
    return default


def _clean_num(val: str) -> Optional[str]:
    m = re.search(r"-?\d+(?:\.\d+)?", str(val or "").replace(",", "."))
    return m.group(0) if m else None


def build_crosshair_convars(player: Dict[str, Any]) -> Dict[str, str]:
    """Gera os convars modernos de mira do CS2 (sistema pixel-based + cores RGB)."""
    ch = player.get("crosshair") or {}
    if not ch:
        return {}

    convars: Dict[str, str] = {}
    style_raw = str(ch.get("cl_crosshairstyle", "")).strip().lower()
    if style_raw:
        convars["cl_crosshairstyle"] = CROSSHAIR_STYLE_MAP.get(style_raw, _clean_num(style_raw) or "4")

    bool_fields = {
        "cl_crosshair_recoil": "cl_crosshair_recoil",
        "cl_crosshairdot": "cl_crosshairdot",
        "cl_crosshair_drawoutline": "cl_crosshair_drawoutline",
        "cl_crosshairdrawoutline": "cl_crosshair_drawoutline",
        "cl_crosshair_t": "cl_crosshair_t",
        "cl_ironsight_usecrosshaircolor": "cl_ironsight_usecrosshaircolor",
    }
    for src, dst in bool_fields.items():
        if src in ch and ch[src] != "":
            convars[dst] = _bool_to_01(ch[src])

    num_fields = {
        "cl_crosshair_length": "cl_crosshair_length",
        "cl_crosshair_thickness": "cl_crosshair_thickness",
        "cl_crosshair_gap": "cl_crosshair_gap",
        "cl_crosshaircolor_r": "cl_crosshaircolor_r",
        "cl_crosshaircolor_g": "cl_crosshaircolor_g",
        "cl_crosshaircolor_b": "cl_crosshaircolor_b",
        "cl_crosshaircolor_a": "cl_crosshairalpha",
        "cl_crosshairoutline_r": "cl_crosshairoutline_r",
        "cl_crosshairoutline_g": "cl_crosshairoutline_g",
        "cl_crosshairoutline_b": "cl_crosshairoutline_b",
        "cl_crosshairoutline_a": "cl_crosshairoutline_a",
        "cl_crosshair_sniper_width": "cl_crosshair_sniper_width",
        "cl_crosshair_screen_height": "cl_crosshair_screen_height",
        "cl_crosshair_dynamic_splitdist": "cl_crosshair_dynamic_splitdist",
        "cl_crosshair_dynamic_splitalpha_innermod": "cl_crosshair_dynamic_splitalpha_innermod",
        "cl_crosshair_dynamic_splitalpha_outermod": "cl_crosshair_dynamic_splitalpha_outermod",
        "cl_crosshair_dynamic_maxdist_splitratio": "cl_crosshair_dynamic_maxdist_splitratio",
        "cl_crosshair_dynamic_spread_limit": "cl_crosshair_dynamic_spread_limit",
        "cl_ironsight_dot_scale": "cl_ironsight_dot_scale",
    }
    for src, dst in num_fields.items():
        if src in ch:
            n = _clean_num(ch[src])
            if n is not None:
                convars[dst] = n

    if any(k in convars for k in ("cl_crosshaircolor_r", "cl_crosshaircolor_g", "cl_crosshaircolor_b")):
        convars["cl_crosshaircolor"] = "5"
    if "cl_crosshairalpha" in convars:
        convars["cl_crosshairusealpha"] = "1"
        convars["cl_crosshaircolor_a"] = convars["cl_crosshairalpha"]

    return convars


def build_viewmodel_convars(player: Dict[str, Any]) -> Dict[str, str]:
    vm = player.get("viewmodel") or {}
    if not vm:
        return {}
    convars: Dict[str, str] = {}
    for key in ("viewmodel_fov", "viewmodel_offset_x", "viewmodel_offset_y", "viewmodel_offset_z"):
        if key in vm:
            n = _clean_num(vm[key])
            if n is not None:
                convars[key] = n
    if convars:
        # Garante que os offsets personalizados não sejam sobrescritos por presets padrão
        convars["viewmodel_presetpos"] = "0"
    return convars


def build_mouse_convars(player: Dict[str, Any]) -> Dict[str, str]:
    ms = player.get("mouse") or {}
    if not ms:
        return {}
    convars: Dict[str, str] = {}
    sens = _clean_num(ms.get("sensitivity", ""))
    if sens is not None:
        convars["sensitivity"] = sens
    zoom = _clean_num(ms.get("zoom_sensitivity_ratio_mouse") or ms.get("zoom_sensitivity_ratio") or "")
    if zoom is not None:
        convars["zoom_sensitivity_ratio"] = zoom
    return convars


def build_hud_radar_convars(player: Dict[str, Any]) -> Dict[str, str]:
    hud = player.get("hud") or {}
    rad = player.get("radar") or {}
    convars: Dict[str, str] = {}

    if "hud_scaling" in hud:
        n = _clean_num(hud["hud_scaling"])
        if n is not None:
            convars["hud_scaling"] = n

    if "cl_hud_color" in hud:
        raw_color = str(hud["cl_hud_color"]).strip().lower()
        if raw_color in HUD_COLOR_MAP:
            convars["cl_hud_color"] = HUD_COLOR_MAP[raw_color]
        else:
            n = _clean_num(raw_color)
            if n is not None:
                convars["cl_hud_color"] = n

    for key in ("cl_radar_always_centered", "cl_radar_rotate", "cl_radar_square_with_scoreboard"):
        if key in rad and rad[key] != "":
            convars[key] = _bool_to_01(rad[key])

    if "cl_radar_hud_scale" in rad:
        n = _clean_num(rad["cl_radar_hud_scale"])
        if n is not None:
            # No CS2 o convar oficial é cl_hud_radar_scale
            convars["cl_hud_radar_scale"] = n

    if "cl_radar_scale" in rad:
        n = _clean_num(rad["cl_radar_scale"])
        if n is not None:
            convars["cl_radar_scale"] = n

    return convars


def build_video_settings(player: Dict[str, Any]) -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Retorna (video_txt_keys, video_convars):
    - video_txt_keys: chaves "setting.*" para cs2_video.txt
    - video_convars: convars como fps_max e r_fullscreen_gamma
    """
    v = player.get("video") or {}
    txt: Dict[str, str] = {}
    convars: Dict[str, str] = {}

    if not v:
        return txt, convars

    # Resolução
    res_m = re.search(r"(\d{3,4})\s*[xX×]\s*(\d{3,4})", str(v.get("resolution", "")))
    if res_m:
        txt["setting.defaultres"] = res_m.group(1)
        txt["setting.defaultresheight"] = res_m.group(2)

    # Proporção (Aspect Ratio)
    ar = str(v.get("aspect_ratio", "")).strip()
    if "4:3" in ar:
        txt["setting.aspectratiomode"] = "0"
    elif "16:9" in ar:
        txt["setting.aspectratiomode"] = "1"
    elif "16:10" in ar:
        txt["setting.aspectratiomode"] = "2"

    # Modo de exibição
    dm = str(v.get("display_mode", "")).strip().lower()
    if dm == "fullscreen":
        txt["setting.fullscreen"] = "1"
        txt["setting.coop_fullscreen"] = "0"
        txt["setting.nowindowborder"] = "0"
    elif "windowed" in dm and "fullscreen" in dm:
        txt["setting.fullscreen"] = "0"
        txt["setting.coop_fullscreen"] = "1"
        txt["setting.nowindowborder"] = "1"
    elif dm == "windowed":
        txt["setting.fullscreen"] = "0"
        txt["setting.coop_fullscreen"] = "0"
        txt["setting.nowindowborder"] = "0"

    # Brilho -> r_fullscreen_gamma (fórmula oficial CS2: 2.2 / (pct / 100))
    br = _clean_num(v.get("brightness", ""))
    if br:
        try:
            pct = float(br)
            if 30.0 <= pct <= 200.0:
                gamma = max(1.6, min(4.0, round(2.2 / (pct / 100.0), 3)))
                convars["r_fullscreen_gamma"] = f"{gamma:.3f}".rstrip("0").rstrip(".")
        except Exception:
            pass

    # Max FPS
    mfps = _clean_num(v.get("max_fps", ""))
    if mfps is not None:
        convars["fps_max"] = mfps

    # Boost Player Contrast
    if "boost_player_contrast" in v:
        txt["setting.r_player_visibility_mode"] = _bool_to_01(v["boost_player_contrast"])

    # V-Sync
    if "wait_for_vertical_sync" in v:
        txt["setting.mat_vsync"] = _bool_to_01(v["wait_for_vertical_sync"])

    # NVIDIA Reflex
    ref = str(v.get("nvidia_reflex_low_latency", "")).strip().lower()
    if "boost" in ref:
        txt["setting.r_low_latency"] = "2"
    elif "enabled" in ref:
        txt["setting.r_low_latency"] = "1"
    elif "disabled" in ref:
        txt["setting.r_low_latency"] = "0"

    # MSAA / CMAA2
    aa = str(v.get("multisampling_anti-aliasing_mode", "")).strip().lower()
    if "cmaa" in aa:
        txt["setting.msaa_samples"] = "0"
        txt["setting.r_csgo_cmaa_enable"] = "1"
    elif "8x" in aa:
        txt["setting.msaa_samples"] = "8"
        txt["setting.r_csgo_cmaa_enable"] = "0"
    elif "4x" in aa:
        txt["setting.msaa_samples"] = "4"
        txt["setting.r_csgo_cmaa_enable"] = "0"
    elif "2x" in aa:
        txt["setting.msaa_samples"] = "2"
        txt["setting.r_csgo_cmaa_enable"] = "0"
    elif "none" in aa or "disabled" in aa:
        txt["setting.msaa_samples"] = "0"
        txt["setting.r_csgo_cmaa_enable"] = "0"

    # Global Shadow Quality
    sh = str(v.get("global_shadow_quality", "")).strip().lower()
    if "very high" in sh:
        txt["setting.csm_max_num_cascades_override"] = "3"
        txt["setting.lb_shadow_texture_width_override"] = "4096"
        txt["setting.lb_shadow_texture_height_override"] = "4096"
        txt["setting.lb_csm_cascade_size_override"] = "2048"
    elif "high" in sh:
        txt["setting.csm_max_num_cascades_override"] = "3"
        txt["setting.lb_shadow_texture_width_override"] = "2048"
        txt["setting.lb_shadow_texture_height_override"] = "2048"
        txt["setting.lb_csm_cascade_size_override"] = "1024"
    elif "medium" in sh:
        txt["setting.csm_max_num_cascades_override"] = "2"
        txt["setting.lb_shadow_texture_width_override"] = "2048"
        txt["setting.lb_shadow_texture_height_override"] = "2048"
        txt["setting.lb_csm_cascade_size_override"] = "1024"
    elif "low" in sh:
        txt["setting.csm_max_num_cascades_override"] = "2"
        txt["setting.lb_shadow_texture_width_override"] = "1024"
        txt["setting.lb_shadow_texture_height_override"] = "1024"
        txt["setting.lb_csm_cascade_size_override"] = "512"

    # Dynamic Shadows
    ds = str(v.get("dynamic_shadows", "")).strip().lower()
    if "all" in ds:
        txt["setting.lb_enable_shadow_casting"] = "1"
    elif "sun" in ds:
        txt["setting.lb_enable_shadow_casting"] = "0"

    # Model / Texture Detail
    mt = str(v.get("model_texture_detail", "")).strip().lower()
    if "low" in mt:
        txt["setting.r_csgo_lowend_objects"] = "1"
        txt["setting.r_character_decal_resolution"] = "256"
    elif "medium" in mt:
        txt["setting.r_csgo_lowend_objects"] = "0"
        txt["setting.r_character_decal_resolution"] = "256"
    elif "high" in mt:
        txt["setting.r_csgo_lowend_objects"] = "0"
        txt["setting.r_character_decal_resolution"] = "512"

    # Texture Filtering Mode
    tf = str(v.get("texture_filtering_mode", "")).strip().lower()
    if "bilinear" in tf:
        txt["setting.r_texturefilteringquality"] = "0"
    elif "trilinear" in tf:
        txt["setting.r_texturefilteringquality"] = "1"
    elif "2x" in tf:
        txt["setting.r_texturefilteringquality"] = "2"
    elif "4x" in tf:
        txt["setting.r_texturefilteringquality"] = "3"
    elif "8x" in tf:
        txt["setting.r_texturefilteringquality"] = "4"
    elif "16x" in tf:
        txt["setting.r_texturefilteringquality"] = "5"

    # Shader Detail
    sd = str(v.get("shader_detail", "")).strip().lower()
    if "low" in sd:
        txt["setting.shaderquality"] = "0"
    elif "high" in sd:
        txt["setting.shaderquality"] = "1"

    # Particle Detail
    pd = str(v.get("particle_detail", "")).strip().lower()
    if "very high" in pd:
        txt["setting.cl_particle_fallback_base"] = "0"
    elif "high" in pd:
        txt["setting.cl_particle_fallback_base"] = "2"
    elif "medium" in pd:
        txt["setting.cl_particle_fallback_base"] = "3"
    elif "low" in pd:
        txt["setting.cl_particle_fallback_base"] = "5"

    # Ambient Occlusion
    ao = str(v.get("ambient_occlusion", "")).strip().lower()
    if "disabled" in ao:
        txt["setting.r_ssao"] = "0"
        txt["setting.r_aoproxy_enable"] = "0"
    elif "medium" in ao or "high" in ao:
        txt["setting.r_ssao"] = "1"
        txt["setting.r_aoproxy_enable"] = "1"

    # High Dynamic Range
    hdr = str(v.get("high_dynamic_range", "")).strip().lower()
    if "performance" in hdr:
        txt["setting.sc_hdr_enabled_override"] = "3"
    elif "quality" in hdr:
        txt["setting.sc_hdr_enabled_override"] = "-1"

    # FidelityFX Super Resolution
    fsr = str(v.get("fidelityfx_super_resolution", "")).strip().lower()
    if "disabled" in fsr:
        txt["setting.r_fsr"] = "0"
    elif "ultra" in fsr:
        txt["setting.r_fsr"] = "1"
    elif "quality" in fsr:
        txt["setting.r_fsr"] = "2"
    elif "balanced" in fsr:
        txt["setting.r_fsr"] = "3"
    elif "performance" in fsr:
        txt["setting.r_fsr"] = "4"

    return txt, convars


def build_console_command_string(convars: Dict[str, str]) -> str:
    return "; ".join(f"{k} {v}" for k, v in convars.items())


# =============================================================================
# DETECÇÃO DO CS2 & CONTAS STEAM NO WINDOWS
# =============================================================================
def _is_process_running(exe_name: str) -> bool:
    if not psutil:
        return False
    target = exe_name.lower()
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info.get("name") or "").lower() == target:
                return True
        except Exception:
            pass
    return False


def _find_steam_dir(custom_steam: str = "") -> Optional[Path]:
    candidates: List[Path] = []
    if custom_steam:
        candidates.append(Path(custom_steam))

    # 1. Registro do Windows
    for hive, subkey, val_name in [
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
    ]:
        try:
            with winreg.OpenKey(hive, subkey) as k:
                val, _ = winreg.QueryValueEx(k, val_name)
                if val:
                    candidates.append(Path(str(val)))
        except Exception:
            pass

    # 2. Caminhos comuns
    pf86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    candidates.extend([
        pf86 / "Steam",
        pf / "Steam",
        Path("C:/Steam"),
        Path("D:/Steam"),
        Path("E:/Steam"),
    ])

    for path in candidates:
        try:
            if path.exists() and (path / "steamapps").exists():
                return path
        except Exception:
            pass
    return None


def _parse_steam_library_folders(steam_dir: Path) -> List[Path]:
    libs: List[Path] = [steam_dir]
    vdf = steam_dir / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        try:
            txt = vdf.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r'"path"\s+"([^"]+)"', txt):
                raw = m.group(1).replace("\\\\", "\\")
                p = Path(raw)
                if p.exists() and p not in libs:
                    libs.append(p)
        except Exception:
            pass
    return libs


def _find_cs2_cfg_dir(steam_dir: Optional[Path], custom_cs2: str = "") -> Optional[Path]:
    candidates: List[Path] = []
    if custom_cs2:
        p = Path(custom_cs2)
        candidates.extend([
            p,
            p / "game" / "csgo" / "cfg",
            p / "csgo" / "cfg",
            p / "cfg",
        ])

    if steam_dir:
        for lib in _parse_steam_library_folders(steam_dir):
            candidates.append(lib / "steamapps" / "common" / "Counter-Strike Global Offensive" / "game" / "csgo" / "cfg")

    # Fallback em discos comuns
    for drive in ("C:", "D:", "E:", "F:"):
        candidates.append(Path(f"{drive}/SteamLibrary/steamapps/common/Counter-Strike Global Offensive/game/csgo/cfg"))
        candidates.append(Path(f"{drive}/Games/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/cfg"))

    for c in candidates:
        try:
            if c.exists() and c.is_dir():
                return c
        except Exception:
            pass
    return None


def _read_persona_name(localconfig_path: Path) -> str:
    try:
        if localconfig_path.exists():
            txt = localconfig_path.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r'"PersonaName"\s+"([^"]+)"', txt)
            if m:
                return m.group(1).strip()
    except Exception:
        pass
    return ""


def detect_cs2_installation(custom_cs2_dir: str = "", custom_steam_dir: str = "") -> Dict[str, Any]:
    """Detecta Steam, pasta cfg do CS2 e todas as contas Steam userdata com CS2 (AppID 730)."""
    state = get_cs2_state()
    steam_dir = _find_steam_dir(custom_steam_dir or state.get("custom_steam_dir", ""))
    cs2_cfg_dir = _find_cs2_cfg_dir(steam_dir, custom_cs2_dir or state.get("custom_cs2_dir", ""))

    accounts: List[Dict[str, Any]] = []
    if steam_dir and (steam_dir / "userdata").exists():
        try:
            for acc_dir in (steam_dir / "userdata").iterdir():
                if not acc_dir.is_dir() or not acc_dir.name.isdigit():
                    continue
                cs2_local_cfg = acc_dir / "730" / "local" / "cfg"
                localconfig = acc_dir / "config" / "localconfig.vdf"
                has_cs2 = cs2_local_cfg.exists()
                mtime = 0.0
                if has_cs2:
                    for fname in ("cs2_video.txt", "cs2_user_convars_0_slot0.vcfg"):
                        f = cs2_local_cfg / fname
                        if f.exists():
                            mtime = max(mtime, f.stat().st_mtime)
                persona = _read_persona_name(localconfig)
                label = f"{persona} ({acc_dir.name})" if persona else f"Conta Steam {acc_dir.name}"
                accounts.append({
                    "account_id": acc_dir.name,
                    "persona": persona or acc_dir.name,
                    "label": label,
                    "has_cs2_cfg": has_cs2,
                    "userdata_cfg_dir": str(cs2_local_cfg),
                    "localconfig_vdf": str(localconfig),
                    "mtime": mtime,
                })
        except Exception:
            pass

    # Ordena: contas com CS2 primeiro e mais recentemente usadas no topo
    accounts.sort(key=lambda a: (a["has_cs2_cfg"], a["mtime"]), reverse=True)

    selected_id = state.get("selected_account_id", "")
    if accounts and selected_id not in {a["account_id"] for a in accounts}:
        selected_id = accounts[0]["account_id"]

    return {
        "steam_found": steam_dir is not None,
        "steam_dir": str(steam_dir) if steam_dir else "",
        "cs2_found": cs2_cfg_dir is not None,
        "cs2_cfg_dir": str(cs2_cfg_dir) if cs2_cfg_dir else "",
        "accounts": accounts,
        "selected_account_id": selected_id,
        "cs2_running": _is_process_running("cs2.exe"),
        "steam_running": _is_process_running("steam.exe"),
    }


def set_custom_cs2_path(folder_path: str) -> Dict[str, Any]:
    """Permite selecionar manualmente a pasta do CS2 ou game/csgo/cfg."""
    state = get_cs2_state()
    state["custom_cs2_dir"] = folder_path.strip()
    save_cs2_state(state)
    return detect_cs2_installation()


def set_selected_steam_account(account_id: str) -> None:
    state = get_cs2_state()
    state["selected_account_id"] = account_id
    save_cs2_state(state)


# =============================================================================
# MANIPULADORES SEGUROS DE ARQUIVOS VALVE (CFG, VCFG, CS2_VIDEO.TXT, VDF)
# =============================================================================
def _update_kv_block_file(file_path: Path, updates: Dict[str, str], root_header: str, inner_block: Optional[str] = None) -> bool:
    """
    Atualiza chaves "key" "value" em arquivos Valve KeyValues (cs2_video.txt / .vcfg)
    preservando integralmente todas as outras chaves, comentários e IDs de GPU/monitor.
    """
    if not updates:
        return False

    file_path.parent.mkdir(parents=True, exist_ok=True)
    if file_path.exists():
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    else:
        if inner_block:
            text = f'"{root_header}"\n{{\n\t"{inner_block}"\n\t{{\n\t}}\n}}\n'
        else:
            text = f'"{root_header}"\n{{\n}}\n'

    pending = dict(updates)
    lines = text.splitlines()
    new_lines: List[str] = []

    kv_re = re.compile(r'^(\s*)"([^"]+)"(\s+)"([^"]*)"(.*)$')
    for line in lines:
        m = kv_re.match(line)
        if m:
            indent, key, sep, _old_val, tail = m.groups()
            if key in pending:
                new_val = pending.pop(key)
                new_lines.append(f'{indent}"{key}"{sep}"{new_val}"{tail}')
                continue
        new_lines.append(line)

    # Insere chaves que ainda não existiam no arquivo antes do fechamento do bloco alvo
    if pending:
        insert_idx = -1
        if inner_block:
            in_block = False
            depth = 0
            for i, line in enumerate(new_lines):
                stripped = line.strip()
                if not in_block and stripped.lower() == f'"{inner_block.lower()}"':
                    in_block = True
                    continue
                if in_block:
                    if "{" in stripped:
                        depth += stripped.count("{")
                    if "}" in stripped:
                        depth -= stripped.count("}")
                        if depth <= 0:
                            insert_idx = i
                            break
        if insert_idx == -1:
            # Insere antes da última chave "}" do arquivo
            for i in range(len(new_lines) - 1, -1, -1):
                if "}" in new_lines[i]:
                    insert_idx = i
                    break

        indent = "\t\t" if inner_block else "\t"
        extra_lines = [f'{indent}"{k}"\t\t"{v}"' for k, v in pending.items()]
        if insert_idx != -1:
            new_lines = new_lines[:insert_idx] + extra_lines + new_lines[insert_idx:]
        else:
            new_lines.extend(extra_lines)

    file_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    return True


def _update_autoexec_managed_block(cs2_cfg_dir: Path, active_categories: List[str]) -> None:
    """Mantém o bloco gerenciado do Neitan no autoexec.cfg sem alterar binds existentes do usuário."""
    autoexec_path = cs2_cfg_dir / "autoexec.cfg"
    existing = autoexec_path.read_text(encoding="utf-8", errors="ignore") if autoexec_path.exists() else ""

    # Remove bloco antigo do Neitan caso exista
    pattern = re.compile(
        re.escape(AUTOEXEC_START_MARKER) + r".*?" + re.escape(AUTOEXEC_END_MARKER) + r"\s*",
        re.S,
    )
    cleaned = pattern.sub("", existing).rstrip()

    exec_lines = []
    for cat in ("crosshair", "viewmodel", "mouse", "hud_radar", "video"):
        if cat in active_categories:
            cfg_name = CATEGORY_CFG_FILES[cat].replace(".cfg", "")
            if (cs2_cfg_dir / CATEGORY_CFG_FILES[cat]).exists():
                exec_lines.append(f"exec {cfg_name}")

    if exec_lines:
        block = (
            f"{AUTOEXEC_START_MARKER}\n"
            f"// Gerenciado automaticamente pelo NeitanOtimizador PRO (ProSettings CS2)\n"
            + "\n".join(exec_lines)
            + "\nhost_writeconfig\n"
            f"{AUTOEXEC_END_MARKER}\n"
        )
        final_text = (cleaned + "\n\n" + block) if cleaned else block
    else:
        final_text = (cleaned + "\n") if cleaned else ""

    autoexec_path.write_text(final_text, encoding="utf-8")


def _update_steam_launch_options(localconfig_path: Path, launch_options: str) -> Dict[str, Any]:
    """Atualiza LaunchOptions do CS2 (AppID 730) dentro do localconfig.vdf da Steam."""
    if not localconfig_path.exists():
        return {"success": False, "error": "Arquivo localconfig.vdf da Steam não encontrado."}

    text = localconfig_path.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()

    # Localiza o bloco "apps" -> "730" { ... }
    in_apps = False
    apps_depth = 0
    in_730 = False
    depth_730 = 0
    start_730 = -1
    end_730 = -1
    launch_idx = -1
    indent_730 = "\t\t\t\t\t"

    for i, line in enumerate(lines):
        stripped = line.strip()
        if not in_apps and stripped.lower() == '"apps"':
            in_apps = True
            continue
        if in_apps and not in_730:
            if "{" in stripped:
                apps_depth += stripped.count("{")
            if "}" in stripped:
                apps_depth -= stripped.count("}")
                if apps_depth <= 0:
                    in_apps = False
                    continue
            if stripped == '"730"' and apps_depth == 1:
                in_730 = True
                start_730 = i
                continue
        elif in_730:
            if "{" in stripped:
                depth_730 += stripped.count("{")
            if depth_730 == 1:
                m = re.match(r'^(\s*)"LaunchOptions"\s+"([^"]*)"', line, re.I)
                if m:
                    launch_idx = i
                    indent_730 = m.group(1)
                elif stripped.startswith('"'):
                    lead = re.match(r"^(\s*)", line)
                    if lead:
                        indent_730 = lead.group(1)
            if "}" in stripped:
                depth_730 -= stripped.count("}")
                if depth_730 <= 0:
                    end_730 = i
                    break

    if start_730 == -1 or end_730 == -1:
        return {
            "success": False,
            "error": "Entrada do CS2 (AppID 730) não encontrada no localconfig.vdf desta conta. Abra o CS2 ao menos uma vez.",
        }

    safe_val = launch_options.replace('"', '\\"').strip()
    if launch_idx != -1:
        lines[launch_idx] = f'{indent_730}"LaunchOptions"\t\t"{safe_val}"'
    else:
        lines.insert(end_730, f'{indent_730}"LaunchOptions"\t\t"{safe_val}"')

    localconfig_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"success": True}


# =============================================================================
# BACKUP & RESTAURAÇÃO DO CS2
# =============================================================================
def _get_account_obj(install: Dict[str, Any], account_id: str = "") -> Optional[Dict[str, Any]]:
    accounts = install.get("accounts") or []
    if not accounts:
        return None
    target_id = account_id or install.get("selected_account_id", "")
    for acc in accounts:
        if acc["account_id"] == target_id:
            return acc
    return accounts[0]


def ensure_original_backup(install: Dict[str, Any], account_id: str = "", force_snapshot: bool = False) -> Dict[str, Any]:
    """Cria backup original dos arquivos do CS2 antes da primeira modificação (nunca sobrescreve o original)."""
    acc = _get_account_obj(install, account_id)
    acc_key = acc["account_id"] if acc else "default"
    orig_dir = _backup_root() / f"original_{acc_key}"

    target_dir = orig_dir
    if orig_dir.exists() and not force_snapshot:
        return {"success": True, "already_exists": True, "backup_dir": str(orig_dir)}

    if orig_dir.exists() and force_snapshot:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_dir = _backup_root() / f"snapshot_{acc_key}_{stamp}"

    target_dir.mkdir(parents=True, exist_ok=True)
    backed_up: List[str] = []

    cs2_cfg = Path(install["cs2_cfg_dir"]) if install.get("cs2_cfg_dir") else None
    if cs2_cfg and (cs2_cfg / "autoexec.cfg").exists():
        shutil.copy2(cs2_cfg / "autoexec.cfg", target_dir / "autoexec.cfg")
        backed_up.append("autoexec.cfg")

    if acc:
        ud_cfg = Path(acc["userdata_cfg_dir"])
        for fname in ("cs2_video.txt", "cs2_user_convars_0_slot0.vcfg"):
            f = ud_cfg / fname
            if f.exists():
                shutil.copy2(f, target_dir / fname)
                backed_up.append(fname)
        lc = Path(acc["localconfig_vdf"])
        if lc.exists():
            shutil.copy2(lc, target_dir / "localconfig.vdf")
            backed_up.append("localconfig.vdf")

    meta = {
        "created_at": datetime.now().strftime("%d/%m/%Y às %H:%M:%S"),
        "account_id": acc_key,
        "cs2_cfg_dir": install.get("cs2_cfg_dir", ""),
        "userdata_cfg_dir": acc["userdata_cfg_dir"] if acc else "",
        "localconfig_vdf": acc["localconfig_vdf"] if acc else "",
        "files": backed_up,
    }
    logger._write_json(target_dir / "backup_meta.json", meta)
    logger.log("ProSettings CS2", "Backup original do CS2 salvo", True, f"Arquivos: {', '.join(backed_up) or 'nenhum existente'}")
    return {"success": True, "already_exists": False, "backup_dir": str(target_dir), "files": backed_up}


def has_original_backup(install: Dict[str, Any], account_id: str = "") -> bool:
    acc = _get_account_obj(install, account_id)
    acc_key = acc["account_id"] if acc else "default"
    return (_backup_root() / f"original_{acc_key}").exists()


def restore_original_backup(account_id: str = "") -> Dict[str, Any]:
    """Restaura os arquivos originais do CS2 e limpa todos os arquivos neitan_cs2_*.cfg."""
    install = detect_cs2_installation()
    acc = _get_account_obj(install, account_id)
    acc_key = acc["account_id"] if acc else "default"
    orig_dir = _backup_root() / f"original_{acc_key}"

    restored: List[str] = []

    # Remove arquivos gerenciados do CS2
    if install.get("cs2_cfg_dir"):
        cs2_cfg = Path(install["cs2_cfg_dir"])
        for cfg_file in CATEGORY_CFG_FILES.values():
            p = cs2_cfg / cfg_file
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass
        if (orig_dir / "autoexec.cfg").exists():
            shutil.copy2(orig_dir / "autoexec.cfg", cs2_cfg / "autoexec.cfg")
            restored.append("autoexec.cfg")
        else:
            _update_autoexec_managed_block(cs2_cfg, [])
            restored.append("autoexec.cfg (bloco Neitan removido)")

    if acc and orig_dir.exists():
        ud_cfg = Path(acc["userdata_cfg_dir"])
        ud_cfg.mkdir(parents=True, exist_ok=True)
        for fname in ("cs2_video.txt", "cs2_user_convars_0_slot0.vcfg"):
            src = orig_dir / fname
            if src.exists():
                shutil.copy2(src, ud_cfg / fname)
                restored.append(fname)
        lc_src = orig_dir / "localconfig.vdf"
        if lc_src.exists() and not install.get("steam_running"):
            shutil.copy2(lc_src, Path(acc["localconfig_vdf"]))
            restored.append("localconfig.vdf")

    state = get_cs2_state()
    state["applied"] = {}
    save_cs2_state(state)

    logger.log("ProSettings CS2", "Configuração original do CS2 restaurada", True, ", ".join(restored))
    return {
        "success": True,
        "restored": restored,
        "steam_running_skip_vdf": bool(install.get("steam_running")),
    }


# =============================================================================
# APLICAÇÃO EM 1 CLIQUE (INDIVIDUAL POR CATEGORIA OU PERFIL COMPLETO)
# =============================================================================
def apply_player_category(player: Dict[str, Any], category: str, account_id: str = "") -> Dict[str, Any]:
    """
    Aplica com 1 clique UMA categoria individual de um jogador profissional no CS2 instalado:
    - 'crosshair'      -> Mira (neitan_cs2_crosshair.cfg + autoexec.cfg + cs2_user_convars_0_slot0.vcfg)
    - 'viewmodel'      -> Viewmodel (neitan_cs2_viewmodel.cfg + autoexec.cfg + cs2_user_convars_0_slot0.vcfg)
    - 'mouse'          -> Sensibilidade & Zoom (neitan_cs2_mouse.cfg + autoexec.cfg + cs2_user_convars_0_slot0.vcfg)
    - 'hud_radar'      -> HUD & Radar (neitan_cs2_hud_radar.cfg + autoexec.cfg + cs2_user_convars_0_slot0.vcfg)
    - 'video'          -> Vídeo & FPS (cs2_video.txt + neitan_cs2_video.cfg + cs2_user_convars_0_slot0.vcfg)
    - 'launch_options' -> Opções de Inicialização da Steam (localconfig.vdf)
    """
    install = detect_cs2_installation()
    acc = _get_account_obj(install, account_id)

    has_ud_cs2 = bool(acc and acc.get("has_cs2_cfg"))
    if not install["cs2_found"] and not has_ud_cs2:
        return {
            "success": False,
            "error": "CS2 não detectado automaticamente. Selecione a pasta 'game/csgo/cfg' do CS2 no botão 'Pasta do CS2'.",
        }

    # Garante backup original antes da primeira alteração
    ensure_original_backup(install, acc["account_id"] if acc else "")

    player_name = player.get("name", player.get("slug", "Pro"))
    slug = player.get("slug", "")
    cs2_cfg_dir = Path(install["cs2_cfg_dir"]) if install.get("cs2_cfg_dir") else None
    ud_cfg_dir = Path(acc["userdata_cfg_dir"]) if has_ud_cs2 else None

    applied_targets: List[str] = []
    warnings: List[str] = []
    console_cmd = ""

    if category == "launch_options":
        lo = str(player.get("launch_options") or "").strip()
        if not acc:
            return {"success": False, "error": "Nenhuma conta Steam (userdata) foi encontrada para aplicar Launch Options."}
        res = _update_steam_launch_options(Path(acc["localconfig_vdf"]), lo)
        if not res.get("success"):
            return res
        applied_targets.append("localconfig.vdf (Steam Launch Options)")
        if install.get("steam_running"):
            warnings.append(
                "A Steam está aberta: feche a Steam antes de aplicar (ou copie e cole nas Propriedades do CS2), "
                "pois a Steam pode sobrescrever o localconfig.vdf ao encerrar."
            )
    else:
        convars: Dict[str, str] = {}
        video_txt_map: Dict[str, str] = {}

        if category == "crosshair":
            convars = build_crosshair_convars(player)
        elif category == "viewmodel":
            convars = build_viewmodel_convars(player)
        elif category == "mouse":
            convars = build_mouse_convars(player)
            dpi = (player.get("mouse") or {}).get("dpi")
            hz = (player.get("mouse") or {}).get("hz")
            if dpi:
                warnings.append(f"Lembre-se de ajustar seu mouse físico para {dpi} DPI" + (f" / {hz} Hz." if hz else "."))
        elif category == "hud_radar":
            convars = build_hud_radar_convars(player)
        elif category == "video":
            video_txt_map, convars = build_video_settings(player)
        else:
            return {"success": False, "error": f"Categoria desconhecida: {category}"}

        if not convars and not video_txt_map:
            return {"success": False, "error": f"{player_name} não possui configurações de {CATEGORY_LABELS.get(category, category)} cadastradas."}

        # 1) Atualiza cs2_video.txt (somente para Vídeo, preservando IDs da GPU/monitor)
        if video_txt_map and ud_cfg_dir:
            vfile = ud_cfg_dir / "cs2_video.txt"
            _update_kv_block_file(vfile, video_txt_map, root_header="video.cfg")
            applied_targets.append("cs2_video.txt")
        elif video_txt_map and not ud_cfg_dir:
            warnings.append(
                "Pasta userdata\\730\\local\\cfg da conta Steam não encontrada — abra o CS2 ao menos uma vez para aplicar cs2_video.txt."
            )

        # 2) Atualiza cs2_user_convars_0_slot0.vcfg (efeito direto ao abrir o CS2, mesmo sem +exec autoexec)
        if convars and ud_cfg_dir:
            vcfg = ud_cfg_dir / "cs2_user_convars_0_slot0.vcfg"
            _update_kv_block_file(vcfg, convars, root_header="config", inner_block="convars")
            applied_targets.append("cs2_user_convars_0_slot0.vcfg")

        # 3) Escreve módulo neitan_cs2_<categoria>.cfg e atualiza bloco do autoexec.cfg
        if convars and cs2_cfg_dir:
            cfg_filename = CATEGORY_CFG_FILES[category]
            cfg_lines = [
                f"// NeitanOtimizador PRO — {CATEGORY_LABELS.get(category, category)} de {player_name}",
                f"// Fonte: {player.get('profile_url', 'ProSettings.net')}",
                f"// Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
                "",
            ]
            for k, v in convars.items():
                cfg_lines.append(f'{k} "{v}"')
            (cs2_cfg_dir / cfg_filename).write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")
            applied_targets.append(cfg_filename)

            state = get_cs2_state()
            active_cats = list(set(list(state.get("applied", {}).keys()) + [category]))
            _update_autoexec_managed_block(cs2_cfg_dir, active_cats)
            applied_targets.append("autoexec.cfg")
            console_cmd = f"exec {cfg_filename.replace('.cfg', '')}"

        if install.get("cs2_running"):
            if console_cmd:
                warnings.append(f"CS2 está aberto: digite '{console_cmd}' no console ou reinicie o CS2 para ativar.")
            else:
                warnings.append("CS2 está aberto: reinicie o jogo para aplicar as novas configurações de vídeo.")

    # Atualiza estado persistente de quem está ativo em cada categoria
    state = get_cs2_state()
    state.setdefault("applied", {})[category] = {
        "player": player_name,
        "slug": slug,
        "at": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }
    save_cs2_state(state)

    cat_label = CATEGORY_LABELS.get(category, category)
    logger.log(
        "ProSettings CS2",
        f"Aplicado {cat_label} de {player_name}",
        True,
        f"Arquivos atualizados: {', '.join(applied_targets)}",
    )
    return {
        "success": True,
        "category": category,
        "category_label": cat_label,
        "player": player_name,
        "targets": applied_targets,
        "console_cmd": console_cmd,
        "warnings": warnings,
    }


def apply_full_player_profile(player: Dict[str, Any], include_video: bool = True, include_launch: bool = False, account_id: str = "") -> Dict[str, Any]:
    """Aplica todas as categorias do jogador selecionado em 1 clique."""
    cats = ["crosshair", "viewmodel", "mouse", "hud_radar"]
    if include_video:
        cats.append("video")
    if include_launch and player.get("launch_options"):
        cats.append("launch_options")

    ok_cats: List[str] = []
    warnings: List[str] = []
    errors: List[str] = []

    for cat in cats:
        res = apply_player_category(player, cat, account_id=account_id)
        if res.get("success"):
            ok_cats.append(CATEGORY_LABELS.get(cat, cat))
            for w in res.get("warnings", []):
                if w not in warnings:
                    warnings.append(w)
        else:
            errors.append(f"{CATEGORY_LABELS.get(cat, cat)}: {res.get('error')}")

    return {
        "success": len(ok_cats) > 0,
        "applied_categories": ok_cats,
        "warnings": warnings,
        "errors": errors,
    }


def download_player_config_zip(player: Dict[str, Any]) -> Dict[str, Any]:
    """Baixa o arquivo .zip oficial da config do jogador hospedado no ProSettings."""
    url = player.get("config_zip_url")
    if not url:
        return {"success": False, "error": "Este jogador não possui link direto de arquivo .zip no ProSettings."}
    try:
        req = urllib.request.Request(url, headers=HTTP_HEADERS)
        with urllib.request.urlopen(req, timeout=20) as resp:
            content = resp.read()
        out_path = _zips_root() / f"{player.get('slug', 'pro')}_config.zip"
        out_path.write_bytes(content)
        logger.log("ProSettings CS2", f"Config ZIP de {player.get('name')} baixada", True, str(out_path))
        return {"success": True, "path": str(out_path), "bytes": len(content)}
    except Exception as e:
        return {"success": False, "error": str(e)}
