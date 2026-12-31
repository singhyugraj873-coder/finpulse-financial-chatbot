from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ZIP_NAME = "bcg_genai_financial_chatbot_submission.zip"
EXCLUDE_DIRS = {"__pycache__", ".git", ".venv", "venv", ".pytest_cache"}


def main() -> None:
    zip_path = ROOT / ZIP_NAME
    added: list[str] = []

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in sorted(ROOT.rglob("*")):
            if item.is_dir() or item == zip_path:
                continue
            if any(part in EXCLUDE_DIRS for part in item.parts):
                continue
            if item.suffix == ".pyc":
                continue
            arcname = f"finpulse-chatbot/{item.relative_to(ROOT).as_posix()}"
            zf.write(item, arcname)
            added.append(arcname)

    size_kb = zip_path.stat().st_size / 1024
    print(f"Created {ZIP_NAME} ({size_kb:.1f} KB) with {len(added)} files:")
    for name in added:
        print(f"  - {name}")


if __name__ == "__main__":
    main()
