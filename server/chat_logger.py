import logging
import subprocess
from pathlib import Path


def setup_chat_logging(
    log_path: str = "chat-session.log",
    open_terminal: bool = True,
) -> tuple[logging.Logger, subprocess.Popen | None]:
    path = Path(log_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("chat_session")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.FileHandler(path, encoding="utf-8", mode="w")
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(message)s")
        )
        logger.addHandler(handler)

    terminal = None

    if open_terminal:
        try:
            terminal = _open_log_terminal(path)
        except OSError:
            logger.exception("Could not open the log terminal.")

    return logger, terminal


def _open_log_terminal(path: Path) -> subprocess.Popen:
    escaped_path = str(path).replace("'", "''")

    return subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            f"Get-Content -LiteralPath '{escaped_path}' "
            "-Encoding utf8 -Tail 50 -Wait",
        ],
        creationflags=subprocess.CREATE_NEW_CONSOLE,
    )


def close_log_terminal(terminal: subprocess.Popen | None) -> None:
    if terminal is not None and terminal.poll() is None:
        terminal.terminate()
        terminal.wait()