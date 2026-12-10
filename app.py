import os
import re
import json
import random
import sqlite3
from pathlib import Path
from datetime import date, datetime

from flask import (
    Flask, request, redirect, url_for, flash,
    render_template_string, abort
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "studysmart-secret")

ROOT = Path(__file__).resolve().parent
(ROOT / "instance").mkdir(exist_ok=True)
DB = ROOT / "instance" / "studysmart.db"


# ==========================================
# DATABASE
# ==========================================

def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db


def initialise():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT,
            due TEXT,
            completed INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS flashcards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT,
            front TEXT NOT NULL,
            back TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS quizzes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT,
            created TEXT
        );

        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id INTEGER,
            question TEXT,
            answer TEXT,
            options TEXT
        );

        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            score INTEGER,
            total INTEGER,
            completed TEXT
        );
        """)

        defaults = [
            "Mathematics",
            "Life Sciences",
            "Physical Sciences",
            "Geography",
            "History",
            "English",
            "Afrikaans",
            "Life Orientation"
        ]

        for subject in defaults:
            db.execute(
                "INSERT OR IGNORE INTO subjects(name) VALUES(?)",
                (subject,)
            )


# ==========================================
# DESIGN / MAIN LAYOUT
# ==========================================

LAYOUT = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} | StudySmart</title>

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">

<style>
:root {
    --orange: #f47b35;
    --orange-dark: #df6424;
    --orange-light: #fff0e5;
    --cream: #fffaf5;
    --white: #ffffff;
    --text: #292522;
    --muted: #89817b;
    --border: #f0e8e1;
    --green: #25865b;
    --shadow: 0 5px 24px rgba(80, 48, 25, .06);
}

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    background: var(--cream);
    color: var(--text);
    font-family: "DM Sans", Arial, sans-serif;
    font-size: 14px;
}

a {
    color: var(--orange-dark);
    text-decoration: none;
}

button, input, textarea, select {
    font: inherit;
}

.layout {
    min-height: 100vh;
    display: flex;
}

.sidebar {
    width: 255px;
    flex-shrink: 0;
    background: white;
    border-right: 1px solid var(--border);
    padding: 28px 17px;
    display: flex;
    flex-direction: column;
}

.logo {
    font-family: "Plus Jakarta Sans", sans-serif;
    font-size: 24px;
    font-weight: 800;
    padding: 5px 12px 35px;
    letter-spacing: -1px;
}

.logo span {
    color: var(--orange);
}

.logo-mark {
    color: var(--orange);
}

.nav-title {
    color: #aaa19a;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 1.4px;
    padding: 17px 12px 8px;
}

.sidebar nav a {
    display: flex;
    align-items: center;
    gap: 12px;
    color: #655e58;
    padding: 12px 13px;
    margin: 3px 0;
    border-radius: 11px;
    font-size: 13px;
    font-weight: 600;
    transition: .2s;
}

.sidebar nav a:hover,
.sidebar nav a.active {
    background: var(--orange-light);
    color: var(--orange-dark);
}

.main {
    min-width: 0;
    flex: 1;
}

.topbar {
    height: 76px;
    background: rgba(255,255,255,.9);
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 36px;
    position: sticky;
    top: 0;
    z-index: 5;
}

.topbar-title {
    font-family: "Plus Jakarta Sans", sans-serif;
    font-size: 17px;
    font-weight: 800;
}

.date-pill {
    background: var(--orange-light);
    color: var(--orange-dark);
    border-radius: 30px;
    padding: 8px 13px;
    font-size: 12px;
    font-weight: 700;
}

.content {
    max-width: 1250px;
    padding: 35px;
    margin: auto;
}

h1, h2, h3, h4 {
    font-family: "Plus Jakarta Sans", sans-serif;
    color: var(--text);
    letter-spacing: -.5px;
}

h1 {
    font-size: 30px;
    margin: 0 0 8px;
}

h2 {
    font-size: 18px;
    margin: 0 0 13px;
}

h3 {
    font-size: 16px;
}

p {
    line-height: 1.65;
}

.subtitle {
    color: var(--muted);
    margin: 0 0 26px;
}

.grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 18px;
    margin: 20px 0;
}

.stats-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 16px;
    margin: 25px 0;
}

.card {
    background: white;
    border: 1px solid var(--border);
    border-radius: 17px;
    padding: 23px;
    margin: 18px 0;
    box-shadow: var(--shadow);
    transition: transform .2s, box-shadow .2s;
}

.card:hover {
    box-shadow: 0 9px 28px rgba(80,48,25,.09);
}

.stat-card {
    background: white;
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 19px;
    box-shadow: var(--shadow);
}

.stat-icon {
    width: 39px;
    height: 39px;
    border-radius: 12px;
    display: grid;
    place-items: center;
    background: var(--orange-light);
    font-size: 19px;
    margin-bottom: 14px;
}

.number {
    font-family: "Plus Jakarta Sans", sans-serif;
    font-size: 29px;
    font-weight: 800;
    color: var(--text);
    margin: 4px 0;
}

.muted {
    color: var(--muted);
    font-size: 12px;
}

.welcome-card {
    background: linear-gradient(120deg, #fff0e5, #fff8f0);
    border: 1px solid #ffe1cb;
    border-radius: 19px;
    padding: 29px;
    margin-bottom: 24px;
}

.welcome-card h1 {
    font-size: 29px;
}

.welcome-card p {
    color: #816c5c;
    max-width: 540px;
}

.button, button, input[type="submit"] {
    display: inline-block;
    background: var(--orange);
    color: white !important;
    border: none;
    border-radius: 10px;
    padding: 11px 17px;
    font-weight: 700;
    font-size: 13px;
    cursor: pointer;
    transition: .2s;
}

.button:hover, button:hover, input[type="submit"]:hover {
    background: var(--orange-dark);
    transform: translateY(-1px);
    box-shadow: 0 5px 13px rgba(244,123,53,.2);
}

.button.secondary {
    background: var(--orange-light);
    color: var(--orange-dark) !important;
}

.button.secondary:hover {
    background: #ffe3d0;
}

button.danger {
    background: #fff0ee;
    color: #c44c42 !important;
}

button.danger:hover {
    background: #ffe0dc;
}

form {
    display: flex;
    flex-direction: column;
    gap: 10px;
}

label {
    color: #625a54;
    font-weight: 700;
    font-size: 12px;
    margin-top: 7px;
}

input, textarea, select {
    width: 100%;
    padding: 12px 13px;
    border: 1px solid var(--border);
    border-radius: 10px;
    background: #fff;
    color: var(--text);
    outline: none;
}

input:focus, textarea:focus, select:focus {
    border-color: var(--orange);
    box-shadow: 0 0 0 3px rgba(244,123,53,.12);
}

textarea {
    min-height: 135px;
    resize: vertical;
}

.item {
    padding: 15px 0;
    border-bottom: 1px solid var(--border);
}

.item:last-child {
    border-bottom: 0;
}

.row {
    display: flex;
    align-items: center;
    gap: 12px;
    justify-content: space-between;
    flex-wrap: wrap;
}

.row-main {
    flex: 1;
    min-width: 140px;
}

.tag {
    display: inline-block;
    background: var(--orange-light);
    color: var(--orange-dark);
    border-radius: 30px;
    padding: 5px 10px;
    font-size: 10px;
    font-weight: 800;
}

.notice {
    background: #fff2e7;
    color: #a95120;
    border: 1px solid #ffdec7;
    padding: 13px 16px;
    border-radius: 11px;
    margin-bottom: 17px;
}

.empty {
    color: var(--muted);
    padding: 18px 0;
}

.progress {
    height: 9px;
    background: #f3eee9;
    border-radius: 20px;
    overflow: hidden;
    margin: 12px 0;
}

.progress div {
    height: 100%;
    background: linear-gradient(90deg, #f47b35, #ffb16f);
    border-radius: 20px;
}

.flashcard {
    background: #fffaf6;
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 19px;
    margin: 13px 0;
}

.flashcard details {
    margin: 12px 0;
}

.flashcard summary {
    color: var(--orange-dark);
    cursor: pointer;
    font-weight: 700;
}

.question {
    padding: 19px 0;
    border-bottom: 1px solid var(--border);
}

.option {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px;
    background: #fffaf6;
    border-radius: 9px;
    margin-top: 7px;
    font-weight: 500;
}

.option input {
    width: auto;
}

table {
    width: 100%;
    border-collapse: collapse;
    background: white;
    border-radius: 12px;
    overflow: hidden;
}

th {
    background: var(--orange-light);
    color: var(--orange-dark);
    text-align: left;
    padding: 13px;
}

td {
    padding: 13px;
    border-bottom: 1px solid var(--border);
}

#confetti {
    position: fixed;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 100;
}

.footer-note {
    color: #aaa19a;
    font-size: 11px;
    text-align: center;
    padding: 25px 0 10px;
}

@media (max-width: 950px) {
    .sidebar {
        width: 210px;
    }

    .stats-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .content {
        padding: 25px;
    }
}

@media (max-width: 650px) {
    .layout {
        display: block;
    }

    .sidebar {
        width: 100%;
        padding: 12px;
        border-right: 0;
        border-bottom: 1px solid var(--border);
    }

    .logo {
        padding: 7px 10px 12px;
    }

    .sidebar nav {
        display: flex;
        flex-wrap: wrap;
        gap: 4px;
    }

    .nav-title {
        display: none;
    }

    .sidebar nav a {
        padding: 9px 10px;
        margin: 0;
        font-size: 11px;
    }

    .topbar {
        position: static;
        height: 58px;
        padding: 0 17px;
    }

    .content {
        padding: 19px 14px;
    }

    .grid {
        grid-template-columns: 1fr;
        gap: 10px;
    }

    .stats-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 10px;
    }

    .card {
        padding: 17px;
    }

    h1 {
        font-size: 25px;
    }

    .welcome-card {
        padding: 21px;
    }
}
</style>
</head>

<body>
<canvas id="confetti"></canvas>

<div class="layout">

<aside class="sidebar">
    <div class="logo">Study<span>Smart</span> <span class="logo-mark">✦</span></div>

    <nav>
        <div class="nav-title">MAIN MENU</div>
        <a href="/dashboard">🏠 Dashboard</a>
        <a href="/subjects">📚 Subjects</a>
        <a href="/tasks">✅ Study planner</a>

        <div class="nav-title">STUDY TOOLS</div>
        <a href="/generate">⚡ Generators</a>
        <a href="/flashcards">🗂 Flashcards</a>
        <a href="/quizzes">📝 Quiz centre</a>
        <a href="/library">📖 Study library</a>

        <div class="nav-title">YOUR PROGRESS</div>
        <a href="/results">🏆 Results</a>
        <a href="/analytics">📊 Analytics</a>
    </nav>
</aside>

<div class="main">
    <header class="topbar">
        <div class="topbar-title">{{ title }}</div>
        <div class="date-pill">📅 {{ today }}</div>
    </header>

    <main class="content">
        {% with messages = get_flashed_messages() %}
            {% for message in messages %}
                <div class="notice">{{ message }}</div>
            {% endfor %}
        {% endwith %}

        {{ content|safe }}

        <div class="footer-note">StudySmart · Learn a little every day ✦</div>
    </main>
</div>
</div>

<script>
function celebrate() {
    const canvas = document.getElementById("confetti");
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;

    const colours = [
        "#f97316", "#fb923c", "#facc15",
        "#22c55e", "#60a5fa", "#ec4899"
    ];

    const pieces = [];

    for (let i = 0; i < 150; i++) {
        pieces.push({
            x: Math.random() * canvas.width,
            y: -Math.random() * canvas.height,
            size: 4 + Math.random() * 7,
            speed: 2 + Math.random() * 4,
            drift: Math.random() * 3 - 1.5,
            colour: colours[Math.floor(Math.random() * colours.length)],
            rotation: Math.random() * 6
        });
    }

    let frame = 0;

    function draw() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        pieces.forEach(p => {
            p.y += p.speed;
            p.x += p.drift;
            p.rotation += 0.08;

            ctx.save();
            ctx.translate(p.x, p.y);
            ctx.rotate(p.rotation);
            ctx.fillStyle = p.colour;
            ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * .7);
            ctx.restore();
        });

        frame++;

        if (frame < 160) {
            requestAnimationFrame(draw);
        } else {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
        }
    }

    draw();
}

if (new URLSearchParams(location.search).get("celebrate") === "1") {
    celebrate();
    history.replaceState({}, document.title, location.pathname);
}
</script>
</body>
</html>
"""


def page(title, template, **values):
    content = render_template_string(template, **values)

    return render_template_string(
        LAYOUT,
        title=title,
        today=date.today().strftime("%d %B %Y"),
        content=content
    )


# ==========================================
# NOTE GENERATORS
# ==========================================

STOP_WORDS = {
    "this", "that", "with", "from", "they", "them",
    "then", "have", "were", "been", "being", "will",
    "would", "could", "should", "there", "their",
    "about", "which", "when", "where", "what",
    "your", "into", "also", "than", "because",
    "these", "those", "very", "some", "more",
    "most", "such", "only", "each", "while",
    "does", "during", "after", "before"
}


def split_notes(notes):
    pieces = re.split(r"\n+|(?<=[.!?])\s+", notes)
    return [
        p.strip(" \t-•")
        for p in pieces
        if len(p.strip()) > 12
    ]


def generate_cards(notes):
    cards = []

    for sentence in split_notes(notes):
        if ":" in sentence:
            front, back = sentence.split(":", 1)

            if front.strip() and back.strip():
                cards.append((front.strip(), back.strip()))
            continue

        match = re.search(
            r"\s+(is|are|means|refers to|is called)\s+",
            sentence,
            re.I
        )

        if match:
            front = "Define: " + sentence[:match.start()].strip()
        else:
            front = "Explain this point:"

        cards.append((front, sentence))

    return cards[:30]


def generate_questions(notes):
    sentences = split_notes(notes)
    questions = []

    for sentence in sentences:
        words = re.findall(r"[A-Za-z][A-Za-z'-]{3,}", sentence)

        candidates = [
            word for word in words
            if word.lower() not in STOP_WORDS
        ]

        if not candidates:
            continue

        answer = max(candidates, key=len)

        blank = re.sub(
            r"\b" + re.escape(answer) + r"\b",
            "________",
            sentence,
            count=1,
            flags=re.I
        )

        distractors = []

        for other in sentences:
            for word in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", other):
                if word.lower() not in STOP_WORDS and word.lower() != answer.lower():
                    if word.lower() not in [x.lower() for x in distractors]:
                        distractors.append(word)

        random.shuffle(distractors)

        options = [answer] + distractors[:3]
        random.shuffle(options)

        questions.append({
            "question": "Complete the statement: " + blank,
            "answer": answer,
            "options": options
        })

    return questions[:10]


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/")
def home():
    return redirect("/dashboard")


@app.route("/dashboard")
def dashboard():
    with connect() as db:
        subjects = db.execute(
            "SELECT COUNT(*) FROM subjects"
        ).fetchone()[0]

        tasks = db.execute(
            "SELECT COUNT(*) FROM tasks WHERE completed=0"
        ).fetchone()[0]

        cards = db.execute(
            "SELECT COUNT(*) FROM flashcards"
        ).fetchone()[0]

        quizzes = db.execute(
            "SELECT COUNT(*) FROM quizzes"
        ).fetchone()[0]

        task_rows = db.execute(
            "SELECT * FROM tasks ORDER BY completed,due LIMIT 6"
        ).fetchall()

        completed = db.execute(
            "SELECT COUNT(*) FROM tasks WHERE completed=1"
        ).fetchone()[0]

    template = """
    <div class="welcome-card">
        <span class="tag">YOUR STUDY SPACE ✦</span>
        <h1>Welcome to StudySmart! 👋</h1>
        <p>Your study space. Your goals. Your progress.
        Stay organised, revise smarter and celebrate every little win.</p>
        <a class="button" href="/tasks">Plan your studying →</a>
    </div>

    <h2>Your overview</h2>

    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-icon">📚</div>
            <div class="number">{{ subjects }}</div>
            <div class="muted">Subjects</div>
        </div>

        <div class="stat-card">
            <div class="stat-icon">✅</div>
            <div class="number">{{ tasks }}</div>
            <div class="muted">Tasks remaining</div>
        </div>

        <div class="stat-card">
            <div class="stat-icon">🗂</div>
            <div class="number">{{ cards }}</div>
            <div class="muted">Flashcards saved</div>
        </div>

        <div class="stat-card">
            <div class="stat-icon">📝</div>
            <div class="number">{{ quizzes }}</div>
            <div class="muted">Quizzes created</div>
        </div>
    </div>

    <div class="grid">
        <div class="card">
            <div class="stat-icon">⚡</div>
            <h2>Study generators</h2>
            <p class="muted">Turn your notes into quizzes and flashcards.</p>
            <a class="button" href="/generate">Open generators</a>
        </div>

        <div class="card">
            <div class="stat-icon">🎯</div>
            <h2>Study planner</h2>
            <p class="muted">Organise your upcoming work and goals.</p>
            <a class="button secondary" href="/tasks">Plan studying</a>
        </div>
    </div>

    <div class="card">
        <h2>Upcoming tasks</h2>

        {% for task in task_rows %}
        <div class="item">
            <strong>{{ task.title }}</strong>
            <div class="muted">
                {{ task.subject or 'No subject' }} ·
                {{ task.due or 'No due date' }}
            </div>
        </div>
        {% else %}
        <div class="empty">No tasks yet. Add your first task!</div>
        {% endfor %}
    </div>
    """

    return page(
        "Dashboard",
        template,
        subjects=subjects,
        tasks=tasks,
        cards=cards,
        quizzes=quizzes,
        task_rows=task_rows,
        completed=completed
    )


# ==========================================
# SUBJECTS
# ==========================================

@app.route("/subjects", methods=["GET", "POST"])
def subjects_page():
    if request.method == "POST":
        name = request.form.get("name", "").strip()

        if name:
            try:
                with connect() as db:
                    db.execute(
                        "INSERT INTO subjects(name) VALUES(?)",
                        (name,)
                    )
                flash("Subject added!")
            except sqlite3.IntegrityError:
                flash("That subject already exists.")

        return redirect("/subjects")

    with connect() as db:
        rows = db.execute(
            "SELECT * FROM subjects ORDER BY name"
        ).fetchall()

    template = """
    <h1>My subjects 📚</h1>
    <p class="subtitle">Keep all your school subjects organised.</p>

    <div class="card">
        <h2>Add a subject</h2>
        <form method="post">
            <label>Subject name</label>
            <input name="name" placeholder="e.g. Mathematics" required>
            <button>Add subject +</button>
        </form>
    </div>

    <h2>All subjects</h2>
    <div class="grid">
        {% for subject in rows %}
        <div class="card">
            <span class="tag">SUBJECT</span>
            <h2>{{ subject.name }}</h2>
        </div>
        {% else %}
        <div class="card empty">No subjects yet.</div>
        {% endfor %}
    </div>
    """

    return page("My subjects", template, rows=rows)


# ==========================================
# STUDY PLANNER
# ==========================================

@app.route("/tasks", methods=["GET", "POST"])
def tasks_page():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "")
        due = request.form.get("due", "")

        if title:
            with connect() as db:
                db.execute(
                    "INSERT INTO tasks(title,subject,due) VALUES(?,?,?)",
                    (title, subject, due)
                )
            flash("Task added!")

        return redirect("/tasks")

    with connect() as db:
        rows = db.execute(
            "SELECT * FROM tasks ORDER BY completed,due,id DESC"
        ).fetchall()

        subjects = db.execute(
            "SELECT name FROM subjects ORDER BY name"
        ).fetchall()

    template = """
    <h1>Study planner ✅</h1>
    <p class="subtitle">Make a plan and work through your goals.</p>

    <div class="card">
        <h2>Add a task</h2>
        <form method="post">
            <label>Task name</label>
            <input name="title" placeholder="Revise photosynthesis" required>

            <label>Subject</label>
            <select name="subject">
                <option value="">Choose a subject</option>
                {% for s in subjects %}
                <option>{{ s.name }}</option>
                {% endfor %}
            </select>

            <label>Due date</label>
            <input type="date" name="due">

            <button>Add task +</button>
        </form>
    </div>

    <div class="card">
        <h2>Your tasks</h2>

        {% for task in rows %}
        <div class="item row">
            <div class="row-main">
                <strong>{{ '✓ ' if task.completed else '' }}{{ task.title }}</strong>
                <div class="muted">
                    {{ task.subject or 'No subject' }} ·
                    {{ task.due or 'No due date' }}
                </div>
            </div>

            {% if not task.completed %}
            <form method="post" action="/complete/{{ task.id }}">
                <button>Complete</button>
            </form>
            {% else %}
            <span class="tag">Completed</span>
            {% endif %}

            <form method="post" action="/delete-task/{{ task.id }}">
                <button class="danger">Delete</button>
            </form>
        </div>
        {% else %}
        <div class="empty">No tasks yet. Add your first task!</div>
        {% endfor %}
    </div>
    """

    return page("Study planner", template, rows=rows, subjects=subjects)


@app.route("/complete/<int:task_id>", methods=["POST"])
def complete_task(task_id):
    with connect() as db:
        db.execute(
            "UPDATE tasks SET completed=1 WHERE id=?",
            (task_id,)
        )

    return redirect("/tasks?celebrate=1")


@app.route("/delete-task/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    with connect() as db:
        db.execute(
            "DELETE FROM tasks WHERE id=?",
            (task_id,)
        )

    flash("Task deleted.")
    return redirect("/tasks")


# ==========================================
# GENERATORS
# ==========================================

@app.route("/generate", methods=["GET", "POST"])
def generators():
    if request.method == "POST":
        kind = request.form.get("kind")
        notes = request.form.get("notes", "").strip()
        subject = request.form.get("subject", "").strip()
        title = request.form.get("title", "").strip()

        if not notes:
            flash("Please paste your notes first.")
            return redirect("/generate")

        if kind == "flashcards":
            cards = generate_cards(notes)

            if not cards:
                flash("Not enough text to make flashcards.")
                return redirect("/generate")

            with connect() as db:
                for front, back in cards:
                    db.execute(
                        "INSERT INTO flashcards(subject,front,back) VALUES(?,?,?)",
                        (subject, front, back)
                    )

            return redirect("/flashcards?celebrate=1")

        if kind == "quiz":
            questions = generate_questions(notes)

            if not questions:
                flash("Not enough facts to make a quiz. Try adding more notes.")
                return redirect("/generate")

            quiz_title = title or (
                subject + " Practice Quiz" if subject
                else "My Practice Quiz"
            )

            with connect() as db:
                cursor = db.execute(
                    "INSERT INTO quizzes(title,subject,created) VALUES(?,?,?)",
                    (
                        quiz_title,
                        subject,
                        datetime.now().strftime("%d %b %Y %H:%M")
                    )
                )

                quiz_id = cursor.lastrowid

                for q in questions:
                    db.execute(
                        "INSERT INTO questions(quiz_id,question,answer,options) VALUES(?,?,?,?)",
                        (
                            quiz_id,
                            q["question"],
                            q["answer"],
                            json.dumps(q["options"])
                        )
                    )

            return redirect(url_for("take_quiz", quiz_id=quiz_id))

    with connect() as db:
        subjects = db.execute(
            "SELECT name FROM subjects ORDER BY name"
        ).fetchall()

    template = """
    <h1>Study generators ⚡</h1>
    <p class="subtitle">Turn your own notes into revision material.</p>

    <div class="grid">
        <div class="card">
            <div class="stat-icon">🗂</div>
            <h2>Flashcard generator</h2>
            <p class="muted">Create flashcards from your notes.</p>

            <form method="post">
                <input type="hidden" name="kind" value="flashcards">

                <label>Subject</label>
                <select name="subject">
                    <option value="">General</option>
                    {% for s in subjects %}
                    <option>{{ s.name }}</option>
                    {% endfor %}
                </select>

                <label>Paste your notes</label>
                <textarea name="notes"
                    placeholder="Use lines like: Photosynthesis: The process by which plants make food."
                    required></textarea>

                <button>Generate flashcards</button>
            </form>
        </div>

        <div class="card">
            <div class="stat-icon">📝</div>
            <h2>Quiz generator</h2>
            <p class="muted">Create a multiple-choice quiz from your notes.</p>

            <form method="post">
                <input type="hidden" name="kind" value="quiz">

                <label>Quiz title</label>
                <input name="title" placeholder="e.g. Chemistry of Life">

                <label>Subject</label>
                <select name="subject">
                    <option value="">General</option>
                    {% for s in subjects %}
                    <option>{{ s.name }}</option>
                    {% endfor %}
                </select>

                <label>Paste your notes</label>
                <textarea name="notes"
                    placeholder="Paste several facts or definitions here..."
                    required></textarea>

                <button>Generate quiz</button>
            </form>
        </div>
    </div>

    <div class="notice">
        These generators use built-in text rules, not AI.
        Check generated answers against your original notes.
    </div>
    """

    return page("Generators", template, subjects=subjects)


# ==========================================
# FLASHCARDS
# ==========================================

@app.route("/flashcards", methods=["GET", "POST"])
def flashcards_page():
    if request.method == "POST":
        front = request.form.get("front", "").strip()
        back = request.form.get("back", "").strip()
        subject = request.form.get("subject", "")

        if front and back:
            with connect() as db:
                db.execute(
                    "INSERT INTO flashcards(subject,front,back) VALUES(?,?,?)",
                    (subject, front, back)
                )

            flash("Flashcard saved!")

        return redirect("/flashcards")

    with connect() as db:
        cards = db.execute(
            "SELECT * FROM flashcards ORDER BY id DESC"
        ).fetchall()

        subjects = db.execute(
            "SELECT name FROM subjects ORDER BY name"
        ).fetchall()

    template = """
    <h1>Flashcards 🗂</h1>
    <p class="subtitle">Revise and test your memory.</p>

    <div class="card">
        <h2>Create a flashcard</h2>

        <form method="post">
            <label>Subject</label>
            <select name="subject">
                <option value="">General</option>
                {% for s in subjects %}
                <option>{{ s.name }}</option>
                {% endfor %}
            </select>

            <label>Question / Front</label>
            <input name="front" placeholder="What is photosynthesis?" required>

            <label>Answer / Back</label>
            <textarea name="back" placeholder="Write the answer..." required></textarea>

            <button>Save flashcard</button>
        </form>

        <p><a class="button secondary" href="/generate">Generate from notes</a></p>
    </div>

    <div class="card">
        <h2>Your flashcards ({{ cards|length }})</h2>

        {% for card in cards %}
        <div class="flashcard">
            <span class="tag">{{ card.subject or 'General' }}</span>
            <h3>{{ card.front }}</h3>

            <details>
                <summary>Reveal answer</summary>
                <p>{{ card.back }}</p>
            </details>

            <form method="post" action="/delete-card/{{ card.id }}">
                <button class="danger">Delete</button>
            </form>
        </div>
        {% else %}
        <div class="empty">No flashcards yet. Generate some from your notes!</div>
        {% endfor %}
    </div>
    """

    return page("Flashcards", template, cards=cards, subjects=subjects)


@app.route("/delete-card/<int:card_id>", methods=["POST"])
def delete_card(card_id):
    with connect() as db:
        db.execute(
            "DELETE FROM flashcards WHERE id=?",
            (card_id,)
        )

    flash("Flashcard deleted.")
    return redirect("/flashcards")


# ==========================================
# QUIZ CENTRE
# ==========================================

@app.route("/quizzes")
def quizzes_page():
    with connect() as db:
        quizzes = db.execute("""
            SELECT quizzes.*,
            (SELECT COUNT(*) FROM questions
             WHERE questions.quiz_id=quizzes.id) AS total
            FROM quizzes
            ORDER BY id DESC
        """).fetchall()

    template = """
    <h1>Quiz centre 📝</h1>
    <p class="subtitle">Practise your knowledge and check your progress.</p>

    <div class="card">
        <h2>Create a quiz</h2>
        <p class="muted">Build a quiz from your revision notes.</p>
        <a class="button" href="/generate">Open quiz generator</a>
    </div>

    <div class="card">
        <h2>Your quizzes</h2>

        {% for quiz in quizzes %}
        <div class="item row">
            <div class="row-main">
                <strong>{{ quiz.title }}</strong>
                <div class="muted">
                    {{ quiz.subject or 'General' }} ·
                    {{ quiz.total }} questions
                </div>
            </div>

            <a class="button" href="/take-quiz/{{ quiz.id }}">Start</a>

            <form method="post" action="/delete-quiz/{{ quiz.id }}">
                <button class="danger">Delete</button>
            </form>
        </div>
        {% else %}
        <div class="empty">No quizzes yet.</div>
        {% endfor %}
    </div>
    """

    return page("Quiz centre", template, quizzes=quizzes)


@app.route("/take-quiz/<int:quiz_id>", methods=["GET", "POST"])
def take_quiz(quiz_id):
    with connect() as db:
        quiz = db.execute(
            "SELECT * FROM quizzes WHERE id=?",
            (quiz_id,)
        ).fetchone()

        if quiz is None:
            abort(404)

        questions = db.execute(
            "SELECT * FROM questions WHERE quiz_id=? ORDER BY id",
            (quiz_id,)
        ).fetchall()

    if request.method == "POST":
        score = 0
        total = len(questions)

        for q in questions:
            chosen = request.form.get("q_" + str(q["id"]), "")

            if chosen.strip().lower() == q["answer"].strip().lower():
                score += 1

        with connect() as db:
            db.execute(
                "INSERT INTO results(title,score,total,completed) VALUES(?,?,?,?)",
                (
                    quiz["title"],
                    score,
                    total,
                    datetime.now().strftime("%d %b %Y %H:%M")
                )
            )

        return redirect(
            url_for("quiz_result", score=score, total=total)
        )

    prepared = []

    for q in questions:
        prepared.append({
            "id": q["id"],
            "question": q["question"],
            "options": json.loads(q["options"])
        })

    template = """
    <h1>{{ quiz.title }}</h1>
    <p class="subtitle">{{ questions|length }} questions · Good luck!</p>

    <form method="post" class="card">
        {% for q in questions %}
        <div class="question">
            <strong>{{ loop.index }}. {{ q.question }}</strong>

            {% for option in q.options %}
            <label class="option">
                <input type="radio"
                    name="q_{{ q.id }}"
                    value="{{ option }}"
                    required>
                {{ option }}
            </label>
            {% endfor %}
        </div>
        {% endfor %}

        {% if questions %}
        <button style="margin-top:20px">Submit quiz</button>
        {% else %}
        <p>No questions in this quiz.</p>
        {% endif %}
    </form>
    """

    return page(
        "Take quiz",
        template,
        quiz=quiz,
        questions=prepared
    )


@app.route("/quiz-result")
def quiz_result():
    score = int(request.args.get("score", 0))
    total = int(request.args.get("total", 0))
    percentage = round(score / total * 100) if total else 0

    template = """
    <div class="card" style="text-align:center;padding:40px 20px">
        <div style="font-size:55px">🏆</div>
        <h1>Quiz completed!</h1>
        <p class="subtitle">Here's how you did.</p>

        <div class="number">{{ score }} / {{ total }}</div>
        <h2>{{ percentage }}%</h2>

        <div class="progress">
            <div style="width:{{ percentage }}%"></div>
        </div>

        <p>
        {{ 'Excellent work!' if percentage >= 80
        else 'Good effort! Keep practising.' if percentage >= 50
        else 'Keep revising. You can improve!' }}
        </p>

        <a class="button" href="/quizzes">Back to quizzes</a>
        <a class="button secondary" href="/results">View results</a>
    </div>
    """

    response = page(
        "Quiz result",
        template,
        score=score,
        total=total,
        percentage=percentage
    )

    return response.replace(
        "</body>",
        "<script>celebrate();</script></body>"
    )


@app.route("/delete-quiz/<int:quiz_id>", methods=["POST"])
def delete_quiz(quiz_id):
    with connect() as db:
        db.execute(
            "DELETE FROM questions WHERE quiz_id=?",
            (quiz_id,)
        )

        db.execute(
            "DELETE FROM quizzes WHERE id=?",
            (quiz_id,)
        )

    flash("Quiz deleted.")
    return redirect("/quizzes")


# ==========================================
# RESULTS
# ==========================================

@app.route("/results")
def results_page():
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM results ORDER BY id DESC"
        ).fetchall()

    template = """
    <h1>Quiz results 🏆</h1>
    <p class="subtitle">Your completed practice quizzes.</p>

    <div class="card">
        {% for r in rows %}
        <div class="item row">
            <div class="row-main">
                <strong>{{ r.title }}</strong>
                <div class="muted">{{ r.completed }}</div>
            </div>

            <span class="tag">{{ r.score }}/{{ r.total }}</span>

            <strong>
                {{ ((r.score/r.total)*100)|round|int if r.total else 0 }}%
            </strong>
        </div>
        {% else %}
        <div class="empty">Your quiz results will appear here.</div>
        {% endfor %}
    </div>
    """

    return page("Results", template, rows=rows)


# ==========================================
# STUDY LIBRARY
# ==========================================

@app.route("/library")
def library_page():
    with connect() as db:
        cards = db.execute(
            "SELECT COUNT(*) FROM flashcards"
        ).fetchone()[0]

        quizzes = db.execute(
            "SELECT COUNT(*) FROM quizzes"
        ).fetchone()[0]

        subjects = db.execute(
            "SELECT * FROM subjects ORDER BY name"
        ).fetchall()

    template = """
    <h1>Study library 📖</h1>
    <p class="subtitle">Your saved revision resources, all in one place.</p>

    <div class="grid">
        <div class="card">
            <div class="stat-icon">🗂</div>
            <div class="number">{{ cards }}</div>
            <div class="muted">Saved flashcards</div>
            <p><a href="/flashcards">View flashcards →</a></p>
        </div>

        <div class="card">
            <div class="stat-icon">📝</div>
            <div class="number">{{ quizzes }}</div>
            <div class="muted">Saved quizzes</div>
            <p><a href="/quizzes">View quizzes →</a></p>
        </div>
    </div>

    <div class="card">
        <h2>Your subjects</h2>

        {% for s in subjects %}
        <div class="item">{{ s.name }}</div>
        {% else %}
        <div class="empty">No subjects saved.</div>
        {% endfor %}
    </div>
    """

    return page(
        "Study library",
        template,
        cards=cards,
        quizzes=quizzes,
        subjects=subjects
    )


# ==========================================
# ANALYTICS
# ==========================================

@app.route("/analytics")
def analytics_page():
    with connect() as db:
        total = db.execute(
            "SELECT COUNT(*) FROM tasks"
        ).fetchone()[0]

        completed = db.execute(
            "SELECT COUNT(*) FROM tasks WHERE completed=1"
        ).fetchone()[0]

        quiz_count = db.execute(
            "SELECT COUNT(*) FROM results"
        ).fetchone()[0]

        totals = db.execute(
            "SELECT SUM(score),SUM(total) FROM results"
        ).fetchone()

    task_percent = round(completed / total * 100) if total else 0

    quiz_percent = (
        round((totals[0] or 0) / (totals[1] or 1) * 100)
        if totals[1] else 0
    )

    template = """
    <h1>Your progress 📊</h1>
    <p class="subtitle">A snapshot of your StudySmart activity.</p>

    <div class="grid">
        <div class="card">
            <div class="stat-icon">✅</div>
            <h2>Tasks completed</h2>
            <div class="number">{{ completed }}/{{ total }}</div>
            <div class="progress">
                <div style="width:{{ task_percent }}%"></div>
            </div>
            <p class="muted">{{ task_percent }}% completed</p>
        </div>

        <div class="card">
            <div class="stat-icon">📝</div>
            <h2>Quiz accuracy</h2>
            <div class="number">{{ quiz_percent }}%</div>
            <div class="progress">
                <div style="width:{{ quiz_percent }}%"></div>
            </div>
            <p class="muted">
                Across {{ quiz_count }} completed quizzes
            </p>
        </div>
    </div>

    <div class="card">
        <h2>Keep going! 🌟</h2>
        <p class="muted">
            Every revision session helps you build consistency.
        </p>
        <a class="button" href="/tasks">Open planner</a>
    </div>
    """

    return page(
        "Analytics",
        template,
        total=total,
        completed=completed,
        task_percent=task_percent,
        quiz_percent=quiz_percent,
        quiz_count=quiz_count
    )


# ==========================================
# ERROR PAGE
# ==========================================

@app.errorhandler(404)
def not_found(error):
    return page(
        "Not found",
        """
        <div class="card">
            <h1>Page not found</h1>
            <p class="muted">The page you're looking for doesn't exist.</p>
            <a class="button" href="/dashboard">Back to dashboard</a>
        </div>
        """
    ), 404


# ==========================================
# START APPLICATION
# ==========================================

initialise()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=True
    )