"""
Запуск MCP сервера для Claude Desktop / Claude Code (stdio):

    python -m mcp_server
"""
import os
import sys
from pathlib import Path

# Работаем из корня проекта, чтобы нашлись .env и booking.db
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from mcp_server.server import mcp  # noqa: E402

if __name__ == "__main__":
    mcp.run()  # stdio
