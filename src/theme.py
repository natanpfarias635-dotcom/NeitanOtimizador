# -*- coding: utf-8 -*-
"""
NeitanOtimizador - Identidade Visual (Paleta Noite Âmbar / Alto Contraste WCAG AAA)
"""

COLORS = {
    # Fundos Principais (Grafite Quente em Camadas — separação nítida sem ofuscamento)
    "bg_main": "#141417",            # Grafite profundo (fundo principal)
    "bg_sidebar": "#1B1B20",         # Grafite lateral (integra com assets/neitan_logo.png)
    "bg_surface": "#23232A",         # Superfície secundária / linhas alternadas / inputs
    "bg_card": "#26262E",            # Card padrão (separação clara do fundo)
    "bg_card_hover": "#31313B",      # Card hover / itens interativos
    "bg_card_alt": "#2D2921",        # Card de destaque com leve tom âmbar quente

    # Botões Secundários (contraste claro sobre o card)
    "btn_secondary": "#32323D",      # Fundo botão secundário
    "btn_secondary_hover": "#3F3F4D",# Hover botão secundário

    # Destaques em Âmbar Dourado (Alto Contraste WCAG AAA)
    "accent_primary": "#F59E0B",     # Âmbar dourado vibrante (botões principais)
    "accent_hover": "#D97706",       # Âmbar fechado para hover
    "accent_text": "#111114",        # Texto escuro sobre botão âmbar (8.7:1 AAA)
    "accent_text_disabled": "#2A2418",
    "accent_bright": "#FCD34D",      # Dourado luminoso para kickers e valores em destaque (10.4:1 AAA)
    "accent_dark": "#3D2E0F",        # Fundo de badge / pill âmbar escuro
    "badge_text": "#FDE68A",         # Texto claro sobre badge âmbar escuro (10.6:1 AAA)
    "accent_border": "#D97706",      # Borda âmbar destacada
    "accent_muted_bg": "#382B12",    # Fundo sutil dourado (item ativo sidebar / ícones)
    "nav_active_text": "#FEF3C7",    # Texto do item ativo na sidebar (11.5:1 AAA)
    "dropdown_btn": "#92400E",       # Botão do OptionMenu (seta branca com contraste AA+)
    "dropdown_btn_hover": "#B45309", # Hover do botão do OptionMenu

    # Bordas e Divisores
    "border": "#444452",             # Borda nítida cinza-grafite
    "border_accent": "#785319",      # Borda sutil com tom âmbar bronze

    # Textos (WCAG AAA em todos os níveis sobre #26262E)
    "text_primary": "#FFFFFF",       # Branco puro (15.0:1 AAA)
    "text_secondary": "#E4E6EE",     # Prata muito claro (11.9:1 AAA)
    "text_muted": "#B5BAC9",         # Cinza claro de alta leitura (7.7:1 AAA)

    # Semânticos (Status — todos AAA/AA+)
    "ok": "#4ADE80",                 # Verde luminoso (9.3:1 sobre card)
    "ok_bg": "#133A26",              # Fundo verde escuro
    "ok_hover": "#1B5236",           # Hover verde escuro preservando texto claro
    "ok_text": "#BBF7D0",            # Texto sobre ok_bg (10.7:1 AAA)
    "warn": "#FCD34D",               # Âmbar alerta (10.4:1)
    "warn_bg": "#3D2E0F",            # Fundo alerta escuro
    "warn_hover": "#594214",         # Hover alerta escuro preservando texto claro
    "warn_text": "#FEF3C7",          # Texto sobre warn_bg (11.3:1 AAA)
    "bad": "#FCA5A5",                # Vermelho claro legível (8.1:1 AAA)
    "bad_bg": "#451A1A",             # Fundo erro escuro
    "bad_hover": "#7F1D1D",          # Hover destrutivo preservando texto claro
    "bad_text": "#FEE2E2",           # Texto sobre bad_bg (10.5:1 AAA)
    "info": "#FCD34D",               # Dourado informativo

    # Canvas Preview (Mira CS2)
    "canvas_frame": "#1B1B20",
    "canvas_bg": "#1F1F26",
    "canvas_grid": "#2E2E38",

    # Aliases de compatibilidade legada
    "red_primary": "#F59E0B",
    "red_hover": "#D97706",
    "red_bright": "#FCD34D",
    "red_dark": "#3D2E0F",
    "red_border": "#D97706",
    "red_muted_bg": "#382B12",
    "border_red": "#785319",
}

FONTS = {
    "title_lg": ("Segoe UI", 23, "bold"),
    "title_md": ("Segoe UI", 17, "bold"),
    "title_sm": ("Segoe UI", 14, "bold"),
    "kicker": ("Segoe UI", 11, "bold"),
    "body": ("Segoe UI", 13),
    "body_bold": ("Segoe UI", 13, "bold"),
    "small": ("Segoe UI", 12),
    "mono": ("Consolas", 12),
    "mono_lg": ("Consolas", 21, "bold"),
    "metric": ("Segoe UI", 27, "bold"),
}

APP_NAME = "NeitanOtimizador"
APP_VERSION = "2.1.0"
APP_VERSION_DISPLAY = "2.1.0 PRO"
GITHUB_REPO = "natanpfarias635-dotcom/NeitanOtimizador"
GITHUB_REPO_URL = f"https://github.com/{GITHUB_REPO}"
GITHUB_RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases"
GITHUB_API_LATEST = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
APP_SUBTITLE = "Suite Avançada de Otimização & Performance"
