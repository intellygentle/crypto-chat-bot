# simple CLI to add a new project JSON into projects/
import os
import json
import sys
from pathlib import Path

PROJECTS_DIR = Path("./projects")
PROJECTS_DIR.mkdir(exist_ok=True)

def add_project(data: dict):
    name = data.get("project") or data.get("name") or "unknown"
    fname = PROJECTS_DIR / f"{name}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved project to {fname}")

def main():
    if len(sys.argv) < 2:
        print("Usage: python projects/cli_add_project.py <json-file>")
        return
    jfile = Path(sys.argv[1])
    if not jfile.exists():
        print(f"{jfile} not found.")
        return
    data = json.loads(jfile.read_text(encoding="utf-8"))
    add_project(data)

if __name__ == "__main__":
    main()
