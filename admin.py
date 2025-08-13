# admin.py
import os
import json
from pathlib import Path
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

from ingest import ingest_directory
from utils import load_projects

load_dotenv()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "adminpass")
DOCS_DIR = Path("docs")
PROJECTS_DIR = Path("projects")
VECTOR_DIR = Path("vector_store")

ALLOWED_EXT = {".pdf", ".docx", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}

admin_bp = Blueprint("admin", __name__, template_folder="templates")

def is_logged_in():
    return session.get("admin_authenticated", False)

@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        pwd = request.form.get("password", "")
        if pwd == ADMIN_PASSWORD:
            session["admin_authenticated"] = True
            return redirect(url_for("admin.dashboard"))
        else:
            flash("Invalid password", "error")
            return redirect(url_for("admin.login"))
    return render_template("admin_login.html")

@admin_bp.route("/logout")
def logout():
    session.pop("admin_authenticated", None)
    flash("Logged out", "info")
    return redirect(url_for("admin.login"))

@admin_bp.route("/")
def index():
    return redirect(url_for("admin.login"))

@admin_bp.route("/dashboard")
def dashboard():
    if not is_logged_in():
        return redirect(url_for("admin.login"))
    projects = load_projects()
    return render_template("admin_dashboard.html", projects=projects)

@admin_bp.route("/upload", methods=["GET", "POST"])
def upload():
    if not is_logged_in():
        return redirect(url_for("admin.login"))
    if request.method == "POST":
        file = request.files.get("file")
        target_project = request.form.get("project_key")  # optional
        if not file:
            flash("No file selected", "error")
            return redirect(url_for("admin.upload"))
        filename = secure_filename(file.filename)
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXT:
            flash(f"Unsupported file extension: {ext}", "error")
            return redirect(url_for("admin.upload"))
        # Determine save path: if project specified, use subfolder under docs
        save_dir = DOCS_DIR / (target_project or "")
        save_dir.mkdir(parents=True, exist_ok=True)
        filepath = save_dir / filename
        file.save(str(filepath))
        flash(f"Saved {filename}", "success")
        # optionally ingest incremental: append to existing vector store
        try:
            from vectorstore import VectorStore
            vs = VectorStore(str(VECTOR_DIR))
            ingest_directory(str(filepath.parent), vs, rebuild=False)
            flash("Ingested uploaded file into vector store.", "success")
        except Exception as e:
            flash(f"Upload saved but ingestion failed: {e}", "warning")
        return redirect(url_for("admin.dashboard"))
    projects = load_projects()
    return render_template("admin_upload.html", projects=projects)

@admin_bp.route("/projects/new", methods=["GET", "POST"])
def project_new():
    if not is_logged_in():
        return redirect(url_for("admin.login"))
    if request.method == "POST":
        try:
            data = {
                "project": request.form.get("project_key"),
                "name": request.form.get("name"),
                "rpc": request.form.get("rpc"),
                "explorer": request.form.get("explorer"),
                "faucet": request.form.get("faucet"),
                "notes": request.form.get("notes")
            }
            key = data["project"] or data["name"]
            fname = PROJECTS_DIR / f"{key}.json"
            PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
            with open(fname, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            flash(f"Saved project {key}", "success")
            return redirect(url_for("admin.dashboard"))
        except Exception as e:
            flash(f"Failed to save project: {e}", "error")
            return redirect(url_for("admin.project_new"))
    return render_template("admin_project_new.html")

@admin_bp.route("/rebuild", methods=["POST"])
def rebuild():
    if not is_logged_in():
        return redirect(url_for("admin.login"))
    from vectorstore import VectorStore
    vs = VectorStore(str(VECTOR_DIR))
    try:
        ingest_directory(str(DOCS_DIR), vs, rebuild=True)
        flash("Rebuilt index from docs", "success")
    except Exception as e:
        flash(f"Rebuild failed: {e}", "error")
    return redirect(url_for("admin.dashboard"))
