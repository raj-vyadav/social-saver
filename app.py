"""
Social Saver Bot - Backend
WhatsApp webhook + AI categorization + REST API for dashboard
"""

import os
import re
import json
import sqlite3
import requests
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client
from groq import Groq
from datetime import datetime, UTC

app = Flask(__name__, static_folder="frontend", static_url_path="")
CORS(app)

# ── Config (set via environment variables) ──────────────────────────────────
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_NUMBER")

# openai.api_key = OPENAI_API_KEY

DB_PATH = "social_saver.db"

emoji = "📌"

# ── Database ────────────────────────────────────────────────────────────────
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS saves (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            platform TEXT,
            category TEXT,
            summary TEXT,
            raw_text TEXT,
            thumbnail TEXT,
            saved_at TEXT,
            phone TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_to_db(record: dict) -> int:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO saves (url, platform, category, summary, raw_text, thumbnail, saved_at, phone)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        record["url"], record["platform"], record["category"],
        record["summary"], record["raw_text"], record.get("thumbnail", ""),
        datetime.now(UTC).isoformat(), record.get("phone", "")
    ))
    conn.commit()
    row_id = c.lastrowid
    conn.close()
    return row_id

def fetch_all(search="", category=""):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    query = "SELECT * FROM saves WHERE 1=1"
    params = []
    if search:
        query += " AND (summary LIKE ? OR category LIKE ? OR url LIKE ?)"
        s = f"%{search}%"
        params += [s, s, s]
    if category and category != "All":
        query += " AND category = ?"
        params.append(category)
    query += " ORDER BY saved_at DESC"
    c.execute(query, params)
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows

def fetch_random():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM saves ORDER BY RANDOM() LIMIT 1")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

# ── Link Detection ──────────────────────────────────────────────────────────
def detect_platform(url: str) -> str:
    if "instagram.com" in url:
        return "instagram"
    if "twitter.com" in url or "x.com" in url:
        return "twitter"
    return "article"

def extract_metadata(url: str) -> dict:
    """
    Try to fetch Open Graph metadata from the URL.
    For Instagram, we parse what's publicly available.
    """
    meta = {"title": "", "description": "", "image": ""}
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; SocialSaverBot/1.0)"}
        r = requests.get(url, headers=headers, timeout=8)
        html = r.text

        # OG description
        og_desc = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']', html)
        og_title = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\'](.*?)["\']', html)
        og_img   = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\'](.*?)["\']', html)

        if og_desc:  meta["description"] = og_desc.group(1)
        if og_title: meta["title"]       = og_title.group(1)
        if og_img:   meta["image"]       = og_img.group(1)
    except Exception as e:
        print(f"[metadata] error: {e}")
    return meta

# ── AI Layer ────────────────────────────────────────────────────────────────
def ai_process(url: str, raw_text: str, platform: str) -> dict:
    try:
        prompt = f"""
You are analyzing a saved social media link.

Platform: {platform}
Content: {raw_text[:1200] or "(no text)"}

Tasks:
1. Create a SHORT category name (1-2 words).
2. Write a 1-sentence summary (max 20 words).

Respond ONLY in JSON:
{{"category": "...", "summary": "..."}}
"""

        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You categorize and summarize content."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )

        content = response.choices[0].message.content

        match = re.search(r'\{.*\}', content, re.DOTALL)
        if match:
            result = json.loads(match.group())
            return {
                "category": result.get("category", "Other"),
                "summary": result.get("summary", "Saved content.")
            }

        return {"category": "Other", "summary": "Saved content."}

    except Exception as e:
        print(f"[ai] groq error: {e}")
        return {"category": "Other", "summary": f"A {platform} post."}  
# ── WhatsApp Webhook ────────────────────────────────────────────────────────
@app.route("/webhook", methods=["POST"])
def whatsapp_webhook():
    incoming = request.form.get("Body", "").strip()
    sender   = request.form.get("From", "")

    resp = MessagingResponse()
    msg = resp.message()

    # Extract URL from message
    urls = re.findall(r'https?://[^\s]+', incoming)
    if not urls:
        msg.body("👋 Hey! Send me an Instagram, Twitter, or article link and I'll save it for you.")
        return str(resp)

    url = urls[0]
    platform = detect_platform(url)
    meta = extract_metadata(url)
    # Use whatever the user typed (minus the URL) as extra context
    user_context = incoming.replace(url, "").strip()
    raw_text = user_context or meta["description"] or meta["title"] or f"A post from {platform}"
    ai = ai_process(url, raw_text, platform)
    if user_context:
       ai["summary"] = user_context
    emoji = "📌"

    record = {
        "url": url,
        "platform": platform,
        "category": ai["category"],
        "summary": ai["summary"],
        "raw_text": raw_text,
        "thumbnail": meta["image"],
        "phone": sender
    }
    save_to_db(record)

    reply = (
        f"{emoji} Got it! Saved to your *{ai['category']}* bucket.\n\n"
        f"📝 _{ai['summary']}_\n\n"
        f"🔗 View your dashboard: https://your-app.com"
    )
    msg.body(reply)
    return str(resp)

# @app.route("/webhook", methods=["POST"])
# def whatsapp_webhook():
#     incoming = request.form.get("Body", "").strip()
#     sender   = request.form.get("From", "")
#     image_url = request.form.get("MediaUrl0", "")

#     resp = MessagingResponse()
#     msg = resp.message()

#     # Extract URL from message
#     urls = re.findall(r'https?://[^\s]+', incoming)
#     if not urls:
#         msg.body("👋 Hey! Send me an Instagram, Twitter, or article link and I'll save it for you.")
#         return str(resp)

#     url = urls[0]
#     platform = detect_platform(url)
#     meta = extract_metadata(url)
#     user_context = incoming.replace(url, "").strip()
#     raw_text = user_context or meta["description"] or meta["title"] or f"A post from {platform}"
#     ai = ai_process(url, raw_text, platform)
#     if user_context:
#         ai["summary"] = user_context
#     emoji = EMOJI_MAP.get(ai["category"], "📌")

#     record = {
#         "url": url,
#         "platform": platform,
#         "category": ai["category"],
#         "summary": ai["summary"],
#         "raw_text": raw_text,
#         "thumbnail": image_url or meta["image"],
#         "phone": sender
#     }
#     save_to_db(record)

#     reply = (
#         f"{emoji} Got it! Saved to your *{ai['category']}* bucket.\n\n"
#         f"📝 _{ai['summary']}_\n\n"
#         f"🔗 View your dashboard: https://your-app.com"
#     )
#     msg.body(reply)
#     return str(resp)

# ── REST API for Dashboard ──────────────────────────────────────────────────
@app.route("/api/saves", methods=["GET"])
def api_saves():
    search   = request.args.get("search", "")
    category = request.args.get("category", "")
    items = fetch_all(search, category)
    return jsonify(items)

@app.route("/api/saves", methods=["POST"])
def api_save_manual():
    """Manual save via the dashboard's 'Add Link' form."""
    data = request.json or {}
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL required"}), 400

    platform = detect_platform(url)
    meta = extract_metadata(url)
    raw_text = meta["description"] or meta["title"] or ""
    ai = ai_process(url, raw_text, platform)

    record = {
        "url": url,
        "platform": platform,
        "category": ai["category"],
        "summary": ai["summary"],
        "raw_text": raw_text,
        "thumbnail": meta["image"],
        "phone": "dashboard"
    }
    row_id = save_to_db(record)
    return jsonify({"id": row_id, **record, **ai})

@app.route("/api/saves/<int:item_id>", methods=["DELETE"])
def api_delete(item_id):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM saves WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": item_id})

@app.route("/api/random", methods=["GET"])
def api_random():
    item = fetch_random()
    if not item:
        return jsonify({"error": "No saves yet"}), 404
    return jsonify(item)

@app.route("/api/categories", methods=["GET"])
def api_categories():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT category, COUNT(*) as cnt FROM saves GROUP BY category ORDER BY cnt DESC")
    rows = [{"category": r[0], "count": r[1]} for r in c.fetchall()]
    conn.close()
    return jsonify(rows)

# ── Serve Dashboard ─────────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory("frontend", "index.html")
if __name__ == "__main__":
    init_db()
    print("🚀 Social Saver Bot running on http://localhost:5000")
    app.run(debug=True, port=5000)
