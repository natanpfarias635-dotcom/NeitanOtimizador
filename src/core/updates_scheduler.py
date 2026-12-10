# -*- coding: utf-8 -*-
"""
NeitanOtimizador - Atualizações (GitHub Auto-Updater 1-Clique & Winget),
Pontos de Restauração e Agendador de Tarefas
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.core.logger import logger
from src.theme import APP_VERSION, GITHUB_API_LATEST, GITHUB_REPO, GITHUB_RELEASES_URL

_USER_AGENT = f"NeitanOtimizador/{APP_VERSION}"


def _parse_version(version_str: str) -> Tuple[int, ...]:
    """Extrai componentes numéricos de versão (ex: 'v2.2.0 PRO' -> (2, 2, 0))."""
    clean = str(version_str or "").strip().lstrip("vV").split()[0]
    nums = [int(n) for n in re.findall(r"\d+", clean)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    """Compara numericamente se `latest` é estritamente maior que `current`."""
    lv = _parse_version(latest)
    cv = _parse_version(current)
    max_len = max(len(lv), len(cv))
    lv_pad = lv + (0,) * (max_len - len(lv))
    cv_pad = cv + (0,) * (max_len - len(cv))
    return lv_pad > cv_pad


def _pick_best_asset(urls: List[str]) -> Tuple[str, str]:
    """Escolhe o melhor arquivo de atualização direta (.exe ou .zip) entre os assets da Release."""
    clean_urls = [u.strip() for u in urls if u and "/releases/download/" in u]
    if not clean_urls:
        return "", ""

    def _score(url: str) -> Tuple[int, int]:
        name = url.rsplit("/", 1)[-1].lower()
        is_neitan = 1 if "neitan" in name else 0
        if name.endswith(".exe"):
            return (3, is_neitan)
        if name.endswith(".zip"):
            return (2, is_neitan)
        return (0, 0)

    ranked = sorted(clean_urls, key=_score, reverse=True)
    best = ranked[0]
    if _score(best)[0] == 0:
        return "", ""
    return best, best.rsplit("/", 1)[-1]


def _check_via_web_redirect(clean_current: str) -> Dict[str, Any]:
    """
    Consulta a última Release via redirect web oficial do GitHub (/releases/latest)
    e /releases/expanded_assets/<tag> — imune ao limite de 60 req/h (HTTP 403) da API pública.
    """
    latest_url = f"{GITHUB_RELEASES_URL}/latest"
    req = urllib.request.Request(latest_url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=10) as resp:
        final_url = resp.geturl()

    # Se não houver nenhuma Release publicada, GitHub mantém em /releases
    match = re.search(r"/releases/tag/([^/?#]+)", final_url)
    if not match:
        return {
            "success": True,
            "update_available": False,
            "current_version": clean_current,
            "latest_version": clean_current,
            "tag_name": f"v{clean_current}",
            "download_url": GITHUB_RELEASES_URL,
            "asset_name": "",
            "has_direct_asset": False,
            "html_url": GITHUB_RELEASES_URL,
            "is_frozen_exe": bool(getattr(sys, "frozen", False)),
            "note": "Repositório conectado (aguardando publicação de Release).",
        }

    tag_name = match.group(1).strip()
    clean_latest = tag_name.lstrip("vV").strip()

    asset_urls: List[str] = []
    try:
        assets_url = f"{GITHUB_RELEASES_URL}/expanded_assets/{tag_name}"
        req_a = urllib.request.Request(assets_url, headers={"User-Agent": _USER_AGENT})
        html = urllib.request.urlopen(req_a, timeout=10).read().decode("utf-8", errors="ignore")
        for rel_href in re.findall(r'href="([^"]+/releases/download/[^"]+)"', html):
            full = rel_href if rel_href.startswith("http") else f"https://github.com{rel_href}"
            asset_urls.append(full)
    except Exception:
        pass

    best_url, asset_name = _pick_best_asset(asset_urls)
    newer = is_newer_version(clean_latest, clean_current)
    return {
        "success": True,
        "update_available": newer,
        "current_version": clean_current,
        "latest_version": clean_latest or clean_current,
        "tag_name": tag_name,
        "download_url": best_url or final_url,
        "asset_name": asset_name,
        "has_direct_asset": bool(best_url),
        "html_url": final_url,
        "is_frozen_exe": bool(getattr(sys, "frozen", False)),
        "source": "github_web",
    }


def _check_via_github_api(clean_current: str) -> Dict[str, Any]:
    """Consulta a API REST do GitHub Releases (usada como fallback caso a página web falhe)."""
    req = urllib.request.Request(
        GITHUB_API_LATEST,
        headers={"User-Agent": _USER_AGENT, "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    tag_name = str(data.get("tag_name", "")).strip()
    clean_latest = tag_name.lstrip("vV").strip()
    html_url = data.get("html_url", GITHUB_RELEASES_URL)

    asset_urls = [str(a.get("browser_download_url", "")) for a in data.get("assets", [])]
    best_url, asset_name = _pick_best_asset(asset_urls)
    newer = is_newer_version(clean_latest, clean_current)
    return {
        "success": True,
        "update_available": newer,
        "current_version": clean_current,
        "latest_version": clean_latest or clean_current,
        "tag_name": tag_name or f"v{clean_current}",
        "download_url": best_url or html_url,
        "asset_name": asset_name,
        "has_direct_asset": bool(best_url),
        "html_url": html_url,
        "published_at": str(data.get("published_at", ""))[:10],
        "is_frozen_exe": bool(getattr(sys, "frozen", False)),
        "source": "github_api",
    }


def check_github_app_update() -> Dict[str, Any]:
    """
    Verifica se há nova versão do NeitanOtimizador nas Releases do GitHub.
    Usa primeiro o redirect web oficial (sem rate limit HTTP 403) e API REST como fallback.
    """
    clean_current = APP_VERSION.lstrip("vV").split()[0].strip()

    try:
        return _check_via_web_redirect(clean_current)
    except Exception as web_err:
        try:
            return _check_via_github_api(clean_current)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {
                    "success": True,
                    "update_available": False,
                    "current_version": clean_current,
                    "latest_version": clean_current,
                    "download_url": GITHUB_RELEASES_URL,
                    "asset_name": "",
                    "has_direct_asset": False,
                    "html_url": GITHUB_RELEASES_URL,
                    "is_frozen_exe": bool(getattr(sys, "frozen", False)),
                    "note": "Repositório conectado (aguardando primeira Release publicada).",
                }
            return {"success": False, "error": f"HTTP {e.code} ({web_err})"}
        except Exception as api_err:
            return {"success": False, "error": str(api_err or web_err)}


def download_and_prepare_update(
    download_url: str,
    asset_name: str = "",
    on_progress: Optional[Callable[[float, str], None]] = None,
) -> Dict[str, Any]:
    """
    Baixa o arquivo da Release (.exe ou .zip), extrai (se .zip) e valida o binário PE
    em um diretório temporário isolado pronto para substituição atômica.
    """
    if not download_url or "/releases/download/" not in download_url:
        return {"success": False, "error": "URL de download direto da Release indisponível."}

    work_dir = Path(tempfile.mkdtemp(prefix="neitan_update_"))
    fname = asset_name or download_url.rsplit("/", 1)[-1] or "NeitanOtimizador_update.zip"
    dl_path = work_dir / fname

    try:
        if on_progress:
            on_progress(0.02, f"Conectando ao GitHub para baixar {fname}...")

        req = urllib.request.Request(download_url, headers={"User-Agent": _USER_AGENT})
        with urllib.request.urlopen(req, timeout=45) as resp:
            total_hdr = resp.headers.get("Content-Length")
            total_bytes = int(total_hdr) if total_hdr and total_hdr.isdigit() else 0
            downloaded = 0
            chunk_size = 64 * 1024

            with open(dl_path, "wb") as out:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if on_progress:
                        mb_now = downloaded / (1024 * 1024)
                        if total_bytes > 0:
                            ratio = min(0.85, (downloaded / total_bytes) * 0.85)
                            mb_tot = total_bytes / (1024 * 1024)
                            pct = int((downloaded / total_bytes) * 100)
                            on_progress(ratio, f"Baixando {fname}: {mb_now:.1f} MB / {mb_tot:.1f} MB ({pct}%)")
                        else:
                            on_progress(0.45, f"Baixando {fname}: {mb_now:.1f} MB...")

        if not dl_path.exists() or dl_path.stat().st_size < 512 * 1024:
            return {"success": False, "error": "Arquivo baixado está incompleto ou corrompido."}

        staged_exe = work_dir / "NeitanOtimizador_new.exe"

        if dl_path.suffix.lower() == ".zip":
            if on_progress:
                on_progress(0.90, "Extraindo novo NeitanOtimizador.exe do pacote .ZIP...")
            with zipfile.ZipFile(dl_path, "r") as zf:
                exe_members = [
                    info for info in zf.infolist()
                    if not info.is_dir() and info.filename.lower().endswith(".exe")
                ]
                if not exe_members:
                    return {"success": False, "error": "Nenhum executável .exe encontrado dentro do pacote .ZIP."}
                # Prioriza NeitanOtimizador.exe ou o maior .exe do pacote
                exe_members.sort(
                    key=lambda i: (1 if "neitan" in i.filename.lower() else 0, i.file_size),
                    reverse=True,
                )
                chosen = exe_members[0]
                with zf.open(chosen, "r") as src, open(staged_exe, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        elif dl_path.suffix.lower() == ".exe":
            shutil.copy2(dl_path, staged_exe)
        else:
            return {"success": False, "error": f"Formato de pacote não suportado: {dl_path.suffix}"}

        # Valida assinatura PE ('MZ') e tamanho mínimo do executável
        if not staged_exe.exists() or staged_exe.stat().st_size < 1024 * 1024:
            return {"success": False, "error": "Executável extraído parece inválido ou muito pequeno."}
        with open(staged_exe, "rb") as fcheck:
            magic = fcheck.read(2)
        if magic != b"MZ":
            return {"success": False, "error": "Assinatura de executável Windows inválida (arquivo corrompido)."}

        if on_progress:
            on_progress(0.98, "Integridade verificada! Preparando instalação automática...")

        return {
            "success": True,
            "staged_exe": str(staged_exe),
            "work_dir": str(work_dir),
            "size_mb": round(staged_exe.stat().st_size / (1024 * 1024), 2),
        }
    except Exception as e:
        shutil.rmtree(work_dir, ignore_errors=True)
        return {"success": False, "error": str(e)}


def apply_staged_update_and_restart(staged_exe: str, version_label: str = "") -> Dict[str, Any]:
    """
    Substitui o NeitanOtimizador.exe atual de forma segura (com backup temporário e rollback)
    e reinicia automaticamente o aplicativo na versão nova.
    - Em modo .exe (PyInstaller): dispara script auxiliar desacoplado que aguarda este PID encerrar,
      troca o executável e relança o novo NeitanOtimizador.exe.
    - Em modo código-fonte (python main.py): atualiza o NeitanOtimizador.exe na raiz do projeto
      (e sincroniza via git pull se for repositório Git) e inicia o novo executável.
    """
    staged = Path(staged_exe).resolve()
    if not staged.exists():
        return {"success": False, "error": "Arquivo de atualização preparado não encontrado."}

    is_frozen = bool(getattr(sys, "frozen", False))
    work_dir = staged.parent

    if is_frozen:
        target_exe = Path(sys.executable).resolve()
        backup_exe = target_exe.with_suffix(".exe.bak")
        pid = os.getpid()
        bat_path = work_dir / "apply_neitan_update.bat"

        bat_content = (
            "@echo off\r\n"
            "setlocal\r\n"
            f'set "PID={pid}"\r\n'
            f'set "TARGET={target_exe}"\r\n'
            f'set "BACKUP={backup_exe}"\r\n'
            f'set "NEWEXE={staged}"\r\n'
            f'set "WORKDIR={work_dir}"\r\n'
            "set /a TRIES=0\r\n"
            ":wait_exit\r\n"
            'tasklist /FI "PID eq %PID%" 2>nul | find "%PID%" >nul\r\n'
            "if not errorlevel 1 (\r\n"
            "  set /a TRIES+=1\r\n"
            "  if %TRIES% lss 20 (\r\n"
            "    timeout /t 1 /nobreak >nul\r\n"
            "    goto wait_exit\r\n"
            "  )\r\n"
            ")\r\n"
            "timeout /t 1 /nobreak >nul\r\n"
            "set /a CPTRIES=0\r\n"
            ":do_replace\r\n"
            'if exist "%TARGET%" copy /Y "%TARGET%" "%BACKUP%" >nul 2>&1\r\n'
            'copy /Y "%NEWEXE%" "%TARGET%" >nul 2>&1\r\n'
            "if errorlevel 1 (\r\n"
            "  set /a CPTRIES+=1\r\n"
            "  if %CPTRIES% lss 10 (\r\n"
            "    timeout /t 1 /nobreak >nul\r\n"
            "    goto do_replace\r\n"
            "  )\r\n"
            '  if exist "%BACKUP%" copy /Y "%BACKUP%" "%TARGET%" >nul 2>&1\r\n'
            "  goto cleanup\r\n"
            ")\r\n"
            'del /F /Q "%BACKUP%" >nul 2>&1\r\n'
            'start "" "%TARGET%"\r\n'
            ":cleanup\r\n"
            'del /F /Q "%NEWEXE%" >nul 2>&1\r\n'
            'rmdir /S /Q "%WORKDIR%" >nul 2>&1\r\n'
            "exit /b 0\r\n"
        )
        bat_path.write_text(bat_content, encoding="mbcs", errors="ignore")

        creation_flags = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        subprocess.Popen(
            ["cmd.exe", "/c", str(bat_path)],
            creationflags=creation_flags,
            close_fds=True,
        )
        logger.log(
            "Atualizações",
            f"Auto-update para v{version_label or 'nova'} iniciado",
            True,
            f"Substituindo {target_exe.name} e reiniciando aplicativo",
        )
        return {"success": True, "mode": "exe_restart", "target_exe": str(target_exe)}

    # Modo código-fonte (python main.py): atualiza o NeitanOtimizador.exe local na raiz
    project_root = Path(__file__).resolve().parent.parent.parent
    target_exe = project_root / "NeitanOtimizador.exe"
    try:
        shutil.copy2(staged, target_exe)
        shutil.rmtree(work_dir, ignore_errors=True)
        logger.log(
            "Atualizações",
            f"Auto-update (v{version_label or 'nova'}) salvo em {target_exe.name}",
            True,
            str(target_exe),
        )
        return {"success": True, "mode": "source_updated", "target_exe": str(target_exe)}
    except Exception as e:
        return {"success": False, "error": f"Não foi possível gravar {target_exe}: {e}"}


def open_github_release_page(url: str = "") -> None:
    webbrowser.open(url or GITHUB_RELEASES_URL)


def _run_hidden(cmd: List[str], timeout: int = 25) -> subprocess.CompletedProcess:
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, startupinfo=startupinfo, encoding="utf-8", errors="ignore")


def create_restore_point(description: str = "NeitanOtimizador - Backup Automático") -> Dict[str, Any]:
    """
    Ativa a Proteção do Sistema no disco principal (caso desligada),
    remove o limite de 1 ponto a cada 24h do Windows (SystemRestorePointCreationFrequency = 0)
    e cria um Ponto de Restauração oficial via Checkpoint-Computer.
    """
    try:
        ps_cmd = (
            "$ErrorActionPreference = 'Stop'; "
            "New-ItemProperty -Path 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\SystemRestore' "
            "-Name 'SystemRestorePointCreationFrequency' -Value 0 -PropertyType DWord -Force | Out-Null; "
            "Enable-ComputerRestore -Drive \"$env:SystemDrive\\\" -ErrorAction SilentlyContinue; "
            f"Checkpoint-Computer -Description '{description}' -RestorePointType 'MODIFY_SETTINGS'"
        )
        res = _run_hidden(["powershell", "-NoProfile", "-Command", ps_cmd], timeout=60)
        ok = res.returncode == 0
        logger.log(
            "Segurança",
            f"Ponto de Restauração: {description}",
            ok,
            "Criado com sucesso no Windows (System Volume Information)" if ok else (res.stderr.strip() or "Execute como Administrador"),
        )
        return {
            "success": ok,
            "error": res.stderr.strip() if not ok else "",
        }
    except Exception as e:
        logger.log("Segurança", "Falha ao criar Ponto de Restauração", False, str(e))
        return {"success": False, "error": str(e)}


def open_windows_restore_ui() -> None:
    """Abre a interface oficial de Restauração do Sistema do Windows (rstrui.exe)."""
    try:
        subprocess.Popen(["rstrui.exe"])
    except Exception:
        try:
            subprocess.Popen(["SystemPropertiesProtection.exe"])
        except Exception:
            pass


def list_restore_points() -> List[Dict[str, str]]:
    """Lista os Pontos de Restauração existentes no Windows."""
    points: List[Dict[str, str]] = []
    try:
        ps_cmd = (
            "Get-ComputerRestorePoint | Select-Object SequenceNumber, Description, CreationTime | "
            "ForEach-Object { Write-Output \"$($_.SequenceNumber)|$($_.Description)|$($_.CreationTime)\" }"
        )
        res = _run_hidden(["powershell", "-NoProfile", "-Command", ps_cmd], timeout=12)
        if res.returncode == 0 and res.stdout:
            for line in res.stdout.strip().splitlines():
                if "|" in line:
                    parts = line.split("|")
                    points.append({
                        "id": parts[0].strip(),
                        "description": parts[1].strip(),
                        "created_at": parts[2].strip(),
                    })
    except Exception:
        pass
    return points


def check_winget_updates() -> List[Dict[str, str]]:
    """Lista programas que possuem atualização disponível via Winget."""
    updates: List[Dict[str, str]] = []
    try:
        res = _run_hidden(["winget", "upgrade", "--accept-source-agreements"], timeout=30)
        lines = res.stdout.splitlines()
        header_passed = False
        for line in lines:
            if line.strip().startswith("---"):
                header_passed = True
                continue
            if not header_passed or not line.strip():
                continue
            if "atualizações disponíveis" in line.lower() or "upgrades available" in line.lower():
                continue
            parts = line.split()
            if len(parts) >= 4:
                avail_ver = parts[-2] if parts[-1].lower() in ("winget", "msstore") else parts[-1]
                curr_ver = parts[-3] if parts[-1].lower() in ("winget", "msstore") else parts[-2]
                pkg_id = parts[-4] if parts[-1].lower() in ("winget", "msstore") else parts[-3]
                name = " ".join(parts[:-4]) if parts[-1].lower() in ("winget", "msstore") else " ".join(parts[:-3])
                if name and pkg_id and "." in pkg_id:
                    updates.append({
                        "name": name[:45],
                        "id": pkg_id,
                        "current": curr_ver,
                        "available": avail_ver,
                    })
    except Exception:
        pass
    return updates[:40]


def upgrade_all_winget() -> Dict[str, Any]:
    """Dispara a atualização silenciosa de pacotes via winget."""
    try:
        res = _run_hidden(
            ["winget", "upgrade", "--all", "--silent", "--accept-package-agreements", "--accept-source-agreements"],
            timeout=120,
        )
        ok = res.returncode == 0
        logger.log("Atualizações", "Winget Upgrade All executado", ok)
        return {"success": ok, "output": res.stdout[-400:] if res.stdout else ""}
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_schedules() -> List[Dict[str, Any]]:
    return logger._read_json(logger.schedule_file, [])


def save_schedule(job_type: str, recurrence: str, time_str: str, only_idle: bool = True) -> Dict[str, Any]:
    schedules = get_schedules()
    entry = {
        "id": f"sched_{int(datetime.now().timestamp())}",
        "job_type": job_type,
        "recurrence": recurrence,
        "time": time_str,
        "only_idle": only_idle,
        "enabled": True,
        "created_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }
    schedules.insert(0, entry)
    logger._write_json(logger.schedule_file, schedules)
    logger.log("Agendador", f"Tarefa agendada criada: {job_type} ({recurrence} às {time_str})", True)
    return entry


def delete_schedule(sched_id: str) -> None:
    schedules = [s for s in get_schedules() if s.get("id") != sched_id]
    logger._write_json(logger.schedule_file, schedules)
    logger.log("Agendador", f"Tarefa removida: {sched_id}", True)
