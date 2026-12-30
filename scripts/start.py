"""Start the backend and Vite dev server from one repository-root command."""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENV_FILE = ROOT / ".env"
EXAMPLE_ENV_FILE = ROOT / ".env.example"


def _resolve_path(raw: str) -> Path:
    path = Path(raw).expanduser()
    return path if path.is_absolute() else ROOT / path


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


def _frontend_host_and_port(env: dict[str, str]) -> tuple[str, int]:
    origin = env.get("FRONTEND_ORIGIN", "http://localhost:5173")
    parsed = urlparse(origin)
    host = env.get("FRONTEND_HOST") or parsed.hostname or "127.0.0.1"
    port = int(env.get("FRONTEND_PORT") or parsed.port or 5173)
    return host, port


def _terminate_processes(processes: list[tuple[str, subprocess.Popen[bytes]]]) -> None:
    for _, proc in processes:
        if proc.poll() is None:
            proc.terminate()

    deadline = time.monotonic() + 5.0
    for _, proc in processes:
        if proc.poll() is not None:
            continue
        remaining = max(0.1, deadline - time.monotonic())
        try:
            proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="一键启动本地前后端开发服务，默认自动使用项目根目录 .env 配置。"
    )
    parser.add_argument(
        "--env-file",
        default=None,
        help="指定要加载的环境变量文件（默认使用 .env，不存在时自动从 .env.example 生成）。",
    )
    parser.add_argument(
        "--backend-only",
        action="store_true",
        help="仅启动后端服务。",
    )
    parser.add_argument(
        "--frontend-only",
        action="store_true",
        help="仅启动前端服务。",
    )
    parser.add_argument(
        "--no-reload",
        action="store_true",
        help="关闭后端 uvicorn 自动热重载。",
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
    app_host = env.get("APP_HOST", "127.0.0.1")
    app_port = env.get("APP_PORT", "8000")
    frontend_host, frontend_port = _frontend_host_and_port(env)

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

    processes: list[tuple[str, subprocess.Popen[bytes]]] = []
    if start_backend and python_bin is not None:
        backend_cmd = [
            python_bin,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            app_host,
            "--port",
            str(app_port),
        ]
        if not args.no_reload:
            backend_cmd.append("--reload")
        print(f"[start] 后端服务: http://{app_host}:{app_port} (Python: {python_bin})", flush=True)
        processes.append(("backend", subprocess.Popen(backend_cmd, cwd=ROOT / "backend", env=env)))

    if start_frontend and npm_bin is not None:
        frontend_cmd = [
            npm_bin,
            "run",
            "dev",
            "--",
            "--host",
            frontend_host,
            "--port",
            str(frontend_port),
        ]
        print(f"[start] 前端服务: http://{frontend_host}:{frontend_port}", flush=True)
        processes.append(("frontend", subprocess.Popen(frontend_cmd, cwd=ROOT / "frontend", env=env)))

    stop_requested = False

    def _handle_signal(_signum: int, _frame: object) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    try:
        while not stop_requested:
            for name, proc in processes:
                code = proc.poll()
                if code is not None:
                    print(f"[start] {name} 进程已退出 (code={code})，正在停止其余服务...", flush=True)
                    return code
            time.sleep(0.2)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        _terminate_processes(processes)


if __name__ == "__main__":
    raise SystemExit(main())
