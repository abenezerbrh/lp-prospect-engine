import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import threading


from flask import Flask, render_template, request, jsonify
from database import query_prospects, get_tier_summary, get_stats, get_connection

from dashboard import file_pipeline
from pathlib import Path
import pandas as pd

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'templates')
)


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/api/stats")
def api_stats():
    stats = get_stats()
    tiers = get_tier_summary()
    return jsonify({"stats": stats, "tiers": tiers})


@app.route("/api/prospects")
def api_prospects():
    tier = request.args.get("tier") or None
    region = request.args.get("region") or None
    is_lp = request.args.get("is_lp")
    min_score = request.args.get("min_score")
    limit = int(request.args.get("limit", 200))

    if is_lp == "true":
        is_lp = True
    elif is_lp == "false":
        is_lp = False
    else:
        is_lp = None

    if min_score:
        min_score = float(min_score)
    else:
        min_score = None

    prospects = query_prospects(
        tier=tier,
        region=region,
        min_score=min_score,
        is_lp=is_lp,
        limit=limit
    )
    return jsonify(prospects)


@app.route("/api/prospect/<int:prospect_id>")
def api_prospect_detail(prospect_id):
    conn = get_connection()
    conn.row_factory = __import__('sqlite3').Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM prospects WHERE id = ?", (prospect_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return jsonify(dict(row))
    return jsonify({"error": "Not found"}), 404


@app.route("/api/regions")
def api_regions():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT region FROM prospects WHERE region IS NOT NULL ORDER BY region")
    rows = cursor.fetchall()
    conn.close()
    return jsonify([r[0] for r in rows])


@app.route("/api/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]

    if not file.filename.endswith((".csv", ".xlsx", ".xls")):
        return jsonify({"error": "Only CSV or Excel files are accepted"}), 400

    upload_path = Path("data/raw/uploaded_contacts.csv")
    os.makedirs(upload_path.parent, exist_ok=True)

    # Convert Excel to CSV if needed
    if file.filename.endswith((".xlsx", ".xls")):
        df = pd.read_excel(file)
        df.to_csv(upload_path, index=False)
    else:
        file.save(upload_path)

    # Run the pipeline in a background thread so the request doesn't time out
    def run():
        try:
            cost =file_pipeline(upload_path)
            last_run_cost = f"${cost:.4f}"

        except Exception as e:
            print(f"Pipeline error: {e}")

    threading.Thread(target=run).start()

    return jsonify({"message": "File uploaded. Pipeline is running — refresh the page in a few minutes to see the new data."})


if __name__ == "__main__":
    print("Starting PaceZero LP Dashboard...")
    print("Open http://localhost:5000 in your browser")
    app.run(debug=True, port=5000)