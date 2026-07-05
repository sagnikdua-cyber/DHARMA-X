# 🛡️ DHARMA-X: Decision Intelligence Platform

DHARMA-X is an AI-powered Decision Intelligence Platform designed to provide crisis response teams, emergency managers, and municipal coordinators with real-time situational awareness. It is built to analyze threat levels, trace cascade vulnerabilities across systems, calculate dynamic priorities, and generate strategic recommendations.

---

## 🚀 Key Features

1. **AI Risk Assessment**: Features a machine learning Random Forest Regressor to compute baseline risk levels based on severity, population footprint, and assets.
2. **Crisis Adjacency Mapping**: Employs NetworkX directed graph layouts to trace downstream cascading loops, cycle feedback paths, and bottleneck nodes.
3. **Dynamic Priority Engine**: Recalibrates queues dynamically using multi-factor equations weighing risk, loops, logistics loads, stagnation age, and sector ratings.
4. **Google Gemini Strategic Briefings**: Integrates generative models (`gemini-1.5-flash` / `gemini-pro`) to write "Commander's Briefings" and generate local fallbacks on timeout.
5. **Explainable AI (XAI)**: Displays breakdown metrics showing contribution percentages of every parameter for the top priority target.
6. **Geospatial Aware Maps**: Renders Folium maps displaying incidents markers, hotspots buffers, and population matrices.
7. **Report Exporters**: Allows downloading compiled reports directly as TXT briefs, CSV database logs, or PDF files.
8. **Guided Hackathon Mode**: Features a walkthrough tour overlay preloading standard emergency datasets for offline demonstrations.

---

## 🧮 Triage Priority Formula

Triage scores (0-100%) are calculated dynamically using the following weights:

$$\text{Priority Score} = (\text{Risk} \times 35\%) + (\text{Cascades} \times 25\%) + (\text{Population} \times 15\%) + (\text{Resources} \times 10\%) + (\text{Age} \times 10\%) + (\text{Category} \times 5\%)$$

---

## 🧬 Project Directory Structure

```text
DHARMA-X/
├── app.py                # Main application navigation launcher
├── .env.example          # Environment variables template file
├── .gitignore            # Git exclusions rules
├── requirements.txt      # Python package depend pins
│
├── ai/
│   ├── risk_analysis.py      # Random Forest ML model training and prediction
│   ├── dependency_graph.py   # NetworkX directed graph cascade tracer
│   ├── priority_engine.py    # Priority formula weights recalculation hooks
│   └── gemini_advisor.py     # Google Gemini prompt wraps & math briefings fallbacks
│
├── database/
│   └── mongodb.py            # MongoDB Atlas connection manager and queries
│
├── pages/
│   ├── Dashboard.py          # Command center workspace with decision panels & gauges
│   ├── New_Incident.py       # Incident creation and validation forms
│   ├── AI_Advisor.py         # AI Briefing panel with what-if simulators & PDF exporters
│   ├── Analytics.py          # Folium geospatial crisis map & hotspot detectors
│   ├── History.py            # Log history grid showing priority scores
│   ├── Settings.py           # Auto-refresh configs & Demo Mode switches
│   └── Help_&_About.py       # Guided tours and specifications handbook
│
├── utils/
│   ├── charts.py             # Plotly graph adapter builders
│   └── helpers.py            # Custom CSS custom style injectors
│
└── logs/
    └── app.log               # Unified runtime logs output
```

---

## 🛠️ Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/username/DHARMA-X.git
cd DHARMA-X
```

### 2. Configure Virtual Environment
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Setup Environment Variables
Copy `.env.example` to `.env` and fill in credentials:
```bash
copy .env.example .env
```
Provide the keys:
- `GEMINI_API_KEY`: API key for generative briefings
- `MONGODB_URI`: MongoDB connection string

### 5. Launch the Application
```bash
streamlit run app.py
```

---

## ⚖️ License

Distributed under the MIT License. See `LICENSE` for more information.
