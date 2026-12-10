# -*- coding: utf-8 -*-
"""
NeitanOtimizador - Aba ProSettings CS2 (Top 5 Mundo & FURIA)
Visualização completa de configurações profissionais de CS2, preview de mira ao vivo
e aplicação individual em 1 clique por categoria (com backup e restauração automática).
"""

import os
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import webbrowser
from typing import Any, Callable, Dict, List, Optional, Tuple

import customtkinter as ctk

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:
    Image = None
    ImageDraw = None
    ImageFilter = None
    ImageFont = None

from src.theme import COLORS, FONTS
from src.ui.components import PageHeader, SubTabBar
from src.core.prosettings_engine import (
    CATEGORY_LABELS,
    PROSETTINGS_FURIA_FILTER_URL,
    apply_full_player_profile,
    apply_player_category,
    build_console_command_string,
    build_crosshair_convars,
    build_hud_radar_convars,
    build_mouse_convars,
    build_video_settings,
    build_viewmodel_convars,
    detect_cs2_installation,
    download_player_avatar,
    download_player_config_zip,
    get_cs2_state,
    get_player_avatar_path,
    has_original_backup,
    load_cached_prosettings,
    restore_original_backup,
    set_custom_cs2_path,
    set_selected_steam_account,
    sync_prosettings,
)

# Rótulos legíveis em português para os campos de Vídeo
VIDEO_DISPLAY_LABELS: List[Tuple[str, str]] = [
    ("resolution", "Resolução"),
    ("aspect_ratio", "Proporção"),
    ("scaling_mode", "Modo de Escala"),
    ("brightness", "Brilho"),
    ("display_mode", "Modo de Exibição"),
]

VIDEO_ADVANCED_LABELS: List[Tuple[str, str]] = [
    ("boost_player_contrast", "Aumentar Contraste de Jogadores"),
    ("wait_for_vertical_sync", "V-Sync"),
    ("nvidia_reflex_low_latency", "NVIDIA Reflex Low Latency"),
    ("nvidia_g-sync", "NVIDIA G-Sync"),
    ("max_fps", "FPS Máximo no Jogo"),
    ("multisampling_anti-aliasing_mode", "Anti-Aliasing (MSAA)"),
    ("global_shadow_quality", "Qualidade Global das Sombras"),
    ("dynamic_shadows", "Sombras Dinâmicas"),
    ("model_texture_detail", "Detalhes de Modelos / Texturas"),
    ("texture_filtering_mode", "Modo de Filtragem de Textura"),
    ("shader_detail", "Detalhes de Shaders"),
    ("particle_detail", "Detalhes de Partículas"),
    ("ambient_occlusion", "Oclusão de Ambiente"),
    ("high_dynamic_range", "HDR (High Dynamic Range)"),
    ("fidelityfx_super_resolution", "FidelityFX Super Resolution"),
]

CROSSHAIR_DISPLAY_LABELS: List[Tuple[str, str]] = [
    ("cl_crosshairstyle", "Estilo"),
    ("cl_crosshair_length", "Comprimento (px)"),
    ("cl_crosshair_thickness", "Espessura (px)"),
    ("cl_crosshair_gap", "Abertura / Gap (px)"),
    ("cl_crosshairdot", "Ponto Central (Dot)"),
    ("cl_crosshair_drawoutline", "Contorno (Outline)"),
    ("cl_crosshair_recoil", "Seguir Recoil"),
    ("cl_crosshair_t", "Estilo T"),
    ("cl_crosshair_sniper_width", "Largura Mira Sniper"),
]

RADAR_HUD_DISPLAY_LABELS: List[Tuple[str, str, str]] = [
    ("hud", "hud_scaling", "Escala do HUD"),
    ("hud", "cl_hud_color", "Cor do HUD"),
    ("radar", "cl_radar_always_centered", "Radar Centraliza Jogador"),
    ("radar", "cl_radar_rotate", "Radar Rotaciona"),
    ("radar", "cl_radar_square_with_scoreboard", "Quadrado com Placar"),
    ("radar", "cl_radar_hud_scale", "Tamanho do Radar (HUD)"),
    ("radar", "cl_radar_scale", "Zoom do Mapa no Radar"),
]


class ProSettingsCS2Page(ctk.CTkFrame):
    """Página completa do módulo ProSettings CS2 (Top 5 Mundo + FURIA Esports)."""

    def __init__(
        self,
        master,
        notify: Callable[[str, str], None],
        initial_group: str = "top5",
        initial_slug: str = "",
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.notify = notify
        self.active_group = initial_group
        self.selected_slug = initial_slug
        self.is_syncing = False
        self._avatar_cache: Dict[Tuple[str, int, bool], ctk.CTkImage] = {}
        self._avatar_fetching: set = set()

        self.cache_data: Dict[str, Any] = load_cached_prosettings()
        self.install_info: Dict[str, Any] = detect_cs2_installation()
        self.cs2_state: Dict[str, Any] = get_cs2_state()

        self._ensure_valid_selection()
        self._build_ui()

    def _get_group_slugs(self, group: str) -> List[str]:
        players = self.cache_data.get("players") or {}
        if group == "furia":
            slugs = self.cache_data.get("furia_slugs") or []
        else:
            slugs = self.cache_data.get("top5_slugs") or []
        return [s for s in slugs if s in players]

    def _ensure_valid_selection(self) -> None:
        slugs = self._get_group_slugs(self.active_group)
        if not slugs:
            other = "furia" if self.active_group == "top5" else "top5"
            other_slugs = self._get_group_slugs(other)
            if other_slugs:
                self.active_group = other
                slugs = other_slugs
        if slugs and self.selected_slug not in slugs:
            self.selected_slug = slugs[0]
        elif not slugs:
            self.selected_slug = ""

    def _build_ui(self) -> None:
        # 1. Cabeçalho da Página
        PageHeader(
            self,
            icon_text="🎯",
            kicker="ProSettings.net · Top 5 Mundo & FURIA Esports",
            title="ProSettings CS2 — Configs Profissionais em 1 Clique",
            subtitle=(
                "Explore as configurações de vídeo, mira, viewmodel, sensibilidade, HUD/radar e launch options "
                "e aplique cada item individualmente direto no seu CS2."
            ),
            right_badge_text="TOP 5 + FURIA · 1-CLIQUE",
        ).pack(fill="x", pady=(0, 12))

        # 2. Barra de Status do CS2 Instalado + Sincronização + Restauração
        self._build_cs2_toolbar()

        # 3. Faixa Resumo: Mix Ativo no seu CS2
        self.active_mix_container = ctk.CTkFrame(self, fg_color="transparent")
        self.active_mix_container.pack(fill="x", pady=(0, 10))
        self._render_active_mix_bar()

        # 4. Barra de Seleção de Grupo (Top 5 Mundo vs FURIA)
        top5_n = len(self._get_group_slugs("top5"))
        furia_n = len(self._get_group_slugs("furia"))
        self.group_tabs = SubTabBar(
            self,
            tabs=[
                ("top5", f"🏆  Top 5 CS2 (ProSettings · {top5_n})"),
                ("furia", f"🐆  FURIA Esports ({furia_n} Jogadores)"),
            ],
            on_select=self._on_group_change,
            initial=self.active_group,
        )
        self.group_tabs.pack(fill="x", pady=(0, 10))

        # 5. Barra de Progresso de Sincronização (oculta quando ociosa)
        self.sync_bar_frame = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["accent_border"],
        )
        self.sync_status_lbl = ctk.CTkLabel(
            self.sync_bar_frame,
            text="",
            font=FONTS["small"],
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.sync_status_lbl.pack(fill="x", padx=14, pady=(8, 4))
        self.sync_progress = ctk.CTkProgressBar(
            self.sync_bar_frame,
            height=8,
            fg_color=COLORS["bg_surface"],
            progress_color=COLORS["accent_primary"],
        )
        self.sync_progress.pack(fill="x", padx=14, pady=(0, 10))
        self.sync_progress.set(0.0)

        # 6. Grade de Cards dos 5 Jogadores do Grupo Selecionado
        self.roster_container = ctk.CTkFrame(self, fg_color="transparent")
        self.roster_container.pack(fill="x", pady=(0, 12))

        # 7. Painel de Detalhes & Aplicação Individual do Jogador Selecionado
        self.detail_container = ctk.CTkFrame(self, fg_color="transparent")
        self.detail_container.pack(fill="both", expand=True)

        self._render_roster_cards()
        self._render_player_detail()

    # =========================================================================
    # BARRA SUPERIOR: DETECÇÃO CS2, CONTA STEAM, SYNC E BACKUP
    # =========================================================================
    def _build_cs2_toolbar(self) -> None:
        self.toolbar_frame = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=COLORS["border_accent"],
        )
        self.toolbar_frame.pack(fill="x", pady=(0, 10))
        self._render_toolbar_contents()

    def _render_toolbar_contents(self) -> None:
        for w in self.toolbar_frame.winfo_children():
            w.destroy()

        row_top = ctk.CTkFrame(self.toolbar_frame, fg_color="transparent")
        row_top.pack(fill="x", padx=16, pady=(12, 8))

        # Esquerda: Status de Detecção do CS2
        info_col = ctk.CTkFrame(row_top, fg_color="transparent")
        info_col.pack(side="left", fill="x", expand=True)

        cs2_ok = self.install_info.get("cs2_found")
        acc_list = self.install_info.get("accounts") or []
        status_txt = "● CS2 DETECTADO E PRONTO PARA 1-CLIQUE" if cs2_ok else "⚠ CS2 NÃO DETECTADO AUTOMATICAMENTE"
        status_col = COLORS["ok"] if cs2_ok else COLORS["warn"]
        ctk.CTkLabel(
            info_col,
            text=status_txt,
            font=FONTS["kicker"],
            text_color=status_col,
            anchor="w",
        ).pack(fill="x")

        path_txt = (
            self.install_info.get("cs2_cfg_dir")
            if cs2_ok
            else "Clique em 'Pasta do CS2' para apontar para ...\\Counter-Strike Global Offensive\\game\\csgo\\cfg"
        )
        ctk.CTkLabel(
            info_col,
            text=path_txt,
            font=FONTS["small"],
            text_color=COLORS["text_secondary"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Aviso discreto se CS2 ou Steam estiver aberto
        proc_notes = []
        if self.install_info.get("cs2_running"):
            proc_notes.append("🎮 CS2 aberto (use 'exec' no console ou reinicie após aplicar)")
        if self.install_info.get("steam_running"):
            proc_notes.append("💨 Steam aberta (feche a Steam antes de alterar Launch Options)")
        synced_at = self.cache_data.get("synced_at")
        if synced_at:
            proc_notes.append(f"🕒 Última sincronização ProSettings: {synced_at}")
        if proc_notes:
            ctk.CTkLabel(
                info_col,
                text="   ·   ".join(proc_notes),
                font=("Segoe UI", 11),
                text_color=COLORS["text_muted"],
                anchor="w",
            ).pack(fill="x", pady=(3, 0))

        # Direita: Botões de Controle
        btns = ctk.CTkFrame(row_top, fg_color="transparent")
        btns.pack(side="right", padx=(10, 0))

        self.sync_btn = ctk.CTkButton(
            btns,
            text="🔄 Atualizar do ProSettings",
            height=36,
            width=195,
            fg_color=COLORS["accent_primary"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["accent_text"],
            text_color_disabled=COLORS["accent_text_disabled"],
            font=FONTS["body_bold"],
            command=self._start_sync_bg,
        )
        self.sync_btn.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btns,
            text="📂 Pasta do CS2",
            height=36,
            width=128,
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            font=FONTS["small"],
            command=self._choose_cs2_folder,
        ).pack(side="left", padx=(0, 6))

        has_bkp = has_original_backup(self.install_info, self.install_info.get("selected_account_id", ""))
        ctk.CTkButton(
            btns,
            text="↩️ Restaurar Original",
            height=36,
            width=155,
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["warn_hover"] if has_bkp else COLORS["btn_secondary"],
            border_width=1,
            border_color=COLORS["accent_border"] if has_bkp else COLORS["border"],
            text_color=COLORS["text_primary"] if has_bkp else COLORS["text_muted"],
            text_color_disabled=COLORS["text_muted"],
            state="normal" if has_bkp else "disabled",
            font=FONTS["small"],
            command=self._handle_restore_backup,
        ).pack(side="left")

        # Linha secundária: Seletor de Conta Steam (userdata) se existir
        if acc_list:
            row_acc = ctk.CTkFrame(self.toolbar_frame, fg_color=COLORS["bg_surface"], corner_radius=8)
            row_acc.pack(fill="x", padx=16, pady=(0, 12))

            ctk.CTkLabel(
                row_acc,
                text="👤 Conta Steam (userdata / cs2_video.txt):",
                font=FONTS["small"],
                text_color=COLORS["text_secondary"],
            ).pack(side="left", padx=(12, 8), pady=6)

            label_to_id = {a["label"]: a["account_id"] for a in acc_list}
            labels = list(label_to_id.keys())
            sel_id = self.install_info.get("selected_account_id", "")
            current_label = next((a["label"] for a in acc_list if a["account_id"] == sel_id), labels[0])

            def on_acc_pick(chosen_label: str) -> None:
                aid = label_to_id.get(chosen_label, "")
                if aid:
                    set_selected_steam_account(aid)
                    self.install_info = detect_cs2_installation()
                    self._render_toolbar_contents()
                    self.notify(f"✓ Conta Steam selecionada: {chosen_label}", "ok")

            opt = ctk.CTkOptionMenu(
                row_acc,
                values=labels,
                fg_color=COLORS["bg_card"],
                button_color=COLORS["dropdown_btn"],
                button_hover_color=COLORS["dropdown_btn_hover"],
                text_color=COLORS["text_primary"],
                dropdown_fg_color=COLORS["bg_card"],
                dropdown_hover_color=COLORS["bg_card_hover"],
                dropdown_text_color=COLORS["text_primary"],
                font=FONTS["small"],
                width=270,
                height=30,
                command=on_acc_pick,
            )
            opt.set(current_label)
            opt.pack(side="left", pady=6)

            ctk.CTkButton(
                row_acc,
                text="🔍 Re-detectar",
                width=112,
                height=28,
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                text_color=COLORS["text_primary"],
                border_width=1,
                border_color=COLORS["border"],
                font=("Segoe UI", 11),
                command=self._redetect_cs2,
            ).pack(side="right", padx=10, pady=6)

    # =========================================================================
    # FAIXA RESUMO: CONFIGS APLICADAS POR CATEGORIA (MIX DE PROS)
    # =========================================================================
    def _render_active_mix_bar(self) -> None:
        for w in self.active_mix_container.winfo_children():
            w.destroy()

        applied = self.cs2_state.get("applied") or {}
        if not applied:
            return

        bar = ctk.CTkFrame(
            self.active_mix_container,
            fg_color=COLORS["ok_bg"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["ok"],
        )
        bar.pack(fill="x")

        parts = []
        icons = {
            "crosshair": "🎯 Mira",
            "viewmodel": "🔫 Viewmodel",
            "mouse": "🖱️ Mouse",
            "hud_radar": "🗺️ HUD/Radar",
            "video": "🖥️ Vídeo",
            "launch_options": "🚀 Launch",
        }
        for key, label in icons.items():
            if key in applied:
                parts.append(f"{label}: {applied[key].get('player', '')}")

        if parts:
            ctk.CTkLabel(
                bar,
                text="✓ ATIVO NO SEU CS2 AGORA  →   " + "   |   ".join(parts),
                font=("Segoe UI", 12, "bold"),
                text_color=COLORS["ok_text"],
                anchor="w",
            ).pack(fill="x", padx=14, pady=8)

    # =========================================================================
    # RENDERIZADOR DE FOTO DE PERFIL (ESTILO ESPORTS CARD · PIL + CTKIMAGE)
    # =========================================================================
    @staticmethod
    def _hex_to_rgb(hex_color: str, fallback: Tuple[int, int, int] = (38, 38, 46)) -> Tuple[int, int, int]:
        h = str(hex_color or "").lstrip("#")
        if len(h) == 6:
            try:
                return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
            except Exception:
                pass
        return fallback

    def _get_avatar_image(
        self,
        slug: str,
        display_name: str,
        size: int,
        selected: bool = False,
        avatar_url: str = "",
    ) -> Optional[ctk.CTkImage]:
        if Image is None or ImageDraw is None:
            return None

        cache_key = (slug, size, selected)
        if cache_key in self._avatar_cache:
            return self._avatar_cache[cache_key]

        avatar_path = get_player_avatar_path(slug)
        if avatar_path is None and avatar_url and slug not in self._avatar_fetching:
            self._avatar_fetching.add(slug)

            def _bg_fetch(s: str = slug, u: str = avatar_url) -> None:
                got = download_player_avatar(s, u, force=False)
                self._avatar_fetching.discard(s)
                if got and self.winfo_exists():
                    # Limpa entradas antigas desse slug para recarregar com a foto real
                    for k in [k for k in self._avatar_cache if k[0] == s]:
                        self._avatar_cache.pop(k, None)
                    self.after(0, self._refresh_after_avatar_download)

            threading.Thread(target=_bg_fetch, daemon=True).start()

        s2 = size * 2  # Supersampling 2x para bordas e curvas nítidas
        radius = max(10, int(s2 * 0.16))

        top_rgb = self._hex_to_rgb(COLORS["accent_dark"] if selected else COLORS["bg_card_hover"])
        bot_rgb = self._hex_to_rgb(COLORS["bg_main"])
        accent_rgb = self._hex_to_rgb(COLORS["accent_primary"])
        border_rgb = accent_rgb if selected else self._hex_to_rgb(COLORS["border"])

        # Fundo com gradiente vertical suave
        bg = Image.new("RGBA", (s2, s2), bot_rgb + (255,))
        draw_bg = ImageDraw.Draw(bg)
        for y in range(s2):
            t = y / max(1, s2 - 1)
            r = int(top_rgb[0] * (1 - t) + bot_rgb[0] * t)
            g = int(top_rgb[1] * (1 - t) + bot_rgb[1] * t)
            b = int(top_rgb[2] * (1 - t) + bot_rgb[2] * t)
            draw_bg.line([(0, y), (s2, y)], fill=(r, g, b, 255))

        # Brilho radial suave (sem anéis marcados) atrás do jogador no tema Âmbar
        glow = Image.new("RGBA", (s2, s2), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        cx, cy = s2 // 2, int(s2 * 0.42)
        rad = int(s2 * 0.36)
        glow_alpha = 95 if selected else 38
        gdraw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=accent_rgb + (glow_alpha,))
        if ImageFilter is not None:
            glow = glow.filter(ImageFilter.GaussianBlur(radius=max(8, int(s2 * 0.16))))
        bg = Image.alpha_composite(bg, glow)

        # Foto real do jogador (ancorada na base central como card esports)
        loaded_photo = False
        if avatar_path is not None:
            try:
                with Image.open(avatar_path) as raw_im:
                    im = raw_im.convert("RGBA")
                    # Corta margens completamente transparentes se houver
                    bbox = im.getbbox()
                    if bbox:
                        im = im.crop(bbox)
                    pad_x = max(6, int(s2 * 0.05))
                    pad_top = max(8, int(s2 * 0.06))
                    max_w = s2 - pad_x * 2
                    max_h = s2 - pad_top
                    scale = min(max_w / max(1, im.width), max_h / max(1, im.height))
                    nw = max(1, int(im.width * scale))
                    nh = max(1, int(im.height * scale))
                    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
                    px = (s2 - nw) // 2
                    py = (s2 - nh) if nh >= nw * 0.8 else (s2 - nh) // 2
                    bg.alpha_composite(im, (px, py))
                    loaded_photo = True
            except Exception:
                loaded_photo = False

        # Fallback elegante com iniciais caso a foto ainda não exista offline
        if not loaded_photo:
            initials = "".join(ch for ch in (display_name or slug)[:2].upper() if ch.isalnum()) or "CS"
            tdraw = ImageDraw.Draw(bg)
            try:
                font = ImageFont.truetype("segoeuib.ttf", int(s2 * 0.34))
            except Exception:
                font = ImageFont.load_default()
            bbox = tdraw.textbbox((0, 0), initials, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            tdraw.text(
                ((s2 - tw) // 2, (s2 - th) // 2 - bbox[1]),
                initials,
                fill=self._hex_to_rgb(COLORS["accent_bright"]) + (255,),
                font=font,
            )

        # Máscara de cantos arredondados
        mask = Image.new("L", (s2, s2), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, s2 - 1, s2 - 1), radius=radius, fill=255)
        out = Image.new("RGBA", (s2, s2), (0, 0, 0, 0))
        out.paste(bg, (0, 0), mask)

        # Moldura externa nítida
        b_width = 4 if selected else 2
        ImageDraw.Draw(out).rounded_rectangle(
            (b_width // 2, b_width // 2, s2 - 1 - b_width // 2, s2 - 1 - b_width // 2),
            radius=radius,
            outline=border_rgb + (255,),
            width=b_width,
        )

        final_pil = out.resize((size, size), Image.Resampling.LANCZOS)
        ctk_img = ctk.CTkImage(light_image=final_pil, dark_image=final_pil, size=(size, size))
        self._avatar_cache[cache_key] = ctk_img
        return ctk_img

    def _refresh_after_avatar_download(self) -> None:
        if not self.winfo_exists():
            return
        self._render_roster_cards()
        self._render_player_detail()

    # =========================================================================
    # SELETOR DOS 5 JOGADORES DO GRUPO (CARDS COMPACTOS COM FOTO)
    # =========================================================================
    def _on_group_change(self, group_id: str) -> None:
        self.active_group = group_id
        self._ensure_valid_selection()
        self._render_roster_cards()
        self._render_player_detail()

    def _select_player(self, slug: str) -> None:
        self.selected_slug = slug
        self._render_roster_cards()
        self._render_player_detail()

    def _render_roster_cards(self) -> None:
        for w in self.roster_container.winfo_children():
            w.destroy()

        slugs = self._get_group_slugs(self.active_group)
        players = self.cache_data.get("players") or {}

        if not slugs:
            empty = ctk.CTkFrame(
                self.roster_container,
                fg_color=COLORS["bg_card"],
                corner_radius=12,
                border_width=1,
                border_color=COLORS["border"],
            )
            empty.pack(fill="x", pady=6)
            ctk.CTkLabel(
                empty,
                text="Nenhum perfil em cache ainda. Clique em '🔄 Atualizar do ProSettings' acima para baixar os Top 5 + FURIA.",
                font=FONTS["body"],
                text_color=COLORS["text_secondary"],
            ).pack(padx=18, pady=20)
            return

        grid = ctk.CTkFrame(self.roster_container, fg_color="transparent")
        grid.pack(fill="x")
        for idx, slug in enumerate(slugs):
            grid.grid_columnconfigure(idx, weight=1, uniform="roster_col")
            p = players.get(slug) or {}
            is_sel = slug == self.selected_slug

            card = ctk.CTkFrame(
                grid,
                fg_color=COLORS["bg_card_alt"] if is_sel else COLORS["bg_card"],
                corner_radius=12,
                border_width=2 if is_sel else 1,
                border_color=COLORS["accent_primary"] if is_sel else COLORS["border"],
                cursor="hand2",
            )
            card.grid(row=0, column=idx, padx=4, sticky="nsew")

            rank_badge = f"TOP #{idx + 1}" if self.active_group == "top5" else f"FURIA #{idx + 1}"
            role_txt = p.get("role") or ""
            kicker_txt = f"{rank_badge} · {role_txt}" if role_txt else rank_badge

            lbl_k = ctk.CTkLabel(
                card,
                text=kicker_txt.upper(),
                font=("Segoe UI", 10, "bold"),
                text_color=COLORS["accent_bright"] if is_sel else COLORS["text_muted"],
                anchor="center",
            )
            lbl_k.pack(fill="x", padx=10, pady=(10, 6))

            # Foto oficial do jogador
            clickable_widgets = [card, lbl_k]
            avatar_img = self._get_avatar_image(
                slug,
                p.get("name", slug),
                size=86,
                selected=is_sel,
                avatar_url=p.get("avatar_url", ""),
            )
            if avatar_img is not None:
                lbl_pic = ctk.CTkLabel(card, text="", image=avatar_img, cursor="hand2")
                lbl_pic.pack(pady=(0, 6))
                clickable_widgets.append(lbl_pic)

            lbl_n = ctk.CTkLabel(
                card,
                text=p.get("name", slug),
                font=("Segoe UI", 16, "bold"),
                text_color=COLORS["text_primary"],
                anchor="center",
            )
            lbl_n.pack(fill="x", padx=10, pady=(0, 1))

            team_line = p.get("team", "") or "CS2 Pro"
            lbl_t = ctk.CTkLabel(
                card,
                text=team_line,
                font=("Segoe UI", 11),
                text_color=COLORS["text_secondary"],
                anchor="center",
            )
            lbl_t.pack(fill="x", padx=10)

            ms = p.get("mouse") or {}
            vid = p.get("video") or {}
            edpi = ms.get("edpi", "--")
            res = vid.get("resolution", "--")
            ar = vid.get("aspect_ratio", "")
            lbl_s = ctk.CTkLabel(
                card,
                text=f"eDPI {edpi} · {res} {ar}".strip(),
                font=("Consolas", 10),
                text_color=COLORS["accent_bright"] if is_sel else COLORS["text_muted"],
                anchor="center",
            )
            lbl_s.pack(fill="x", padx=8, pady=(4, 8))

            btn = ctk.CTkButton(
                card,
                text="✓ Selecionado" if is_sel else "Ver Configs",
                height=30,
                corner_radius=7,
                fg_color=COLORS["accent_primary"] if is_sel else COLORS["btn_secondary"],
                hover_color=COLORS["accent_hover"] if is_sel else COLORS["btn_secondary_hover"],
                text_color=COLORS["accent_text"] if is_sel else COLORS["text_primary"],
                border_width=0 if is_sel else 1,
                border_color=COLORS["border"],
                font=("Segoe UI", 11, "bold"),
                command=lambda s=slug: self._select_player(s),
            )
            btn.pack(fill="x", padx=10, pady=(0, 10))

            clickable_widgets.extend([lbl_n, lbl_t, lbl_s])
            for w in clickable_widgets:
                w.bind("<Button-1>", lambda _e, s=slug: self._select_player(s))

    # =========================================================================
    # PAINEL DETALHADO DO JOGADOR + BOTÕES DE APLICAÇÃO INDIVIDUAL (1 CLIQUE)
    # =========================================================================
    def _render_player_detail(self) -> None:
        for w in self.detail_container.winfo_children():
            w.destroy()

        players = self.cache_data.get("players") or {}
        player = players.get(self.selected_slug)
        if not player:
            return

        # 1. Banner de Identidade do Jogador (com Foto Oficial em Destaque) + Ações Completas
        hero = ctk.CTkFrame(
            self.detail_container,
            fg_color=COLORS["bg_card_alt"],
            corner_radius=12,
            border_width=1,
            border_color=COLORS["accent_border"],
        )
        hero.pack(fill="x", pady=(0, 12))

        h_inner = ctk.CTkFrame(hero, fg_color="transparent")
        h_inner.pack(fill="x", padx=18, pady=14)

        # Foto Grande do Perfil no Banner Principal
        hero_avatar = self._get_avatar_image(
            player.get("slug", self.selected_slug),
            player.get("name", ""),
            size=104,
            selected=True,
            avatar_url=player.get("avatar_url", ""),
        )
        if hero_avatar is not None:
            ctk.CTkLabel(h_inner, text="", image=hero_avatar).pack(side="left", padx=(0, 16))

        left_h = ctk.CTkFrame(h_inner, fg_color="transparent")
        left_h.pack(side="left", fill="x", expand=True)

        real_name = player.get("real_name") or ""
        title_str = f"{player.get('name', '')}  —  {real_name}" if real_name else player.get("name", "")
        meta_parts = [x for x in [player.get("team"), player.get("role"), player.get("country")] if x]
        if player.get("last_updated"):
            meta_parts.append(f"Atualizado no site: {player['last_updated']}")

        ctk.CTkLabel(
            left_h,
            text="PERFIL PROFISSIONAL IMPORTADO DO PROSETTINGS.NET",
            font=FONTS["kicker"],
            text_color=COLORS["accent_bright"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            left_h,
            text=title_str,
            font=FONTS["title_lg"],
            text_color=COLORS["text_primary"],
            anchor="w",
        ).pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(
            left_h,
            text="  ·  ".join(meta_parts),
            font=FONTS["small"],
            text_color=COLORS["text_secondary"],
            anchor="w",
        ).pack(fill="x")

        right_h = ctk.CTkFrame(h_inner, fg_color="transparent")
        right_h.pack(side="right", padx=(12, 0))

        ctk.CTkButton(
            right_h,
            text="⚡ Aplicar Tudo no CS2",
            height=38,
            width=190,
            fg_color=COLORS["accent_primary"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["accent_text"],
            font=FONTS["body_bold"],
            command=lambda p=player: self._handle_apply_all(p),
        ).pack(side="left", padx=(0, 6))

        if player.get("config_zip_url"):
            ctk.CTkButton(
                right_h,
                text="📦 Baixar .ZIP",
                height=38,
                width=118,
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                text_color=COLORS["text_primary"],
                border_width=1,
                border_color=COLORS["border"],
                font=FONTS["small"],
                command=lambda p=player: self._handle_download_zip(p),
            ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            right_h,
            text="🌐 ProSettings",
            height=38,
            width=120,
            fg_color=COLORS["btn_secondary"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["border"],
            font=FONTS["small"],
            command=lambda url=player.get("profile_url", PROSETTINGS_FURIA_FILTER_URL): webbrowser.open(url),
        ).pack(side="left")

        # 2. Grade 2x2: MIRA | MOUSE   e   VIEWMODEL | HUD & RADAR
        row1 = ctk.CTkFrame(self.detail_container, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 10))
        row1.grid_columnconfigure(0, weight=1, uniform="cat_col")
        row1.grid_columnconfigure(1, weight=1, uniform="cat_col")

        self._build_crosshair_card(row1, player).grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        self._build_mouse_card(row1, player).grid(row=0, column=1, padx=(6, 0), sticky="nsew")

        row2 = ctk.CTkFrame(self.detail_container, fg_color="transparent")
        row2.pack(fill="x", pady=(0, 10))
        row2.grid_columnconfigure(0, weight=1, uniform="cat_col")
        row2.grid_columnconfigure(1, weight=1, uniform="cat_col")

        self._build_viewmodel_card(row2, player).grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        self._build_hud_radar_card(row2, player).grid(row=0, column=1, padx=(6, 0), sticky="nsew")

        # 3. Seção Largura Total: VÍDEO & OTIMIZAÇÃO DE FPS
        self._build_video_card(self.detail_container, player).pack(fill="x", pady=(0, 10))

        # 4. Linha Inferior: LAUNCH OPTIONS + GEAR / MONITOR / GPU
        row3 = ctk.CTkFrame(self.detail_container, fg_color="transparent")
        row3.pack(fill="x", pady=(0, 6))
        row3.grid_columnconfigure(0, weight=1, uniform="bot_col")
        row3.grid_columnconfigure(1, weight=1, uniform="bot_col")

        self._build_launch_options_card(row3, player).grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        self._build_hardware_card(row3, player).grid(row=0, column=1, padx=(6, 0), sticky="nsew")

    # -------------------------------------------------------------------------
    # HELPER DE CARD INDIVIDUAL COM BOTÃO 1-CLIQUE E COPIAR
    # -------------------------------------------------------------------------
    def _create_category_card(
        self,
        parent,
        icon: str,
        title: str,
        subtitle: str,
        category_id: str,
        player: Dict[str, Any],
        apply_btn_text: str,
        copy_text: str = "",
        can_apply: bool = True,
    ) -> Tuple[ctk.CTkFrame, ctk.CTkFrame]:
        applied_info = (self.cs2_state.get("applied") or {}).get(category_id)
        is_this_active = bool(applied_info and applied_info.get("slug") == player.get("slug"))

        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS["bg_card"],
            corner_radius=12,
            border_width=2 if is_this_active else 1,
            border_color=COLORS["ok"] if is_this_active else COLORS["border"],
        )

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 8))

        title_col = ctk.CTkFrame(head, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)

        title_row = ctk.CTkFrame(title_col, fg_color="transparent")
        title_row.pack(fill="x")
        ctk.CTkLabel(
            title_row,
            text=f"{icon}  {title}",
            font=FONTS["title_sm"],
            text_color=COLORS["text_primary"],
            anchor="w",
        ).pack(side="left")

        if is_this_active:
            ctk.CTkLabel(
                title_row,
                text="  ✓ APLICADO",
                font=("Segoe UI", 11, "bold"),
                text_color=COLORS["ok"],
            ).pack(side="left", padx=(6, 0))

        ctk.CTkLabel(
            title_col,
            text=subtitle,
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x")

        act_col = ctk.CTkFrame(head, fg_color="transparent")
        act_col.pack(side="right", padx=(8, 0))

        if copy_text:
            ctk.CTkButton(
                act_col,
                text="📋 Copiar",
                height=32,
                width=86,
                fg_color=COLORS["btn_secondary"],
                hover_color=COLORS["btn_secondary_hover"],
                text_color=COLORS["text_primary"],
                border_width=1,
                border_color=COLORS["border"],
                font=("Segoe UI", 11, "bold"),
                command=lambda txt=copy_text, lbl=title: self._copy_to_clipboard(txt, lbl),
            ).pack(side="left", padx=(0, 6))

        if can_apply:
            ctk.CTkButton(
                act_col,
                text=apply_btn_text,
                height=32,
                width=155,
                fg_color=COLORS["ok_bg"] if is_this_active else COLORS["accent_primary"],
                hover_color=COLORS["ok_hover"] if is_this_active else COLORS["accent_hover"],
                border_width=1 if is_this_active else 0,
                border_color=COLORS["ok"] if is_this_active else COLORS["accent_primary"],
                text_color=COLORS["ok_text"] if is_this_active else COLORS["accent_text"],
                font=("Segoe UI", 11, "bold"),
                command=lambda p=player, c=category_id: self._handle_apply_category(p, c),
            ).pack(side="left")

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        return card, body

    def _add_kv_rows(self, parent, rows: List[Tuple[str, str]], highlight_vals: Optional[set] = None) -> None:
        highlight_vals = highlight_vals or set()
        for idx, (k, v) in enumerate(rows):
            bg = COLORS["bg_surface"] if idx % 2 == 0 else "transparent"
            r = ctk.CTkFrame(parent, fg_color=bg, corner_radius=6)
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(
                r,
                text=k,
                font=FONTS["small"],
                text_color=COLORS["text_secondary"],
                anchor="w",
            ).pack(side="left", padx=10, pady=4)

            val_col = COLORS["text_primary"]
            low = v.lower()
            if k in highlight_vals:
                val_col = COLORS["accent_bright"]
            elif low in ("enabled", "yes", "all", "enabled + boost"):
                val_col = COLORS["ok"]
            elif low in ("disabled", "none", "disabled (highest quality)"):
                val_col = COLORS["text_muted"]

            ctk.CTkLabel(
                r,
                text=v,
                font=("Consolas", 12, "bold"),
                text_color=val_col,
                anchor="e",
            ).pack(side="right", padx=10, pady=4)

    # -------------------------------------------------------------------------
    # CARD 1: MIRA (CROSSHAIR) + PREVIEW VISUAL EM CANVAS
    # -------------------------------------------------------------------------
    def _build_crosshair_card(self, parent, player: Dict[str, Any]) -> ctk.CTkFrame:
        ch = player.get("crosshair") or {}
        convars = build_crosshair_convars(player)
        cmd_str = build_console_command_string(convars)
        match_note = player.get("crosshair_match_info") or "Aplica em neitan_cs2_crosshair.cfg + convars do CS2"

        card, body = self._create_category_card(
            parent,
            icon="🎯",
            title="Mira (Crosshair)",
            subtitle=match_note[:72],
            category_id="crosshair",
            player=player,
            apply_btn_text="⚡ Aplicar Só a Mira",
            copy_text=cmd_str,
            can_apply=bool(convars),
        )

        # Preview Visual da Mira em Canvas
        prev_box = ctk.CTkFrame(body, fg_color=COLORS["canvas_frame"], corner_radius=8, border_width=1, border_color=COLORS["border"])
        prev_box.pack(fill="x", pady=(0, 8))

        canvas = tk.Canvas(prev_box, width=320, height=78, bg=COLORS["canvas_bg"], highlightthickness=0)
        canvas.pack(fill="x", padx=4, pady=4)
        canvas.bind("<Configure>", lambda e, c=canvas, data=ch: self._draw_crosshair_preview(c, data, e.width, e.height))
        self._draw_crosshair_preview(canvas, ch, 380, 78)

        r = ch.get("cl_crosshaircolor_r", "0")
        g = ch.get("cl_crosshaircolor_g", "255")
        b = ch.get("cl_crosshaircolor_b", "0")
        a = ch.get("cl_crosshaircolor_a", "255")

        rows: List[Tuple[str, str]] = []
        for field, label in CROSSHAIR_DISPLAY_LABELS:
            if field in ch and ch[field] != "":
                rows.append((label, str(ch[field])))
        rows.append(("Cor RGBA", f"RGB({r}, {g}, {b}) · Opacidade {a}"))
        self._add_kv_rows(body, rows)
        return card

    def _draw_crosshair_preview(self, canvas: tk.Canvas, ch: Dict[str, Any], width: int = 380, height: int = 78) -> None:
        """Renderiza visualmente a mira do jogador (tamanho, espessura, gap, dot, outline, cor RGB)."""
        canvas.delete("all")
        w = max(120, int(width))
        h = max(60, int(height))
        cx, cy = w / 2.0, h / 2.0
        for x in range(0, w + 24, 24):
            canvas.create_line(x, 0, x, h, fill=COLORS["canvas_grid"])
        for y in range(0, h + 24, 24):
            canvas.create_line(0, y, w, y, fill=COLORS["canvas_grid"])

        def num(key: str, default: float) -> float:
            try:
                return float(str(ch.get(key, default)).replace(",", "."))
            except Exception:
                return default

        r = max(0, min(255, int(num("cl_crosshaircolor_r", 0))))
        g = max(0, min(255, int(num("cl_crosshaircolor_g", 255))))
        b = max(0, min(255, int(num("cl_crosshaircolor_b", 144))))
        color_hex = f"#{r:02x}{g:02x}{b:02x}"

        scale = 3.0
        length = max(2.0, num("cl_crosshair_length", 2.0) * scale)
        thick = max(2.0, num("cl_crosshair_thickness", 1.5) * scale * 0.85)
        gap = max(0.0, (num("cl_crosshair_gap", 1.0) + 1.0) * scale)
        has_dot = str(ch.get("cl_crosshairdot", "No")).strip().lower() in ("yes", "1", "true")
        has_outline = str(ch.get("cl_crosshair_drawoutline", "No")).strip().lower() in ("yes", "1", "true")
        is_t = str(ch.get("cl_crosshair_t", "No")).strip().lower() in ("yes", "1", "true")

        half_t = thick / 2.0
        rects = [
            # Esquerda
            (cx - gap - length, cy - half_t, cx - gap, cy + half_t),
            # Direita
            (cx + gap, cy - half_t, cx + gap + length, cy + half_t),
            # Baixo
            (cx - half_t, cy + gap, cx + half_t, cy + gap + length),
        ]
        if not is_t:
            # Cima
            rects.append((cx - half_t, cy - gap - length, cx + half_t, cy - gap))
        if has_dot:
            rects.append((cx - half_t, cy - half_t, cx + half_t, cy + half_t))

        outline_col = "#000000" if has_outline else ""
        outline_w = 1 if has_outline else 0
        for x1, y1, x2, y2 in rects:
            canvas.create_rectangle(x1, y1, x2, y2, fill=color_hex, outline=outline_col, width=outline_w)

        canvas.create_text(
            12,
            14,
            text="PREVIEW DA MIRA (3×)",
            fill=COLORS["text_muted"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )

    # -------------------------------------------------------------------------
    # CARD 2: MOUSE & SENSIBILIDADE
    # -------------------------------------------------------------------------
    def _build_mouse_card(self, parent, player: Dict[str, Any]) -> ctk.CTkFrame:
        ms = player.get("mouse") or {}
        convars = build_mouse_convars(player)
        cmd_str = build_console_command_string(convars)

        card, body = self._create_category_card(
            parent,
            icon="🖱️",
            title="Mouse & Sensibilidade",
            subtitle="Aplica sensitivity & zoom_sensitivity_ratio no CS2",
            category_id="mouse",
            player=player,
            apply_btn_text="⚡ Aplicar Sensibilidade",
            copy_text=cmd_str,
            can_apply=bool(convars),
        )

        # Mini KPIs destacados: DPI | Sens | eDPI
        kpi_row = ctk.CTkFrame(body, fg_color="transparent")
        kpi_row.pack(fill="x", pady=(0, 8))
        for i, (lbl, val) in enumerate([
            ("DPI", ms.get("dpi", "--")),
            ("SENSIBILIDADE", ms.get("sensitivity", "--")),
            ("eDPI", ms.get("edpi", "--")),
        ]):
            kpi_row.grid_columnconfigure(i, weight=1, uniform="ms_kpi")
            box = ctk.CTkFrame(kpi_row, fg_color=COLORS["bg_surface"], corner_radius=8, border_width=1, border_color=COLORS["border"])
            box.grid(row=0, column=i, padx=3, sticky="nsew")
            ctk.CTkLabel(box, text=lbl, font=("Segoe UI", 11, "bold"), text_color=COLORS["text_muted"]).pack(pady=(6, 0))
            ctk.CTkLabel(
                box,
                text=str(val),
                font=("Consolas", 18, "bold"),
                text_color=COLORS["accent_bright"] if lbl == "eDPI" else COLORS["text_primary"],
            ).pack(pady=(0, 6))

        rows = [
            ("DPI do Mouse (hardware)", ms.get("dpi", "--")),
            ("Sensibilidade In-Game", ms.get("sensitivity", "--")),
            ("eDPI Efetivo", ms.get("edpi", "--")),
            ("Sensibilidade de Zoom (AWP)", ms.get("zoom_sensitivity_ratio_mouse", "--")),
            ("Taxa de Sondagem (Polling Rate)", f"{ms.get('hz', '--')} Hz" if ms.get("hz") else "--"),
            ("Sensibilidade do Windows", ms.get("windows_sensitivity", "--")),
        ]
        self._add_kv_rows(body, rows, highlight_vals={"Sensibilidade In-Game", "eDPI Efetivo"})

        ctk.CTkLabel(
            body,
            text="💡 DPI e Hz são configurados no software do seu mouse; o botão aplica a sensibilidade exata dentro do CS2.",
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted"],
            wraplength=420,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(8, 0))
        return card

    # -------------------------------------------------------------------------
    # CARD 3: VIEWMODEL & BOB
    # -------------------------------------------------------------------------
    def _build_viewmodel_card(self, parent, player: Dict[str, Any]) -> ctk.CTkFrame:
        vm = player.get("viewmodel") or {}
        convars = build_viewmodel_convars(player)
        cmd_str = build_console_command_string(convars)

        card, body = self._create_category_card(
            parent,
            icon="🔫",
            title="Viewmodel (Posição da Arma)",
            subtitle="Aplica FOV e coordenadas X/Y/Z em 1 clique",
            category_id="viewmodel",
            player=player,
            apply_btn_text="⚡ Aplicar Viewmodel",
            copy_text=cmd_str,
            can_apply=bool(convars),
        )

        rows = [
            ("FOV da Arma (viewmodel_fov)", vm.get("viewmodel_fov", "--")),
            ("Offset X (Horizontal)", vm.get("viewmodel_offset_x", "--")),
            ("Offset Y (Profundidade)", vm.get("viewmodel_offset_y", "--")),
            ("Offset Z (Altura)", vm.get("viewmodel_offset_z", "--")),
            ("Preset Pos (automático)", "0 (Personalizado)"),
        ]
        self._add_kv_rows(body, rows, highlight_vals={"FOV da Arma (viewmodel_fov)"})

        if cmd_str:
            cmd_box = ctk.CTkFrame(body, fg_color=COLORS["bg_surface"], corner_radius=8)
            cmd_box.pack(fill="x", pady=(8, 0))
            ctk.CTkLabel(
                cmd_box,
                text=cmd_str,
                font=("Consolas", 11),
                text_color=COLORS["text_secondary"],
                wraplength=420,
                justify="left",
                anchor="w",
            ).pack(fill="x", padx=10, pady=7)
        return card

    # -------------------------------------------------------------------------
    # CARD 4: HUD & RADAR
    # -------------------------------------------------------------------------
    def _build_hud_radar_card(self, parent, player: Dict[str, Any]) -> ctk.CTkFrame:
        convars = build_hud_radar_convars(player)
        cmd_str = build_console_command_string(convars)

        card, body = self._create_category_card(
            parent,
            icon="🗺️",
            title="HUD & Radar",
            subtitle="Aplica tamanho/cor do HUD e zoom/rotação do radar",
            category_id="hud_radar",
            player=player,
            apply_btn_text="⚡ Aplicar HUD & Radar",
            copy_text=cmd_str,
            can_apply=bool(convars),
        )

        rows: List[Tuple[str, str]] = []
        for section_key, field, label in RADAR_HUD_DISPLAY_LABELS:
            sec = player.get(section_key) or {}
            if field in sec and sec[field] != "":
                rows.append((label, str(sec[field])))
        self._add_kv_rows(body, rows)
        return card

    # -------------------------------------------------------------------------
    # CARD 5: VÍDEO & OTIMIZAÇÃO DE FPS (LARGURA TOTAL)
    # -------------------------------------------------------------------------
    def _build_video_card(self, parent, player: Dict[str, Any]) -> ctk.CTkFrame:
        vid = player.get("video") or {}
        vtxt, vconv = build_video_settings(player)
        cmd_str = build_console_command_string(vconv)

        card, body = self._create_category_card(
            parent,
            icon="🖥️",
            title="Vídeo & Otimização de FPS (cs2_video.txt)",
            subtitle="Atualiza resolução, proporção, sombras, MSAA, Reflex e fps_max preservando os IDs da sua GPU/monitor",
            category_id="video",
            player=player,
            apply_btn_text="⚡ Aplicar Só Vídeo",
            copy_text=cmd_str,
            can_apply=bool(vtxt or vconv),
        )

        # Mini KPIs de Vídeo: Resolução | Proporção | Scaling | Reflex | Max FPS
        kpi_grid = ctk.CTkFrame(body, fg_color="transparent")
        kpi_grid.pack(fill="x", pady=(0, 10))
        kpis = [
            ("RESOLUÇÃO", vid.get("resolution", "--")),
            ("PROPORÇÃO", vid.get("aspect_ratio", "--")),
            ("ESCALA", vid.get("scaling_mode", "--")),
            ("NVIDIA REFLEX", vid.get("nvidia_reflex_low_latency", "--")),
            ("FPS MÁXIMO", vid.get("max_fps", "--")),
        ]
        for i, (lbl, val) in enumerate(kpis):
            kpi_grid.grid_columnconfigure(i, weight=1, uniform="vid_kpi")
            box = ctk.CTkFrame(kpi_grid, fg_color=COLORS["bg_surface"], corner_radius=8, border_width=1, border_color=COLORS["border"])
            box.grid(row=0, column=i, padx=3, sticky="nsew")
            ctk.CTkLabel(box, text=lbl, font=("Segoe UI", 11, "bold"), text_color=COLORS["text_muted"]).pack(pady=(6, 0))
            ctk.CTkLabel(
                box,
                text=str(val),
                font=("Consolas", 14, "bold"),
                text_color=COLORS["accent_bright"] if i == 0 else COLORS["text_primary"],
            ).pack(pady=(0, 6))

        # Duas colunas com todos os 20 parâmetros de Vídeo
        cols = ctk.CTkFrame(body, fg_color="transparent")
        cols.pack(fill="x")
        cols.grid_columnconfigure(0, weight=1, uniform="vcol")
        cols.grid_columnconfigure(1, weight=1, uniform="vcol")

        left_col = ctk.CTkFrame(cols, fg_color="transparent")
        left_col.grid(row=0, column=0, padx=(0, 8), sticky="nsew")
        right_col = ctk.CTkFrame(cols, fg_color="transparent")
        right_col.grid(row=0, column=1, padx=(8, 0), sticky="nsew")

        all_rows: List[Tuple[str, str]] = []
        for field, label in VIDEO_DISPLAY_LABELS + VIDEO_ADVANCED_LABELS:
            if field in vid and vid[field] != "":
                all_rows.append((label, str(vid[field])))

        mid = (len(all_rows) + 1) // 2
        self._add_kv_rows(left_col, all_rows[:mid], highlight_vals={"Resolução", "FPS Máximo no Jogo"})
        self._add_kv_rows(right_col, all_rows[mid:], highlight_vals={"Resolução", "FPS Máximo no Jogo"})

        return card

    # -------------------------------------------------------------------------
    # CARD 6: LAUNCH OPTIONS (STEAM)
    # -------------------------------------------------------------------------
    def _build_launch_options_card(self, parent, player: Dict[str, Any]) -> ctk.CTkFrame:
        lo = str(player.get("launch_options") or "").strip()
        card, body = self._create_category_card(
            parent,
            icon="🚀",
            title="Opções de Inicialização (Launch Options)",
            subtitle="Grava no localconfig.vdf da Steam (feche a Steam antes de aplicar)",
            category_id="launch_options",
            player=player,
            apply_btn_text="⚡ Aplicar na Steam",
            copy_text=lo,
            can_apply=bool(lo),
        )

        box = ctk.CTkFrame(body, fg_color=COLORS["bg_surface"], corner_radius=8, border_width=1, border_color=COLORS["border"])
        box.pack(fill="x", pady=(2, 8))
        ctk.CTkLabel(
            box,
            text=lo if lo else "Este jogador não utiliza Launch Options personalizadas no CS2.",
            font=("Consolas", 12, "bold" if lo else "normal"),
            text_color=COLORS["text_primary"] if lo else COLORS["text_muted"],
            wraplength=420,
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=12, pady=12)

        ctk.CTkLabel(
            body,
            text="💡 Dica: você também pode clicar em '📋 Copiar' e colar em Steam → CS2 → Propriedades → Opções de Inicialização.",
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted"],
            wraplength=420,
            justify="left",
            anchor="w",
        ).pack(fill="x")
        return card

    # -------------------------------------------------------------------------
    # CARD 7: EQUIPAMENTOS, MONITOR & GPU (REFERÊNCIA)
    # -------------------------------------------------------------------------
    def _build_hardware_card(self, parent, player: Dict[str, Any]) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=COLORS["border"],
        )
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 6))
        ctk.CTkLabel(
            head,
            text="🎧  Periféricos, Monitor & GPU (Referência)",
            font=FONTS["title_sm"],
            text_color=COLORS["text_primary"],
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            head,
            text="Setup de hardware e calibração de cores usados pelo jogador",
            font=("Segoe UI", 11),
            text_color=COLORS["text_muted"],
            anchor="w",
        ).pack(fill="x")

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        gear = player.get("gear") or {}
        gpu = player.get("gpu_settings") or {}
        mon = player.get("monitor_settings") or {}

        rows: List[Tuple[str, str]] = []
        gear_labels = [
            ("mouse", "Mouse"),
            ("monitor", "Monitor"),
            ("gpu", "Placa de Vídeo"),
            ("keyboard", "Teclado"),
            ("mousepad", "Mousepad"),
            ("headset", "Headset"),
        ]
        for k, lbl in gear_labels:
            if gear.get(k):
                rows.append((lbl, gear[k]))
        for k, v in list(gpu.items())[:3]:
            rows.append((f"GPU · {k}", v))
        for k in ("DyAc 2", "DyAc+", "DyAc", "Black eQualizer", "Color Vibrance", "Picture Mode"):
            if mon.get(k):
                rows.append((f"Monitor · {k}", mon[k]))

        if rows:
            self._add_kv_rows(body, rows[:10])
        else:
            ctk.CTkLabel(
                body,
                text="Sem detalhes extras de periféricos cadastrados para este perfil.",
                font=FONTS["small"],
                text_color=COLORS["text_muted"],
            ).pack(pady=10)
        return card

    # =========================================================================
    # HANDLERS DE AÇÃO (SYNC, APLICAR INDIVIDUAL, APLICAR TUDO, ZIP, BACKUP)
    # =========================================================================
    def _copy_to_clipboard(self, text: str, label: str) -> None:
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update()
            self.notify(f"📋 Comandos de {label} copiados para a área de transferência!", "ok")
        except Exception as e:
            self.notify(f"⚠ Falha ao copiar: {e}", "warn")

    def _redetect_cs2(self) -> None:
        self.install_info = detect_cs2_installation()
        self._render_toolbar_contents()
        if self.install_info.get("cs2_found"):
            self.notify(f"✓ CS2 detectado em {self.install_info['cs2_cfg_dir']}", "ok")
        else:
            self.notify("⚠ CS2 não encontrado automaticamente. Use 'Pasta do CS2'.", "warn")

    def _choose_cs2_folder(self) -> None:
        folder = filedialog.askdirectory(
            title="Selecione a pasta do CS2 (Counter-Strike Global Offensive ou game\\csgo\\cfg)"
        )
        if not folder:
            return
        self.install_info = set_custom_cs2_path(folder)
        self._render_toolbar_contents()
        if self.install_info.get("cs2_found"):
            self.notify(f"✓ Pasta do CS2 definida: {self.install_info['cs2_cfg_dir']}", "ok")
        else:
            self.notify("⚠ Pasta salva, mas subpasta 'cfg' não encontrada nela. Aponte para game\\csgo\\cfg.", "warn")

    def _handle_apply_category(self, player: Dict[str, Any], category: str) -> None:
        acc_id = self.install_info.get("selected_account_id", "")
        res = apply_player_category(player, category, account_id=acc_id)
        if not res.get("success"):
            self.notify(f"⚠ {res.get('error', 'Erro ao aplicar configuração.')}", "warn")
            messagebox.showwarning("ProSettings CS2", res.get("error", "Erro ao aplicar configuração."))
            return

        self.cs2_state = get_cs2_state()
        self.install_info = detect_cs2_installation()
        self._render_toolbar_contents()
        self._render_active_mix_bar()
        self._render_player_detail()

        msg = f"✓ {res['category_label']} de {res['player']} aplicado no CS2! ({', '.join(res.get('targets', []))})"
        warns = res.get("warnings") or []
        if warns:
            self.notify(f"{msg}  |  ⚠ {warns[0]}", "info")
        else:
            self.notify(msg, "ok")

    def _handle_apply_all(self, player: Dict[str, Any]) -> None:
        pname = player.get("name", "Pro")
        ok = messagebox.askyesno(
            "Aplicar Perfil Completo no CS2",
            f"Deseja aplicar TODAS as configurações de {pname} no seu CS2?\n\n"
            "Serão aplicados:\n"
            "• Mira (Crosshair)\n"
            "• Viewmodel\n"
            "• Sensibilidade & Zoom\n"
            "• HUD & Radar\n"
            "• Vídeo & FPS (cs2_video.txt + fps_max)\n\n"
            "Um backup automático da sua configuração original será preservado para restauração em 1 clique.",
        )
        if not ok:
            return

        acc_id = self.install_info.get("selected_account_id", "")
        res = apply_full_player_profile(player, include_video=True, include_launch=False, account_id=acc_id)
        if not res.get("success"):
            err = "; ".join(res.get("errors") or ["Falha ao aplicar perfil."])
            self.notify(f"⚠ {err}", "warn")
            messagebox.showwarning("ProSettings CS2", err)
            return

        self.cs2_state = get_cs2_state()
        self.install_info = detect_cs2_installation()
        self._render_toolbar_contents()
        self._render_active_mix_bar()
        self._render_player_detail()

        cats_str = ", ".join(res.get("applied_categories", []))
        warns = res.get("warnings") or []
        summary = f"🔥 Perfil de {pname} aplicado ({cats_str})!"
        if warns:
            self.notify(f"{summary}  |  ⚠ {warns[0]}", "ok")
        else:
            self.notify(summary, "ok")

    def _handle_restore_backup(self) -> None:
        ok = messagebox.askyesno(
            "Restaurar Configuração Original do CS2",
            "Deseja restaurar seus arquivos originais do CS2 (autoexec.cfg, cs2_video.txt, convars) "
            "e remover os arquivos gerenciados pelo NeitanOtimizador?",
        )
        if not ok:
            return
        acc_id = self.install_info.get("selected_account_id", "")
        res = restore_original_backup(account_id=acc_id)
        self.cs2_state = get_cs2_state()
        self.install_info = detect_cs2_installation()
        self._render_toolbar_contents()
        self._render_active_mix_bar()
        self._render_player_detail()
        restored_list = ", ".join(res.get("restored") or []) or "arquivos restaurados"
        self.notify(f"↩️ Configuração original do CS2 restaurada ({restored_list})!", "ok")

    def _handle_download_zip(self, player: Dict[str, Any]) -> None:
        pname = player.get("name", "Pro")
        self.notify(f"📦 Baixando arquivo .zip oficial da config de {pname}...", "info")

        def worker() -> None:
            res = download_player_config_zip(player)
            if not self.winfo_exists():
                return
            if res.get("success"):
                zip_path = res["path"]
                self.after(0, lambda: self.notify(f"✓ Config .ZIP de {pname} salva em: {zip_path}", "ok"))
                try:
                    subprocess.Popen(["explorer", "/select,", os.path.normpath(zip_path)])
                except Exception:
                    pass
            else:
                self.after(0, lambda: self.notify(f"⚠ Falha ao baixar .ZIP: {res.get('error')}", "warn"))

        threading.Thread(target=worker, daemon=True).start()

    def _start_sync_bg(self) -> None:
        if self.is_syncing:
            return
        self.is_syncing = True
        self.sync_btn.configure(state="disabled", text="⏳ Sincronizando...")
        self.sync_bar_frame.pack(fill="x", pady=(0, 10), before=self.roster_container)
        self.sync_progress.set(0.05)
        self.sync_status_lbl.configure(text="Conectando ao ProSettings.net...")
        self.notify("🔄 Importando Top 5 CS2 + 5 jogadores da FURIA direto do ProSettings.net...", "info")

        def on_prog(step: int, total: int, msg: str) -> None:
            if not self.winfo_exists():
                return
            ratio = min(1.0, max(0.05, step / max(1, total)))
            self.after(0, lambda r=ratio, m=msg: self._update_sync_ui(r, m))

        def worker() -> None:
            res = sync_prosettings(on_progress=on_prog)
            if not self.winfo_exists():
                return
            self.after(0, lambda r=res: self._finish_sync_ui(r))

        threading.Thread(target=worker, daemon=True).start()

    def _update_sync_ui(self, ratio: float, message: str) -> None:
        if not self.winfo_exists():
            return
        self.sync_progress.set(ratio)
        self.sync_status_lbl.configure(text=message)

    def _finish_sync_ui(self, res: Dict[str, Any]) -> None:
        if not self.winfo_exists():
            return
        self.is_syncing = False
        self.sync_bar_frame.pack_forget()
        self.sync_btn.configure(state="normal", text="🔄 Atualizar do ProSettings")

        if res.get("success"):
            self.cache_data = res["data"]
            self._avatar_cache.clear()
            self._ensure_valid_selection()
            self._render_toolbar_contents()
            self._render_roster_cards()
            self._render_player_detail()
            self.notify(
                f"✓ Sincronização concluída! {res.get('count', 0)} perfis (Top 5 + FURIA) atualizados do ProSettings.net.",
                "ok",
            )
        else:
            self.notify(f"⚠ Falha ao sincronizar do ProSettings: {res.get('error')}", "warn")
