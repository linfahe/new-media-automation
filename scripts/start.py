"""Start the unified local dev server (APP_PORT) with hot reload and ngrok tunnel."""

from __future__ import annotations

import argparse
import errno
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENV_FILE = ROOT / ".env"
EXAMPLE_ENV_FILE = ROOT / ".env.example"


def _resolve_path(raw: str) -> Path:
    path = Path(raw).expanduser()
    return path if path.is_absolute() else ROOT / path


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_env_file(path: Path) -> dict[str, str]:
    """Parse a simple .env file using only the Python standard library."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue

        key, raw_value = line.split("=", 1)
        key = key.strip()
        value = raw_value.strip()
        if not key:
            continue

        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()

        values[key] = value
    return values


def _prepare_env_file(explicit_env_file: str | None) -> tuple[Path | None, bool]:
    """Return the env file to load and whether it was auto-created from .env.example."""
    target = explicit_env_file or os.environ.get("ENV_FILE")
    if target:
        env_path = _resolve_path(target)
        if not env_path.is_file():
            raise FileNotFoundError(f"指定的环境文件不存在: {env_path}")
        return env_path, False

    if DEFAULT_ENV_FILE.is_file():
        return DEFAULT_ENV_FILE, False

    if EXAMPLE_ENV_FILE.is_file():
        shutil.copyfile(EXAMPLE_ENV_FILE, DEFAULT_ENV_FILE)
        return DEFAULT_ENV_FILE, True

    return None, False


def _build_env(env_file: Path | None) -> dict[str, str]:
    """Build process env with precedence: current shell env > env_file > .env.example."""
    merged: dict[str, str] = {}
    if EXAMPLE_ENV_FILE.is_file():
        merged.update(_parse_env_file(EXAMPLE_ENV_FILE))
    if env_file is not None and env_file.is_file():
        merged.update(_parse_env_file(env_file))
    merged.update(os.environ)
    if env_file is not None:
        merged["ENV_FILE"] = str(env_file)
    return merged


def _has_backend_deps(python_bin: str) -> bool:
    result = subprocess.run(
        [python_bin, "-c", "import fastapi, uvicorn, dotenv"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def _find_python_executable() -> str:
    candidates: list[Path] = []
    if os.environ.get("VIRTUAL_ENV"):
        candidates.append(Path(sys.executable))

    candidates.extend(
        [
            ROOT / ".venv" / "bin" / "python",
            ROOT / ".venv" / "Scripts" / "python.exe",
            ROOT / "venv" / "bin" / "python",
            ROOT / "venv" / "Scripts" / "python.exe",
            Path(sys.executable),
        ]
    )

    seen: set[str] = set()
    existing: list[str] = []
    for candidate in candidates:
        resolved = str(candidate)
        if resolved in seen:
            continue
        seen.add(resolved)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            existing.append(resolved)

    for candidate in existing:
        if _has_backend_deps(candidate):
            return candidate

    return existing[0] if existing else sys.executable


def _is_port_in_use(host: str, port: int) -> bool:
    """Return True if a TCP listener is already bound to host:port."""
    connect_targets: list[tuple[int, tuple]] = []
    if host in {"", "0.0.0.0", "::"}:
        connect_targets.append((socket.AF_INET, ("127.0.0.1", port)))
        if socket.has_ipv6:
            connect_targets.append((socket.AF_INET6, ("::1", port, 0, 0)))
    else:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError:
            infos = []
        seen_targets: set[tuple[int, tuple]] = set()
        for family, _, _, _, sockaddr in infos:
            target = (family, sockaddr)
            if target not in seen_targets:
                seen_targets.add(target)
                connect_targets.append(target)

    for family, sockaddr in connect_targets:
        try:
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.2)
                if sock.connect_ex(sockaddr) == 0:
                    return True
        except OSError:
            continue

    try:
        bind_infos = socket.getaddrinfo(
            host or None,
            port,
            type=socket.SOCK_STREAM,
            flags=socket.AI_PASSIVE,
        )
    except OSError:
        return False

    seen_bind: set[tuple[int, tuple]] = set()
    for family, socktype, proto, _, sockaddr in bind_infos:
        key = (family, sockaddr)
        if key in seen_bind:
            continue
        seen_bind.add(key)
        try:
            with socket.socket(family, socktype, proto) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(sockaddr)
        except OSError as exc:
            if exc.errno == errno.EADDRINUSE:
                return True

    return False


def _find_available_port(
    host: str,
    start_port: int,
    *,
    exclude: set[int] | None = None,
    attempts: int = 50,
    include_start: bool = False,
) -> int | None:
    excluded = exclude or set()
    start_offset = 0 if include_start else 1
    for offset in range(start_offset, attempts + 1):
        candidate = start_port + offset
        if candidate > 65535:
            break
        if candidate in excluded:
            continue
        if not _is_port_in_use(host, candidate):
            return candidate
    return None


def _pick_internal_backend_port(app_port: int) -> int | None:
    preferred_start = app_port + 10000 if app_port + 10000 <= 65000 else app_port + 1
    port = _find_available_port(
        "127.0.0.1",
        preferred_start,
        exclude={app_port},
        attempts=100,
        include_start=True,
    )
    if port is not None:
        return port
    return _find_available_port(
        "127.0.0.1",
        app_port,
        exclude={app_port},
        attempts=100,
        include_start=False,
    )


def _describe_port_occupants(port: int) -> list[str]:
    """Best-effort lookup of processes listening on TCP port (macOS/Linux)."""
    lsof_bin = shutil.which("lsof")
    if not lsof_bin:
        return []

    try:
        result = subprocess.run(
            [lsof_bin, "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    pids = list(dict.fromkeys(line.strip() for line in result.stdout.splitlines() if line.strip().isdigit()))
    if not pids:
        return []

    ps_bin = shutil.which("ps")
    details: list[str] = []
    for pid in pids:
        ppid = ""
        command = ""
        if ps_bin:
            try:
                ps_result = subprocess.run(
                    [ps_bin, "-ww", "-p", pid, "-o", "ppid=,command="],
                    capture_output=True,
                    text=True,
                    timeout=2.0,
                    check=False,
                )
                line = ps_result.stdout.strip()
                if line:
                    parts = line.split(None, 1)
                    ppid = parts[0]
                    command = parts[1].strip() if len(parts) > 1 else ""
            except (OSError, subprocess.SubprocessError):
                pass

        cwd = ""
        try:
            cwd_result = subprocess.run(
                [lsof_bin, "-a", "-p", pid, "-d", "cwd", "-Fn"],
                capture_output=True,
                text=True,
                timeout=2.0,
                check=False,
            )
            for cwd_line in cwd_result.stdout.splitlines():
                if cwd_line.startswith("n"):
                    cwd = cwd_line[1:].strip()
                    break
        except (OSError, subprocess.SubprocessError):
            pass

        meta: list[str] = []
        if ppid:
            meta.append(f"PPID {ppid}")
        if cwd:
            meta.append(f"目录: {cwd}")
        meta_text = f" ({', '.join(meta)})" if meta else ""
        if command:
            details.append(f"PID {pid}{meta_text}: {command}")
        else:
            details.append(f"PID {pid}{meta_text}")

    return details


def _format_port_conflict(*, service_label: str, host: str, port: int, hint: str) -> str:
    lines = [f"错误: {service_label}端口 {host}:{port} 已被占用，无法启动。"]
    occupants = _describe_port_occupants(port)
    if occupants:
        lines.append("  占用进程:")
        for item in occupants:
            lines.append(f"    - {item}")
    lines.append("  解决方式:")
    lines.append(f"    1) {hint}")
    lines.append("    2) 或先停止占用该端口的进程后再重试。")
    return "\n".join(lines)


def _connect_host_for(bind_host: str) -> str:
    return "127.0.0.1" if bind_host in {"", "0.0.0.0", "::"} else bind_host


def _detect_lan_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        return None
    return None


def _wait_for_http_ready(
    url: str,
    proc: subprocess.Popen[bytes],
    *,
    timeout: float = 20.0,
) -> bool:
    """Wait until an HTTP endpoint responds with 2xx/3xx or the process exits."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with opener.open(url, timeout=1.0) as response:
                if 200 <= response.status < 400:
                    return True
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(0.15)
    return False


def _wait_for_tcp_ready(
    host: str,
    port: int,
    proc: subprocess.Popen[bytes],
    *,
    timeout: float = 20.0,
) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            pass
        time.sleep(0.15)
    return False


def _spawn_process(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    stdout: int | None = None,
    stderr: int | None = None,
) -> subprocess.Popen[bytes]:
    kwargs: dict[str, object] = {
        "cwd": cwd,
        "env": env,
        "stdout": stdout,
        "stderr": stderr,
    }
    if os.name == "posix":
        kwargs["start_new_session"] = True
    return subprocess.Popen(cmd, **kwargs)  # type: ignore[arg-type]


def _signal_process_group(proc: subprocess.Popen[bytes], sig: int) -> None:
    if proc.poll() is not None:
        return
    if os.name == "posix":
        try:
            os.killpg(proc.pid, sig)
            return
        except ProcessLookupError:
            return
        except OSError:
            pass
    if sig == signal.SIGKILL:
        proc.kill()
    else:
        proc.terminate()


def _terminate_processes(processes: list[tuple[str, subprocess.Popen[bytes]]]) -> None:
    for _, proc in processes:
        _signal_process_group(proc, signal.SIGTERM)

    deadline = time.monotonic() + 5.0
    for _, proc in processes:
        if proc.poll() is not None:
            continue
        remaining = max(0.1, deadline - time.monotonic())
        try:
            proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            _signal_process_group(proc, signal.SIGKILL)
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                pass


@dataclass
class NgrokResult:
    process: subprocess.Popen[bytes] | None = None
    public_url: str | None = None
    inspect_url: str | None = None
    error: str | None = None


def _start_ngrok_tunnel(
    target_url: str,
    env: dict[str, str],
    *,
    timeout: float = 15.0,
) -> NgrokResult:
    """Start ngrok pointing to target_url and wait for its public HTTPS URL."""
    ngrok_bin = env.get("NGROK_BIN", "").strip() or shutil.which("ngrok")
    if not ngrok_bin:
        return NgrokResult(
            error=(
                "未检测到 ngrok 命令。请安装 ngrok（如 macOS: brew install ngrok/ngrok/ngrok），"
                "或配置 NGROK_ENABLED=false / 使用 --no-ngrok 关闭外网穿透。"
            )
        )

    cmd = [
        ngrok_bin,
        "http",
        target_url,
        "--log=stdout",
        "--log-format=json",
    ]
    authtoken = env.get("NGROK_AUTHTOKEN", "").strip()
    if authtoken:
        cmd.extend(["--authtoken", authtoken])

    domain = (env.get("NGROK_DOMAIN") or env.get("NGROK_URL") or "").strip()
    if domain:
        cmd.extend(["--url", domain])

    config_path = env.get("NGROK_CONFIG", "").strip()
    if config_path:
        cmd.extend(["--config", str(_resolve_path(config_path))])

    try:
        proc = _spawn_process(
            cmd,
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
    except OSError as exc:
        return NgrokResult(error=f"启动 ngrok 失败: {exc}")

    found_event = threading.Event()
    state: dict[str, str | None] = {
        "public_url": None,
        "inspect_url": None,
        "json_error": None,
        "fallback_error": None,
    }

    def _clean_error_text(raw_text: str) -> str:
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        return " ".join(lines)

    def _poll_inspect_tunnels(inspect_base: str) -> str | None:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(f"{inspect_base.rstrip('/')}/api/tunnels", timeout=1.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except (urllib.error.URLError, OSError, ValueError):
            return None

        tunnels = data.get("tunnels")
        if not isinstance(tunnels, list):
            return None
        https_url: str | None = None
        any_url: str | None = None
        for item in tunnels:
            if not isinstance(item, dict):
                continue
            public_url = item.get("public_url")
            if not isinstance(public_url, str) or not public_url:
                continue
            if public_url.startswith("https://"):
                https_url = public_url
                break
            if any_url is None:
                any_url = public_url
        return https_url or any_url

    def _reader() -> None:
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            text = raw_line.decode("utf-8", errors="replace").strip()
            if not text:
                continue
            try:
                payload = json.loads(text)
            except json.JSONDecodeError:
                cleaned = text.removeprefix("ERROR:").strip()
                if cleaned and (
                    "ERR_NGROK" in text
                    or text.upper().startswith("ERROR:")
                    or "failed to start tunnel" in text.lower()
                ):
                    if state["fallback_error"] is None:
                        state["fallback_error"] = cleaned
                continue

            msg = str(payload.get("msg", ""))
            url = payload.get("url")
            if msg == "started tunnel" and isinstance(url, str) and url:
                if state["public_url"] is None or url.startswith("https://"):
                    state["public_url"] = url
                    found_event.set()
            elif msg == "starting web service" and isinstance(payload.get("addr"), str):
                addr = payload["addr"]
                state["inspect_url"] = addr if addr.startswith("http") else f"http://{addr}"

            err = payload.get("err")
            if isinstance(err, str) and err.strip() and err.strip() != "<nil>":
                state["json_error"] = _clean_error_text(err)
            elif payload.get("lvl") in {"eror", "crit"} and msg and state["json_error"] is None:
                state["json_error"] = msg

    reader_thread = threading.Thread(target=_reader, name="ngrok-log-reader", daemon=True)
    reader_thread.start()

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if found_event.wait(timeout=0.15):
            break
        if state["inspect_url"] and state["public_url"] is None and proc.poll() is None:
            polled_url = _poll_inspect_tunnels(state["inspect_url"])
            if polled_url:
                state["public_url"] = polled_url
                found_event.set()
                break
        if proc.poll() is not None:
            reader_thread.join(timeout=1.0)
            detail = state["json_error"] or state["fallback_error"] or f"退出码 {proc.returncode}"
            return NgrokResult(error=f"ngrok 启动失败: {detail}")

    if state["public_url"]:
        return NgrokResult(
            process=proc,
            public_url=state["public_url"],
            inspect_url=state["inspect_url"],
        )

    _terminate_processes([("ngrok", proc)])
    detail = state["json_error"] or state["fallback_error"] or f"等待 {int(timeout)} 秒仍未获取到公网地址"
    return NgrokResult(error=f"ngrok 隧道建立超时: {detail}")


def _print_access_banner(
    *,
    env_file: Path | None,
    app_host: str,
    app_port: int,
    reload_enabled: bool,
    start_frontend: bool,
    start_backend: bool,
    internal_backend_port: int | None,
    ngrok_enabled: bool,
    ngrok_result: NgrokResult | None,
) -> None:
    connect_host = _connect_host_for(app_host)
    local_primary = f"http://{connect_host}:{app_port}"
    local_urls = [local_primary]
    if connect_host == "127.0.0.1":
        local_urls.append(f"http://localhost:{app_port}")

    lan_url: str | None = None
    if app_host in {"0.0.0.0", "::"}:
        lan_ip = _detect_lan_ip()
        if lan_ip:
            lan_url = f"http://{lan_ip}:{app_port}"

    if start_frontend and start_backend:
        mode_desc = "前后端统一入口（单端口 APP_PORT）"
        reload_desc = (
            "已开启（前端 Vite HMR + 后端 Uvicorn Reload）"
            if reload_enabled
            else "部分开启（前端 Vite HMR，后端热重载已关闭）"
        )
    elif start_backend:
        mode_desc = "仅后端模式（APP_PORT）"
        reload_desc = "已开启（后端 Uvicorn Reload）" if reload_enabled else "已关闭"
    else:
        mode_desc = "仅前端模式（APP_PORT）"
        reload_desc = "已开启（前端 Vite HMR）"

    lines = [
        "",
        "=" * 64,
        "新媒体自动化内容管理平台已启动",
        "-" * 64,
        f"  运行模式 : {mode_desc}",
        f"  环境配置 : {env_file if env_file is not None else '内置默认配置'}",
        f"  自动热更 : {reload_desc}",
        f"  本地访问 : {'  |  '.join(local_urls)}",
    ]
    if lan_url:
        lines.append(f"  局域网   : {lan_url}")
    if start_backend:
        lines.append(f"  接口文档 : {local_primary}/docs")
        lines.append(f"  健康检查 : {local_primary}/api/health")
    if internal_backend_port is not None:
        lines.append(f"  内部后端 : http://127.0.0.1:{internal_backend_port} (已通过 APP_PORT 代理)")

    if not ngrok_enabled:
        lines.append("  外网访问 : 未启用（可通过 NGROK_ENABLED=true 或移除 --no-ngrok 开启）")
    elif ngrok_result and ngrok_result.public_url:
        lines.append(f"  外网访问 : {ngrok_result.public_url}  (ngrok)")
        if ngrok_result.inspect_url:
            lines.append(f"  隧道面板 : {ngrok_result.inspect_url}")
    elif ngrok_result and ngrok_result.error:
        lines.append(f"  外网访问 : 未就绪（{ngrok_result.error}）")

    lines.extend(["=" * 64, "按 Ctrl+C 停止全部服务", ""])
    print("\n".join(lines), flush=True)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="一键启动本地前后端服务，默认加载 .env、开启热更新、统一通过 APP_PORT 访问并开启 ngrok 外网穿透。"
    )
    parser.add_argument(
        "--env-file",
        default=None,
        help="指定要加载的环境变量文件（默认使用 .env，不存在时自动从 .env.example 生成）。",
    )
    parser.add_argument(
        "--backend-only",
        action="store_true",
        help="仅启动后端服务（直接监听 APP_PORT，若已构建前端则同时托管静态页面）。",
    )
    parser.add_argument(
        "--frontend-only",
        action="store_true",
        help="仅启动前端开发服务（监听 APP_PORT）。",
    )
    parser.add_argument(
        "--no-reload",
        action="store_true",
        help="关闭后端 uvicorn 自动热重载。",
    )
    ngrok_group = parser.add_mutually_exclusive_group()
    ngrok_group.add_argument(
        "--ngrok",
        action="store_true",
        help="强制开启 ngrok 外网访问隧道（覆盖 NGROK_ENABLED）。",
    )
    ngrok_group.add_argument(
        "--no-ngrok",
        action="store_true",
        help="关闭 ngrok 外网访问隧道（仅本地访问）。",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.backend_only and args.frontend_only:
        print("错误: --backend-only 和 --frontend-only 不能同时使用。", file=sys.stderr)
        return 2

    try:
        env_file, created_default_env = _prepare_env_file(args.env_file)
    except FileNotFoundError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1

    env = _build_env(env_file)
    app_host = env.get("APP_HOST", "127.0.0.1").strip() or "127.0.0.1"
    raw_app_port = env.get("APP_PORT", "8000").strip()
    try:
        app_port = int(raw_app_port)
        if not (1 <= app_port <= 65535):
            raise ValueError
    except ValueError:
        print(f"错误: APP_PORT 配置无效: {raw_app_port!r}（需要 1-65535 的整数）。", file=sys.stderr)
        return 1

    reload_enabled = False if args.no_reload else _parse_bool(env.get("APP_RELOAD"), True)
    if args.ngrok:
        ngrok_enabled = True
    elif args.no_ngrok:
        ngrok_enabled = False
    else:
        ngrok_enabled = _parse_bool(env.get("NGROK_ENABLED"), True)

    start_backend = not args.frontend_only
    start_frontend = not args.backend_only

    python_bin: str | None = None
    if start_backend:
        python_bin = _find_python_executable()
        if not _has_backend_deps(python_bin):
            print(
                f"错误: 当前 Python 环境 ({python_bin}) 缺少后端依赖。\n"
                "请先安装依赖: python3 -m pip install -r requirements.txt",
                file=sys.stderr,
            )
            return 1

    npm_bin: str | None = None
    if start_frontend:
        npm_bin = shutil.which("npm")
        if not npm_bin:
            print("错误: 未找到 npm，请先安装 Node.js 18+ 和 npm。", file=sys.stderr)
            return 1
        if not (ROOT / "frontend" / "node_modules").is_dir():
            print(
                "错误: 未检测到 frontend/node_modules。\n"
                "请先安装前端依赖: npm install --prefix frontend",
                file=sys.stderr,
            )
            return 1

    if created_default_env and env_file is not None:
        print(f"[start] 未检测到 .env，已自动从 .env.example 生成默认配置: {env_file}", flush=True)
    elif env_file is not None:
        print(f"[start] 使用环境配置: {env_file}", flush=True)
    else:
        print("[start] 未找到 .env / .env.example，使用内置默认配置", flush=True)

    if _is_port_in_use(app_host, app_port):
        suggested_port = _find_available_port(app_host, app_port)
        if suggested_port is not None:
            hint = (
                f"换用空闲端口启动: APP_PORT={suggested_port} ./start.sh"
                f"（或修改 .env 中的 APP_PORT={suggested_port}）"
            )
        else:
            hint = "修改 .env 中的 APP_PORT 或通过 APP_PORT=<空闲端口> ./start.sh 指定其他端口"
        print(
            _format_port_conflict(
                service_label="应用统一入口",
                host=app_host,
                port=app_port,
                hint=hint,
            ),
            file=sys.stderr,
        )
        return 1

    internal_backend_port: int | None = None
    if start_backend and start_frontend:
        raw_internal = env.get("BACKEND_INTERNAL_PORT", "").strip()
        if raw_internal:
            try:
                internal_backend_port = int(raw_internal)
                if not (1 <= internal_backend_port <= 65535) or internal_backend_port == app_port:
                    raise ValueError
            except ValueError:
                print(
                    f"错误: BACKEND_INTERNAL_PORT 配置无效: {raw_internal!r}（需要 1-65535 且不能与 APP_PORT 相同）。",
                    file=sys.stderr,
                )
                return 1
            if _is_port_in_use("127.0.0.1", internal_backend_port):
                print(
                    _format_port_conflict(
                        service_label="内部后端服务",
                        host="127.0.0.1",
                        port=internal_backend_port,
                        hint="取消设置 BACKEND_INTERNAL_PORT 以自动分配空闲端口，或指定其他端口",
                    ),
                    file=sys.stderr,
                )
                return 1
        else:
            internal_backend_port = _pick_internal_backend_port(app_port)
            if internal_backend_port is None:
                print("错误: 未能自动分配内部后端空闲端口，请手动设置 BACKEND_INTERNAL_PORT。", file=sys.stderr)
                return 1

    core_processes: list[tuple[str, subprocess.Popen[bytes]]] = []
    ngrok_process: subprocess.Popen[bytes] | None = None
    stop_requested = False

    def _handle_signal(_signum: int, _frame: object) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    connect_host = _connect_host_for(app_host)
    try:
        if start_backend and python_bin is not None:
            backend_host = "127.0.0.1" if start_frontend else app_host
            backend_port = internal_backend_port if start_frontend and internal_backend_port else app_port
            backend_cmd = [
                python_bin,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                backend_host,
                "--port",
                str(backend_port),
            ]
            if reload_enabled:
                backend_cmd.extend(["--reload", "--reload-dir", "app"])
            print(
                f"[start] 启动后端服务: http://{backend_host}:{backend_port} (Python: {python_bin})",
                flush=True,
            )
            backend_proc = _spawn_process(backend_cmd, cwd=ROOT / "backend", env=env)
            core_processes.append(("backend", backend_proc))

            backend_health_url = f"http://{_connect_host_for(backend_host)}:{backend_port}/api/health"
            if not _wait_for_http_ready(backend_health_url, backend_proc, timeout=20.0):
                print("错误: 后端服务未能正常就绪，已停止启动。", file=sys.stderr)
                return backend_proc.poll() or 1

        if start_frontend and npm_bin is not None:
            frontend_env = dict(env)
            frontend_env["APP_HOST"] = app_host
            frontend_env["APP_PORT"] = str(app_port)
            frontend_env["FRONTEND_PORT"] = str(app_port)
            if internal_backend_port is not None:
                frontend_env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{internal_backend_port}"

            frontend_cmd = [
                npm_bin,
                "run",
                "dev",
                "--",
                "--host",
                app_host,
                "--port",
                str(app_port),
                "--strictPort",
            ]
            print(f"[start] 启动统一入口服务 (Vite HMR): http://{connect_host}:{app_port}", flush=True)
            frontend_proc = _spawn_process(frontend_cmd, cwd=ROOT / "frontend", env=frontend_env)
            core_processes.append(("frontend", frontend_proc))

            if start_backend:
                ready = _wait_for_http_ready(
                    f"http://{connect_host}:{app_port}/api/health",
                    frontend_proc,
                    timeout=20.0,
                )
            else:
                ready = _wait_for_tcp_ready(connect_host, app_port, frontend_proc, timeout=20.0)
            if not ready:
                print("错误: 前端入口服务未能正常就绪，已停止启动。", file=sys.stderr)
                return frontend_proc.poll() or 1

        ngrok_result: NgrokResult | None = None
        if ngrok_enabled and not stop_requested:
            print(f"[start] 正在通过 ngrok 映射外网隧道 -> http://{connect_host}:{app_port} ...", flush=True)
            ngrok_result = _start_ngrok_tunnel(f"http://{connect_host}:{app_port}", env)
            ngrok_process = ngrok_result.process

        time.sleep(0.25)
        if not stop_requested:
            _print_access_banner(
                env_file=env_file,
                app_host=app_host,
                app_port=app_port,
                reload_enabled=reload_enabled,
                start_frontend=start_frontend,
                start_backend=start_backend,
                internal_backend_port=internal_backend_port,
                ngrok_enabled=ngrok_enabled,
                ngrok_result=ngrok_result,
            )

        ngrok_exit_reported = False
        while not stop_requested:
            for name, proc in core_processes:
                code = proc.poll()
                if code is not None:
                    print(f"[start] {name} 进程已退出 (code={code})，正在停止其余服务...", flush=True)
                    return code
            if ngrok_process is not None and not ngrok_exit_reported:
                ngrok_code = ngrok_process.poll()
                if ngrok_code is not None:
                    ngrok_exit_reported = True
                    print(
                        f"[start] 警告: ngrok 隧道进程已退出 (code={ngrok_code})，本地服务继续运行。",
                        flush=True,
                    )
            time.sleep(0.2)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        all_processes = list(core_processes)
        if ngrok_process is not None:
            all_processes.append(("ngrok", ngrok_process))
        _terminate_processes(all_processes)


if __name__ == "__main__":
    raise SystemExit(main())
