
# # app.py
# import os
# from pathlib import Path
# from dotenv import load_dotenv
# from flask import Flask, render_template, request, jsonify

# from vectorstore import VectorStore
# from ingest import auto_ingest_if_empty, ingest_directory
# from utils import simple_chat_prompt, load_projects
# from llm_runner import generate_answer

# load_dotenv()

# FLASK_DEBUG = os.getenv("FLASK_DEBUG", "True") == "True"
# PORT = int(os.getenv("PORT", "5000"))
# SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-prod")

# DOCS_DIR = Path(os.getcwd()) / "docs"
# PROJECTS_DIR = Path(os.getcwd()) / "projects"
# VECTOR_DIR = Path(os.getcwd()) / "vector_store"

# app = Flask(__name__, static_folder="static", template_folder="templates")
# app.secret_key = SECRET_KEY

# # Initialize vectorstore
# vs = VectorStore(str(VECTOR_DIR))

# # Always try initial ingestion at startup
# added, removed = auto_ingest_if_empty(str(DOCS_DIR), vs)
# if added or removed:
#     print(f"[startup_sync] Added: {len(added)}, Removed: {len(removed)}")

# @app.route("/")
# def index():
#     projects = load_projects()
#     return render_template("index.html", projects=projects)

# # @app.route("/send_message", methods=["POST"])
# # def send_message():
#     payload = request.get_json(force=True)
#     user_message = payload.get("message", "").strip()
#     project = payload.get("project")

#     if not user_message:
#         return jsonify({"response": "Please send a non-empty message."})

#     # Always sync before answering
#     added_files, removed_files = auto_ingest_if_empty(str(DOCS_DIR), vs)
#     if added_files or removed_files:
#         print(f"[query_sync] Added: {len(added_files)}, Removed: {len(removed_files)}")

#     if vs.index_is_empty():
#         return jsonify({"response": "Knowledge base empty. Upload docs via Admin > Upload and click Rebuild Index."})

#     # Try project-scoped retrieval with fallback
#     filters = {"project": project} if project else None
#     hits = vs.search(user_message, top_k=6, metadata_filter=filters)
#     if project and not hits:
#         hits = vs.search(user_message, top_k=6, metadata_filter=None)

#     context_texts = []
#     for h in hits:
#         txt = h.get("text", "")
#         src = h.get("source", "")
#         snippet = txt if len(txt) < 800 else txt[:800] + "..."
#         context_texts.append(f"Source: {src}\n\n{snippet}")

#     prompt = simple_chat_prompt(user_message, context_texts, project=project)

#     print(f"[LLM Query] User: {user_message} | Project: {project or 'None'}")
#     if added_files:
#         for f in added_files:
#             print(f"   [INGEST] Added/Updated: {f}")
#     if removed_files:
#         for f in removed_files:
#             print(f"   [INGEST] Removed: {f}")

#     try:
#         result = generate_answer(prompt)
#     except Exception as e:
#         return jsonify({"response": f"Error calling LLM providers: {e}"})

#     # If runner instructs to use Puter client-side
#     if isinstance(result, dict) and result.get("usePuter"):
#         return jsonify({"usePuter": True, "prompt": result.get("prompt")})

#     return jsonify({"response": result})

# @app.route("/send_message", methods=["POST"])
# def send_message():
#     payload = request.get_json(force=True)
#     user_message = payload.get("message", "").strip()
#     project = payload.get("project")

#     if not user_message:
#         return jsonify({"response": "Please send a non-empty message."})

#     # Always sync with docs before every query
#     added_files, removed_files = auto_ingest_if_empty(str(DOCS_DIR), vs)
#     if added_files or removed_files:
#         print("[query_ingest_log] Sync changes detected during query:")
#         for f in added_files:
#             print(f"   [ADDED/UPDATED] {f}")
#         for f in removed_files:
#             print(f"   [REMOVED] {f}")

#     if vs.index_is_empty():
#         return jsonify({"response": "Knowledge base empty. Upload docs via Admin > Upload and click Rebuild Index."})

#     # 🔹 Pull ALL chunks from ALL docs in the vector store
#     full_context_chunks = []
#     for meta in vs.metadata:
#         if project and meta.get("project") != project:
#             continue  # project filter if set
#         text = meta.get("text", "")
#         src = meta.get("source", "")
#         snippet = text if len(text) < 1000 else text[:1000] + "..."
#         full_context_chunks.append(f"Source: {src}\n\n{snippet}")

#     if not full_context_chunks:
#         return jsonify({"response": "No relevant context found in documents."})

#     # Build the prompt with the *entire* document base
#     prompt = simple_chat_prompt(user_message, full_context_chunks, project=project)

#     try:
#         result = generate_answer(prompt)
#     except Exception as e:
#         return jsonify({"response": f"Error calling LLM providers: {e}"})

#     if isinstance(result, dict) and result.get("usePuter"):
#         return jsonify({"usePuter": True, "prompt": result.get("prompt")})

#     return jsonify({"response": result})

# # Rebuild endpoint (admin only in prod)
# @app.route("/rebuild_index", methods=["POST"])
# def rebuild_index():
#     try:
#         ingest_directory(str(DOCS_DIR), vs, rebuild=True)
#         return jsonify({"status": "ok", "message": "Rebuilt vector store from docs."})
#     except Exception as e:
#         return jsonify({"status": "error", "message": str(e)}), 500

# # Register admin blueprint (admin.py must be present)
# from admin import admin_bp
# app.register_blueprint(admin_bp, url_prefix="/admin")

# if __name__ == "__main__":
#     app.run(debug=FLASK_DEBUG, host="0.0.0.0", port=PORT)


# app.py
import os
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify

from vectorstore import VectorStore
from ingest import auto_ingest_if_empty, ingest_directory
from utils import simple_chat_prompt, load_projects
from doc_reasoner import build_context_for_query
from llm_runner import generate_answer

load_dotenv()

FLASK_DEBUG = os.getenv("FLASK_DEBUG", "True") == "True"
PORT = int(os.getenv("PORT", "5000"))
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-prod")

DOCS_DIR = Path(os.getcwd()) / "docs"
PROJECTS_DIR = Path(os.getcwd()) / "projects"
VECTOR_DIR = Path(os.getcwd()) / "vector_store"

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = SECRET_KEY

# Initialize vectorstore
vs = VectorStore(str(VECTOR_DIR))

# Always sync at startup
added, removed = auto_ingest_if_empty(str(DOCS_DIR), vs)
if added or removed:
    print(f"[startup_sync] Added: {len(added)}, Removed: {len(removed)}")

@app.route("/")
def index():
    projects = load_projects()
    return render_template("index.html", projects=projects)

@app.route("/send_message", methods=["POST"])
def send_message():
    payload = request.get_json(force=True)
    user_message = payload.get("message", "").strip()
    project = payload.get("project")

    if not user_message:
        return jsonify({"response": "Please send a non-empty message."})

    # Keep index synced before query
    added_files, removed_files = auto_ingest_if_empty(str(DOCS_DIR), vs)
    if added_files or removed_files:
        print(f"[query_sync] Added: {len(added_files)}, Removed: {len(removed_files)}")
        for f in added_files:
            print(f"   [INGEST] Added/Updated: {f}")
        for f in removed_files:
            print(f"   [INGEST] Removed: {f}")

    if vs.index_is_empty():
        return jsonify({"response": "Knowledge base empty. Upload docs via Admin > Upload and click Rebuild Index."})

    # Build reconciled context using doc_reasoner
    # pass entire metadata list so reasoner can analyze per-source
    metadata_list = vs.metadata  # expects a list of dicts with 'source', 'text', 'file_hash', 'project'...
    context_blocks = build_context_for_query(metadata_list, user_message, project=project)

    # If reasoner produced no context (edge case), fall back to previous behavior: return short message
    if not context_blocks:
        return jsonify({"response": "No document context available to answer this question."})

    prompt = simple_chat_prompt(user_message, context_blocks, project=project)

    # Log reconciliation summary (first block)
    print("[REASONER] Reconciliation summary:")
    print(context_blocks[0][:1000])  # print a truncated summary for quick debug

    try:
        result = generate_answer(prompt)
    except Exception as e:
        return jsonify({"response": f"Error calling LLM providers: {e}"})

    if isinstance(result, dict) and result.get("usePuter"):
        return jsonify({"usePuter": True, "prompt": result.get("prompt")})

    return jsonify({"response": result})

@app.route("/rebuild_index", methods=["POST"])
def rebuild_index():
    try:
        ingest_directory(str(DOCS_DIR), vs, rebuild=True)
        return jsonify({"status": "ok", "message": "Rebuilt vector store from docs."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# admin blueprint registration (unchanged)
from admin import admin_bp
app.register_blueprint(admin_bp, url_prefix="/admin")

if __name__ == "__main__":
    app.run(debug=FLASK_DEBUG, host="0.0.0.0", port=PORT)
