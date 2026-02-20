# 🔖 Social Saver Bot

> Turn your Instagram saves into a searchable personal knowledge base — powered by WhatsApp + AI.

---

## 📐 Architecture

```
User (WhatsApp)
    │
    │  sends link
    ▼
Twilio / Meta WhatsApp API
    │
    │  POST /webhook
    ▼
Flask Backend (app.py)
    ├── scrape OG metadata
    ├── call OpenAI → category + summary
    ├── save to SQLite
    └── reply to user: "✅ Saved to Fitness!"
           │
           │  GET /api/saves
           ▼
    Dashboard (frontend/index.html)
    ├── card grid with thumbnails
    ├── search + category filter
    └── 🎲 Random Inspiration button
```

---

## 🚀 Quick Start

### 1. Clone & install

```bash
git clone https://github.com/your-username/social-saver.git
cd social-saver/backend
pip install -r requirements.txt
```

### 2. Set environment variables

```bash
export OPENAI_API_KEY="sk-..."
export TWILIO_ACCOUNT_SID="ACxxxxxxxxxxxxxxx"
export TWILIO_AUTH_TOKEN="your_auth_token"
export TWILIO_NUMBER="whatsapp:+14155238886"   # Twilio sandbox number
```

### 3. Run the backend

```bash
python app.py
# → Running on http://localhost:5000
```

### 4. Expose to internet (for WhatsApp webhook)

```bash
# Install ngrok if needed: https://ngrok.com
ngrok http 5000
# Copy the https URL e.g. https://abc123.ngrok.io
```

### 5. Configure Twilio Webhook

1. Go to [Twilio Console → Messaging → WhatsApp Sandbox](https://console.twilio.com/us1/develop/sms/try-it-out/whatsapp-learn)
2. Set **"When a message comes in"** to: `https://abc123.ngrok.io/webhook`
3. Method: `POST`

### 6. Test it!

- Send `join <sandbox-keyword>` to your Twilio number on WhatsApp
- Forward any Instagram/Twitter link to the bot
- Open `http://localhost:5000` to see the dashboard

---

## 🧠 AI Categorization

Categories supported: **Fitness, Food, Travel, Coding, Design, Finance, Motivation, Fashion, Art, Science, Other**

Uses GPT-3.5-turbo prompt:

```
Platform: instagram
Content: {og:description}

1. Pick ONE category from: Fitness, Food, Travel...
2. Write a 1-sentence summary (max 20 words).

Respond ONLY as JSON: {"category": "...", "summary": "..."}
```

**Fallback**: keyword heuristics if no API key is set.

---

## 📡 API Reference

| Method   | Endpoint                         | Description                    |
| -------- | -------------------------------- | ------------------------------ |
| `POST`   | `/webhook`                       | WhatsApp webhook (Twilio)      |
| `GET`    | `/api/saves?search=X&category=Y` | Fetch saved links              |
| `POST`   | `/api/saves`                     | Manual save `{ "url": "..." }` |
| `DELETE` | `/api/saves/:id`                 | Delete a save                  |
| `GET`    | `/api/random`                    | Random inspiration             |
| `GET`    | `/api/categories`                | Category breakdown             |

---

## 🎯 Supported Platforms

| Platform              | Extraction Method                 |
| --------------------- | --------------------------------- |
| Instagram Reels/Posts | OG meta tags (description, image) |
| Twitter / X           | OG meta tags                      |
| Blogs / Articles      | OG title + description            |

---

## 🏗 Tech Stack

- **Bot**: Twilio WhatsApp Sandbox (or Meta Business API)
- **Backend**: Python 3.11 + Flask + Flask-CORS
- **AI**: OpenAI GPT-3.5-turbo (or Gemini / Hugging Face)
- **Database**: SQLite (swap to MongoDB/Firebase for production)
- **Frontend**: Vanilla HTML/CSS/JS (zero build step)

---

## 📦 Deliverables

- [x] Working WhatsApp → Insta → Dashboard flow
- [x] AI auto-tagging (category + summary)
- [x] Clean searchable dashboard with card grid
- [x] 🎲 Random Inspiration button
- [x] REST API for all CRUD operations
- [x] Architecture diagram (`docs/architecture.html`)
- [x] Keyword fallback when no AI key provided

---

## 🔮 Future Ideas

- Embed Instagram player iframe in cards
- Browser extension to save in one click
- Email digest of your weekly saves
- # Multi-user support with auth

# social-saver

> > > > > > > 50f42be5d0c93a0ee7a0fa6c20a8302408f55558
