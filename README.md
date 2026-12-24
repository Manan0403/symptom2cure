# Symptom2Cure — Repertory Study & Reference Tool
*SGP Project Repository*

A study and reference tool for exploring repertory rubrics and comparing remedy coverage. It is not a diagnostic or prescribing system.

---

## 🚀 Features

- **Multi-repertory study**: Kent and Boericke rubrics, remedies, and grades are queried from PostgreSQL in separate single-source modes.
- **FastAPI Backend**: Versioned `/api/v1/repertories/{code}/...` endpoints for search, navigation, and single-repertory analysis.
- **Modern React Frontend**: Interactive web interface (Vite + Tailwind CSS) with chapter navigation, omni-search, a persistent symptom basket, case records, and Materia Medica pages.

---

## 📁 Project Structure

```text
├── backend/app/                  # FastAPI backend (layered: api → services → repositories)
│   ├── main.py                   # App factory; versioned repertory API
│   ├── api/v1/repertory_routes.py # Thin route handlers
│   ├── services/                 # Repertorization and rubric search use cases
│   ├── repositories/             # PostgreSQL data access
│   └── core/config.py            # Settings from environment
├── backend/tests/                # API tests (pytest)
├── pipeline/                     # Offline data pipeline (fetch → parse → load)
│   └── fetch/homeoint.py         # Downloads source books into data/raw/ (not committed)
├── data/curated/                 # Human-reviewed scope & mapping files (committed)
├── data/legacy/                  # First CSV extract, used only as a test baseline
├── db/                           # SQL migrations and the script that applies them
├── docs/                         # Expansion plan, specifications and design documents
├── frontend/                     # React + Vite + Tailwind CSS Frontend
│   ├── src/                      # Source code (Components, App, CSS)
│   ├── index.html                # Entry HTML
│   ├── package.json              # Frontend dependencies and scripts
│   ├── vite.config.js            # Vite configuration
│   └── tailwind.config.js        # Tailwind CSS configuration
├── server.py                     # Shim: `uvicorn server:app` still works
├── legacy/                       # Retired Streamlit prototype (not run or installed)
├── requirements.txt              # Python dependencies (requirements-dev.txt adds test tools)
├── AGENTS.md                     # Start here if you are an AI coding agent
├── .env.example                  # Environment configuration template
└── README.md
```

---

## 🛠️ Getting Started

### 1. Prerequisites
- **Python**: 3.10 or higher
- **Node.js**: 18.x or higher
- **npm** or **yarn**

### 2. Backend Setup

1. **Clone the repository**:
   ```bash
   git clone <REPO_URL>
   cd "Symptom2Cure Demo"
   ```

2. **Create and activate a virtual environment**:
   ```bash
   # Windows
   python -m venv .venv
   .venv\Scripts\activate

   # macOS / Linux
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure the database connection**:
   Copy `.env.example` to `.env` and configure your database connection string:
   ```bash
   cp .env.example .env
   ```
   The backend reads `SUPABASE_DB_URL` from the environment or this `.env` file. A database connection is required for repertory data.

5. **Run the FastAPI Server**:
   ```bash
   uvicorn backend.app.main:app --reload --port 8000
   ```
   (The compatibility command `uvicorn server:app --reload --port 8000` also works.)
   Versioned endpoints live under `/api/v1/repertories/{code}/...`.
   ```bash
   # run the tests
   pip install -r requirements-dev.txt && python -m pytest
   ```
   Interactive Swagger docs will be available at `http://localhost:8000/docs`.

---

### 3. Frontend Setup

1. Navigate to the `frontend` folder:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Start the Vite development server:
   ```bash
   npm run dev
   ```

4. Open the frontend in your browser at the URL shown in the terminal (typically `http://localhost:5173`).

### Case records

The **Case Records** page keeps an active basket and repertorization history while navigating between the dashboard and Materia Medica. Coded cases, optional age ranges, symptom notes, and analysis history are saved in the current browser's local storage; they are not sent to PostgreSQL. This demonstration version has no sign-in or patient access controls. Use fictional or anonymized information only.

---

## 🔒 Security Note
Never commit actual `.env` files or hardcoded database passwords to version control. Always copy `.env.example` to `.env` locally.
