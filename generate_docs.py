"""
generate_docs.py
----------------
Generates the project documentation as a formatted .docx file.
Run:
    python generate_docs.py
Output:
    Drying_Predictor_Documentation.docx
"""

from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import copy

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def set_cell_bg(cell, hex_color):
    """Set background colour of a table cell."""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)

def add_heading(doc, text, level, color=None):
    p = doc.add_heading(text, level=level)
    if color:
        for run in p.runs:
            run.font.color.rgb = RGBColor(*color)
    return p

def add_para(doc, text, bold=False, italic=False, size=None, color=None, space_after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    if size:
        run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor(*color)
    return p

def add_bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.25 * (level + 1))
    run = p.add_run(text)
    run.font.size = Pt(11)
    return p

def add_numbered(doc, text):
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(text)
    run.font.size = Pt(11)
    return p

def add_note_box(doc, title, text, bg="F0F4FF", border_color="3B82F6"):
    """Add a visually distinct note/info box as a single-cell table."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.style = "Table Grid"
    cell = tbl.rows[0].cells[0]
    set_cell_bg(cell, bg)
    cell.paragraphs[0].clear()
    p = cell.paragraphs[0]
    r = p.add_run(f"ℹ  {title}")
    r.bold = True
    r.font.color.rgb = RGBColor(30, 80, 180)
    r.font.size = Pt(10)
    p2 = cell.add_paragraph(text)
    p2.runs[0].font.size = Pt(10)
    doc.add_paragraph()

def add_warning_box(doc, title, text):
    add_note_box(doc, title, text, bg="FFF8E1", border_color="F59E0B")

def add_flow_box(doc, steps):
    """Add a simple numbered-step flow as a shaded table column."""
    tbl = doc.add_table(rows=len(steps), cols=1)
    tbl.style = "Table Grid"
    for i, (emoji, step_text) in enumerate(steps):
        cell = tbl.rows[i].cells[0]
        bg = "EFF6FF" if i % 2 == 0 else "F8FAFC"
        set_cell_bg(cell, bg)
        cell.paragraphs[0].clear()
        p = cell.paragraphs[0]
        r = p.add_run(f"  {emoji}  Step {i+1}:  ")
        r.bold = True
        r.font.size = Pt(10)
        r2 = p.add_run(step_text)
        r2.font.size = Pt(10)
    doc.add_paragraph()

def add_two_col_table(doc, headers, rows, col_widths=None):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    # Header row
    hdr_cells = tbl.rows[0].cells
    for i, h in enumerate(headers):
        set_cell_bg(hdr_cells[i], "1E3A5F")
        p = hdr_cells[i].paragraphs[0]
        p.clear()
        run = p.add_run(h)
        run.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)
        run.font.size = Pt(10)
    # Data rows
    for ri, row_data in enumerate(rows):
        bg = "F8FAFC" if ri % 2 == 0 else "FFFFFF"
        data_cells = tbl.rows[ri + 1].cells
        for ci, cell_text in enumerate(row_data):
            set_cell_bg(data_cells[ci], bg)
            p = data_cells[ci].paragraphs[0]
            p.clear()
            run = p.add_run(str(cell_text))
            run.font.size = Pt(10)
    if col_widths:
        for row in tbl.rows:
            for ci, w in enumerate(col_widths):
                row.cells[ci].width = Inches(w)
    doc.add_paragraph()

def code_block(doc, text):
    """Add a monospaced code block using a shaded table."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.style = "Table Grid"
    cell = tbl.rows[0].cells[0]
    set_cell_bg(cell, "1E1E2E")
    cell.paragraphs[0].clear()
    for line in text.strip().split("\n"):
        p = cell.add_paragraph(line)
        run = p.runs[0] if p.runs else p.add_run(line)
        run.font.name = "Courier New"
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(200, 230, 200)
        p.paragraph_format.space_after = Pt(0)
    doc.add_paragraph()

# ---------------------------------------------------------------------------
# Document builder
# ---------------------------------------------------------------------------

def build_doc():
    doc = Document()

    # Page margins
    for section in doc.sections:
        section.top_margin    = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin   = Cm(2.5)
        section.right_margin  = Cm(2.5)

    # Default body font
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    # =========================================================================
    # COVER
    # =========================================================================
    doc.add_paragraph()
    doc.add_paragraph()
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("Smart Cloth Drying Predictor")
    r.bold = True
    r.font.size = Pt(28)
    r.font.color.rgb = RGBColor(15, 40, 90)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = subtitle.add_run("Complete Project Documentation")
    r2.font.size = Pt(16)
    r2.font.color.rgb = RGBColor(60, 100, 160)

    doc.add_paragraph()
    tagline = doc.add_paragraph()
    tagline.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = tagline.add_run("A beginner-friendly guide to understanding every part of the system")
    r3.italic = True
    r3.font.size = Pt(12)
    r3.font.color.rgb = RGBColor(100, 100, 100)

    doc.add_paragraph()
    doc.add_paragraph()
    doc.add_page_break()

    # =========================================================================
    # TABLE OF CONTENTS (manual)
    # =========================================================================
    add_heading(doc, "Table of Contents", 1, color=(15, 40, 90))
    toc_items = [
        ("1", "What Does This Project Do?"),
        ("2", "Hardware: The Physical Device"),
        ("3", "How Data Travels Through the System"),
        ("4", "The Dataset — What We Collected"),
        ("5", "Understanding the Sensor Behaviour"),
        ("6", "The Two Prediction Goals"),
        ("7", "How the 'Brain' Works (Machine Learning, Simply Explained)"),
        ("8", "Making More Training Data (Data Augmentation)"),
        ("9", "The Server — The Project's Control Room"),
        ("10", "The Website (Dashboard)"),
        ("11", "Continuous Learning — Getting Smarter Over Time"),
        ("12", "Project File Structure"),
        ("13", "How to Set Up and Run the Project"),
        ("14", "API Reference"),
        ("15", "Glossary"),
    ]
    for num, title_text in toc_items:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(f"  {num}.  {title_text}")
        r.font.size = Pt(11)
    doc.add_page_break()

    # =========================================================================
    # SECTION 1 — WHAT DOES THIS PROJECT DO
    # =========================================================================
    add_heading(doc, "1.  What Does This Project Do?", 1, color=(15, 40, 90))
    add_para(doc, (
        "Have you ever wondered — when I hang wet clothes to dry, how long will it actually take? "
        "This project builds a smart system that answers that question automatically, in real time."
    ), size=11, space_after=8)
    add_para(doc, (
        "A small electronic device is clipped to or placed near the clothes while they dry. "
        "It continuously measures three things:"
    ), size=11, space_after=4)
    add_bullet(doc, "How wet the cloth still is (using a moisture sensor).")
    add_bullet(doc, "The air temperature (in °C).")
    add_bullet(doc, "The relative humidity of the surrounding air (in %).")
    doc.add_paragraph()
    add_para(doc, (
        "Every minute, the device sends these three numbers to a computer over the internet. "
        "The computer uses a trained prediction program — the \"brain\" — to estimate:"
    ), size=11, space_after=4)
    add_bullet(doc, "How long in total this drying session will take (predicted from the first 15 minutes of data).")
    add_bullet(doc, "How many more minutes are left right now (updated every minute).")
    doc.add_paragraph()
    add_para(doc, (
        "A live website dashboard displays these predictions, a chart of the wetness reading over time, "
        "and the current status of the device connection."
    ), size=11, space_after=8)

    add_note_box(doc, "In plain English",
        "Imagine a smart timer that watches your clothes dry and updates its countdown every minute "
        "based on how quickly moisture is actually leaving the fabric — instead of just guessing a fixed time.")

    doc.add_page_break()

    # =========================================================================
    # SECTION 2 — HARDWARE
    # =========================================================================
    add_heading(doc, "2.  Hardware: The Physical Device", 1, color=(15, 40, 90))
    add_para(doc, (
        "The physical device is built from three off-the-shelf components that together cost less "
        "than a cup of coffee:"
    ), size=11, space_after=8)

    add_two_col_table(doc,
        ["Component", "What It Does", "Cost (approx.)"],
        [
            ["ESP32 microcontroller",
             "A tiny, WiFi-capable computer the size of a thumb drive. It runs the firmware that reads the sensors and sends data to the cloud every minute.",
             "~$4 USD"],
            ["DHT22 sensor",
             "Measures air temperature and relative humidity. Clips onto the circuit board with three wires.",
             "~$2 USD"],
            ["Resistive wetness sensor",
             "Two metal prongs that sit in contact with the cloth. When cloth is wet, electricity flows easily between the prongs (low resistance). As it dries, flow decreases. The ESP32 reads this as a number from 0 (soaking wet) to 4095 (bone dry).",
             "~$1 USD"],
        ],
        col_widths=[1.8, 3.8, 1.0],
    )

    add_heading(doc, "2.1  Understanding the Wetness Sensor Reading", 2)
    add_para(doc, (
        "The wetness sensor outputs an ADC (Analogue-to-Digital Converter) value between 0 and 4095. "
        "This is simply a number that represents electrical conductivity through the cloth:"
    ), size=11, space_after=6)
    add_two_col_table(doc,
        ["ADC Value", "What It Means"],
        [
            ["0 – 1500",  "Cloth is soaking wet — lots of water, electricity flows easily"],
            ["1500 – 3500", "Cloth is partially dry — water is evaporating"],
            ["3500 – 4095", "Cloth is nearly or fully dry — almost no water left"],
            ["4095 (maximum)", "Cloth is completely dry — no conductivity, circuit is open"],
        ],
        col_widths=[2.0, 4.5],
    )

    add_warning_box(doc, "Important — the reading is inverted!",
        "Confusingly, LOW numbers mean WET and HIGH numbers mean DRY. "
        "This is because water conducts electricity, so a wet cloth pulls the reading down. "
        "All code in this project accounts for this inversion automatically.")

    add_heading(doc, "2.2  What the Device Sends Each Minute", 2)
    add_para(doc, "Every 60 seconds the ESP32 publishes a message containing:", size=11, space_after=4)
    add_two_col_table(doc,
        ["Field", "Example Value", "Meaning"],
        [
            ["session_id", "1772908908", "A unique number identifying this drying session"],
            ["elapsed_min", "23", "How many minutes since the session started"],
            ["wetness", "1843", "Raw ADC sensor reading (0 = wet, 4095 = dry)"],
            ["temperature", "28.5", "Air temperature in °C"],
            ["humidity", "72.3", "Relative humidity in %"],
            ["state", "WET", "Whether the device thinks the cloth is still WET or already DRY"],
            ["device_id", "esp32-dryer-01", "Which physical device sent this message"],
        ],
        col_widths=[1.6, 1.8, 3.2],
    )
    doc.add_page_break()

    # =========================================================================
    # SECTION 3 — DATA FLOW
    # =========================================================================
    add_heading(doc, "3.  How Data Travels Through the System", 1, color=(15, 40, 90))
    add_para(doc, (
        "The system has four layers. Think of it like a chain of workers passing information along:"
    ), size=11, space_after=8)

    add_flow_box(doc, [
        ("📡", "ESP32 device measures sensors and sends a JSON message over WiFi once per minute."),
        ("☁️", "AWS IoT Core (Amazon's cloud) receives the message and forwards it to any subscribed listeners."),
        ("🖥️", "FastAPI server (running on your computer) receives the message, buffers it, runs the prediction brain, and stores it in a local database."),
        ("🌐", "Next.js website (browser dashboard) polls the server every 30 seconds and displays the latest prediction and charts."),
    ])

    add_para(doc, "Here is a more detailed view of what happens at each step:", size=11, space_after=6)
    add_two_col_table(doc,
        ["Layer", "Technology Used", "Role"],
        [
            ["IoT Device", "ESP32 + C++ firmware", "Reads sensors, packages data as JSON, sends via MQTT protocol"],
            ["Cloud Broker", "AWS IoT Core (MQTT)", "Receives device messages; routes them to the server using TLS-encrypted certificates"],
            ["Backend Server", "Python / FastAPI", "Buffers readings, runs ML predictions, stores sessions in SQLite database, exposes REST API"],
            ["Frontend Dashboard", "Next.js / React", "Web dashboard that polls the API every 30 s and shows live predictions, charts, and status"],
        ],
        col_widths=[1.5, 2.0, 3.1],
    )

    add_note_box(doc, "What is MQTT?",
        "MQTT is a lightweight messaging protocol designed for small devices with limited bandwidth "
        "(like microcontrollers). It works like a radio channel: the ESP32 broadcasts (publishes) on a "
        "channel called 'drying/data', and the server listens (subscribes) to that same channel. "
        "AWS IoT Core acts as the radio tower in the middle.")
    doc.add_page_break()

    # =========================================================================
    # SECTION 4 — THE DATASET
    # =========================================================================
    add_heading(doc, "4.  The Dataset — What We Collected", 1, color=(15, 40, 90))
    add_para(doc, (
        "Before the prediction brain could be trained, real drying sessions had to be recorded. "
        "The collected data is stored in a file called dataset.csv."
    ), size=11, space_after=8)

    add_two_col_table(doc,
        ["Statistic", "Value"],
        [
            ["Total rows", "~1,000"],
            ["Complete drying sessions", "4  (full wet-to-dry cycles)"],
            ["Incomplete sessions", "2  (device stopped early)"],
            ["Fabric types", "Handkerchief (3 sessions) and T-shirt (1 session)"],
            ["Handkerchief drying times", "58 – 91 minutes"],
            ["T-shirt drying time", "667 minutes (~11 hours)"],
        ],
        col_widths=[3.0, 3.5],
    )

    add_heading(doc, "4.1  Why Fabric Type Matters", 2)
    add_para(doc, (
        "A handkerchief and a t-shirt have very different drying characteristics. A handkerchief dries "
        "in under 90 minutes; a wet t-shirt can take over 10 hours. Mixing them in the same prediction "
        "model would produce useless results — like trying to use a formula for bicycles to predict how "
        "long a truck takes to stop."
    ), size=11, space_after=6)
    add_para(doc, (
        "For this reason, every part of the system maintains separate models and separate augmentation "
        "for each fabric class. The user selects the fabric type on the dashboard before a drying session."
    ), size=11, space_after=8)

    add_note_box(doc, "Only 4 complete sessions — is that enough?",
        "Four real sessions is a very small dataset by machine learning standards. "
        "This is why the project generates thousands of synthetic (artificial) sessions from physics rules. "
        "See Section 8 for how that works.")
    doc.add_page_break()

    # =========================================================================
    # SECTION 5 — SENSOR BEHAVIOUR
    # =========================================================================
    add_heading(doc, "5.  Understanding the Sensor Behaviour (The S-Curve)", 1, color=(15, 40, 90))
    add_para(doc, (
        "One of the most important things to understand about this project is the unusual way "
        "the wetness sensor behaves during drying. It does NOT rise steadily from 0 to 4095."
    ), size=11, space_after=6)

    add_para(doc, "What actually happens:", bold=True, size=11, space_after=4)
    add_bullet(doc, "Phase 1 — The plateau:  For 60–90% of the total drying time, the sensor reading rises very slowly with a lot of noise. The cloth is still holding water in its fibres.")
    add_bullet(doc, "Phase 2 — The spike:  In the last 15–30 minutes, the remaining surface moisture evaporates rapidly. The sensor reading shoots up from ~1500 to 4095 very quickly.")
    doc.add_paragraph()
    add_para(doc, (
        "This shape is called an S-curve or logistic curve in mathematics. "
        "It creates a challenge: for most of the drying time, the sensor reading alone tells us very "
        "little about how much time is left — because the cloth looks equally \"wet\" whether it's "
        "10 minutes into drying or 60 minutes in."
    ), size=11, space_after=6)

    add_warning_box(doc, "Why this makes prediction hard",
        "You cannot simply look at the current wetness number and calculate remaining time. "
        "A reading of 1200 could mean 'you have 80 minutes left' or 'you have 5 minutes left' "
        "depending on which fabric and which phase you are in. "
        "This is why the prediction brain uses a multi-stage strategy explained in Section 7.")
    doc.add_page_break()

    # =========================================================================
    # SECTION 6 — TWO PREDICTION GOALS
    # =========================================================================
    add_heading(doc, "6.  The Two Prediction Goals", 1, color=(15, 40, 90))
    add_para(doc, (
        "The system makes two distinct predictions, each serving a different purpose:"
    ), size=11, space_after=8)

    add_two_col_table(doc,
        ["Goal", "When It Activates", "What It Answers", "Method"],
        [
            ["Task 1: Total Drying Time",
             "After the first 15 minutes of a session",
             "\"How long will this entire session take?\"  e.g. 72 minutes",
             "Machine learning model trained on early-session patterns (temperature, humidity, initial wetness)"],
            ["Task 2: Remaining Time",
             "Continuously, from the 5th minute onward",
             "\"How many minutes are left right now?\"  updated every minute",
             "Multi-stage strategy (see Section 7.2)"],
        ],
        col_widths=[1.5, 1.6, 1.9, 1.6],
    )

    add_para(doc, (
        "Both predictions are shown simultaneously on the dashboard. Task 1 gives the big picture "
        "from early on; Task 2 gives a more precise real-time countdown as the session progresses."
    ), size=11, space_after=8)
    doc.add_page_break()

    # =========================================================================
    # SECTION 7 — HOW THE BRAIN WORKS
    # =========================================================================
    add_heading(doc, "7.  How the \"Brain\" Works (Machine Learning, Simply Explained)", 1, color=(15, 40, 90))

    add_heading(doc, "7.1  What is Machine Learning — Without the Jargon", 2)
    add_para(doc, (
        "Traditional computer programs follow explicit rules: 'IF wetness > 3000 THEN cloth is dry'. "
        "Machine learning is different: instead of writing the rules yourself, you show the computer "
        "lots of examples and let it discover the rules on its own."
    ), size=11, space_after=6)
    add_para(doc, (
        "In this project, the examples are the recorded drying sessions. Each session is a complete "
        "timeline of sensor readings from start to finish. The computer looks at all these sessions and "
        "learns patterns like: 'sessions that start with a temperature/humidity ratio above X tend to "
        "finish in under 70 minutes.'"
    ), size=11, space_after=6)
    add_note_box(doc, "An analogy",
        "Think of it like an experienced laundry worker who has watched hundreds of drying cycles. "
        "They have developed an intuition: 'it's a hot, dry day and a thin handkerchief — it'll be "
        "done in about an hour.' They didn't learn this from a manual; they learned it from experience. "
        "Machine learning is the computer version of building that experience.")

    add_heading(doc, "7.2  Task 1: Predicting Total Drying Time", 2)
    add_para(doc, (
        "After 15 minutes of readings, the system extracts three key numbers (called features) from "
        "the data and feeds them into a trained model:"
    ), size=11, space_after=6)
    add_two_col_table(doc,
        ["Feature", "Plain-English Meaning"],
        [
            ["Mean temperature / humidity ratio",
             "A measure of how good the drying conditions are. High temperature + low humidity = fast drying."],
            ["Initial wetness (normalised)",
             "How wet was the cloth at the very start? A heavier soaking means longer drying."],
            ["Mean drying rate",
             "How fast has the wetness been changing in these first 15 minutes? Even a small upward trend carries useful signal."],
        ],
        col_widths=[2.5, 4.1],
    )
    add_para(doc, (
        "These three numbers are fed into a Gradient Boosting model — a type of algorithm that builds "
        "a sequence of simple decision trees where each tree learns from the mistakes of the previous one. "
        "Think of it as a committee of specialists who each look at the same data and vote: the final "
        "prediction is their combined opinion."
    ), size=11, space_after=6)
    add_para(doc, (
        "A separate model is trained for handkerchiefs and for t-shirts (they have completely different "
        "physics, so one model cannot serve both)."
    ), size=11, space_after=8)

    add_heading(doc, "7.3  Task 2: Predicting Remaining Time (Multi-Stage Strategy)", 2)
    add_para(doc, (
        "Because of the S-curve behaviour, no single formula works at every point in the drying cycle. "
        "Instead, the system chooses a strategy based on where in the cycle it currently is:"
    ), size=11, space_after=6)

    add_two_col_table(doc,
        ["Stage", "When It Applies", "Method Used", "Why"],
        [
            ["Early stage",
             "Drying rate is very low (< 0.008 per min) — cloth is still in the flat plateau",
             "Return the Task 1 estimate, or say 'not enough signal yet'",
             "The sensor carries no useful information yet; no formula can help"],
            ["Active stage",
             "Sensor is visibly rising (rate ≥ 0.008)",
             "First tries fitting an S-curve to the data and extrapolating to 'fully dry'. Falls back to: remaining = (1 − current wetness) ÷ current rate",
             "The S-curve fit uses the shape of the rise; the rate formula is simpler but reliable"],
            ["Late stage",
             "Wetness is above 85% of full dry",
             "Straight-line extrapolation from the last few data points",
             "When cloth is nearly dry, the curve is nearly linear — simple maths is best"],
            ["Fallback",
             "If all three above fail",
             "A trained Ridge regression model using wetness, drying rate, and temperature/humidity ratio",
             "Safety net that always gives an answer even if the data is noisy or unusual"],
        ],
        col_widths=[1.2, 1.6, 2.2, 1.6],
    )

    add_heading(doc, "7.4  Model Validation: Leave-One-Out Cross-Validation (LOOCV)", 2)
    add_para(doc, (
        "With only 3–4 real sessions per fabric type, a standard train/test split is impossible "
        "(you cannot test on 20% of 4 sessions — that's less than one session). Instead, the system "
        "uses LOOCV:"
    ), size=11, space_after=6)
    add_numbered(doc, "Hold out one real session (pretend it was never seen before).")
    add_numbered(doc, "Train the model on all remaining real sessions + all synthetic sessions.")
    add_numbered(doc, "Test the trained model on the held-out session.")
    add_numbered(doc, "Repeat for each real session. Record the error each time.")
    add_numbered(doc, "The average error across all rounds is the model's honest accuracy estimate.")
    doc.add_paragraph()
    add_note_box(doc, "Why this is necessary",
        "LOOCV ensures the model is never tested on data it was trained on — which would be like "
        "asking a student to mark their own exam. The honest error we get from LOOCV is the accuracy "
        "you would expect on a brand-new, never-seen-before drying session in real life.")
    doc.add_page_break()

    # =========================================================================
    # SECTION 8 — DATA AUGMENTATION
    # =========================================================================
    add_heading(doc, "8.  Making More Training Data (Data Augmentation)", 1, color=(15, 40, 90))
    add_para(doc, (
        "Four real sessions is far too few to train a reliable machine learning model. "
        "The project addresses this in two ways:"
    ), size=11, space_after=8)

    add_heading(doc, "8.1  Time-Scaling Real Sessions", 2)
    add_para(doc, (
        "Each real session is stretched and compressed in time to simulate what would happen if "
        "the same cloth dried faster or slower (e.g. on a windy day vs. a still, humid day). "
        "For example, a 70-minute handkerchief session can be scaled to produce simulated sessions "
        "of 28 minutes, 45 minutes, 100 minutes, and so on — each with realistic sensor readings "
        "interpolated at 1-minute intervals."
    ), size=11, space_after=6)
    add_para(doc, (
        "This generates approximately 30 augmented sessions per fabric class from just 3–4 real ones."
    ), size=11, space_after=8)

    add_heading(doc, "8.2  Synthetic Sessions from Physics Rules", 2)
    add_para(doc, (
        "In addition to scaling, the project generates completely new artificial sessions from scratch "
        "using physics equations that model how cloth dries:"
    ), size=11, space_after=6)
    add_bullet(doc, "Higher temperature → faster evaporation → shorter session.")
    add_bullet(doc, "Higher humidity → slower evaporation → longer session.")
    add_bullet(doc, "The wetness curve follows a logistic S-shape with realistic noise added.")
    doc.add_paragraph()
    add_para(doc, (
        "These synthetic sessions are stored in synthetic_sessions.csv and used alongside real sessions "
        "during every training run. This gives the model a much wider range of conditions to learn from."
    ), size=11, space_after=8)

    add_note_box(doc, "Augmentation is fabric-specific",
        "Handkerchief sessions are only augmented with handkerchief-like parameters. "
        "T-shirt sessions are augmented separately. The two classes are never mixed. "
        "This preserves the physical reality that they dry completely differently.")
    doc.add_page_break()

    # =========================================================================
    # SECTION 9 — THE SERVER
    # =========================================================================
    add_heading(doc, "9.  The Server — The Project's Control Room", 1, color=(15, 40, 90))
    add_para(doc, (
        "The server is a Python program that runs on your computer (or a server machine). "
        "It is always-on while drying sessions are happening. It does four things simultaneously:"
    ), size=11, space_after=8)

    add_two_col_table(doc,
        ["Responsibility", "Details"],
        [
            ["Listen for sensor data",
             "Maintains a permanent connection to AWS IoT Core via MQTT and receives every message the ESP32 sends."],
            ["Run predictions",
             "After every new reading, runs Task 1 and Task 2 predictions and stores the result in memory."],
            ["Serve the API",
             "Exposes a set of HTTP endpoints that the dashboard polls every 30 seconds to get the latest predictions, session status, and sensor readings."],
            ["Store data & improve models",
             "Persists every reading to a local SQLite database. When a session completes, validates it and triggers automatic model retraining in the background."],
        ],
        col_widths=[2.0, 4.6],
    )

    add_heading(doc, "9.1  The API Endpoints", 2)
    add_para(doc, (
        "An API (Application Programming Interface) is a set of URLs your browser or any program can "
        "call to get data. Think of it as the server's menu of services:"
    ), size=11, space_after=6)

    add_two_col_table(doc,
        ["Endpoint (URL)", "Method", "What It Returns"],
        [
            ["/status", "GET", "Is the server healthy? Is the ESP32 connected? How many readings have been received?"],
            ["/prediction", "GET", "The latest Task 1 and Task 2 predictions for the current session, plus current wetness and state."],
            ["/session/current", "GET", "Session metadata (ID, fabric type, reading count) plus the last 10 raw sensor readings."],
            ["/session/fabric", "POST", "Set the fabric type (handkerchief or tshirt) for the current session."],
            ["/retrain/status", "GET", "Is an automatic retraining job running? When did the last one finish? What was its accuracy?"],
        ],
        col_widths=[1.8, 0.8, 4.0],
    )

    add_heading(doc, "9.2  Session Management", 2)
    add_para(doc, (
        "The server detects when a new session starts by noticing a change in the session_id field "
        "of incoming messages. When this happens:"
    ), size=11, space_after=4)
    add_numbered(doc, "The reading buffer for the old session is cleared.")
    add_numbered(doc, "All readings from the completed session are already safely stored in the database.")
    add_numbered(doc, "The retrainer checks if the completed session is good enough to learn from.")
    add_numbered(doc, "If yes, background retraining starts (predictions continue uninterrupted).")
    doc.add_paragraph()
    doc.add_page_break()

    # =========================================================================
    # SECTION 10 — FRONTEND
    # =========================================================================
    add_heading(doc, "10.  The Website (Dashboard)", 1, color=(15, 40, 90))
    add_para(doc, (
        "The dashboard is a modern, single-page web application built with Next.js and Tailwind CSS. "
        "It can be opened in any browser. It automatically refreshes its data every 30 seconds "
        "without needing to reload the page."
    ), size=11, space_after=8)

    add_heading(doc, "10.1  Dashboard Sections", 2)
    add_two_col_table(doc,
        ["Section", "What It Shows"],
        [
            ["Navigation Bar", "Site title and section navigation links. A green dot indicates the ESP32 is connected; red means disconnected."],
            ["Hero Section", "Fabric type selector (Handkerchief / T-shirt). Selecting a fabric sends a request to the server to apply the correct prediction model."],
            ["Prediction Section", "The two big predictions: 'Total drying time' and 'Time remaining'. Also shows the method the AI used to compute remaining time."],
            ["Wetness Chart", "A real-time line chart showing how the wetness sensor reading has changed since the session started."],
            ["Environment Chart", "Line charts for temperature and humidity over time — useful for understanding how conditions affected drying speed."],
            ["Session Info", "The last 10 raw readings in a table: elapsed minutes, wetness, temperature, humidity, and state."],
            ["Diagnostics", "Server and model health details, session ID, total reading count, and last update timestamp."],
        ],
        col_widths=[2.0, 4.6],
    )

    add_heading(doc, "10.2  How the Dashboard Gets Its Data", 2)
    add_para(doc, (
        "The dashboard uses a technique called SWR (Stale-While-Revalidate) polling. "
        "Every 30 seconds it silently contacts three server endpoints:"
    ), size=11, space_after=4)
    add_bullet(doc, "/status  →  to update the connection indicator")
    add_bullet(doc, "/prediction  →  to update the prediction cards")
    add_bullet(doc, "/session/current  →  to update the charts and readings table")
    doc.add_paragraph()
    add_para(doc, (
        "When the user changes the fabric type, an optimistic update is applied immediately "
        "(the button changes colour instantly) and the real server confirmation follows in the background."
    ), size=11, space_after=8)
    doc.add_page_break()

    # =========================================================================
    # SECTION 11 — CONTINUOUS LEARNING
    # =========================================================================
    add_heading(doc, "11.  Continuous Learning — Getting Smarter Over Time", 1, color=(15, 40, 90))
    add_para(doc, (
        "One of the most powerful features of this system is that it gets smarter every time "
        "you complete a new drying session — without any manual intervention from you."
    ), size=11, space_after=8)

    add_heading(doc, "11.1  How It Works", 2)
    add_flow_box(doc, [
        ("💧", "Every sensor reading that arrives is saved to a local SQLite database (a file called sessions.db on the server machine)."),
        ("🏁", "When a new session_id is detected, the server knows the previous session has ended."),
        ("✅", "The completed session is checked: Is it long enough (≥30 min)? Did it fully dry (has a DRY reading)? Is the fabric type known?"),
        ("🔬", "If it passes all checks, a background retraining job is started. Predictions for the current session continue without interruption."),
        ("🧠", "The retrainer loads all valid sessions from the database, combines them with synthetic sessions, and re-trains both models."),
        ("💾", "New model files are saved atomically (to a temporary file first, then renamed) so the server never loads a half-written file."),
        ("🔄", "The server hot-swaps the old models for the new ones in memory — no restart needed."),
    ])

    add_heading(doc, "11.2  Why Batch Retraining (Not Real-Time Learning)", 2)
    add_para(doc, (
        "Some AI systems update their knowledge with every single data point they receive. "
        "This project uses batch retraining (retrain after each complete session) instead. "
        "Here is why:"
    ), size=11, space_after=6)
    add_two_col_table(doc,
        ["Reason", "Explanation"],
        [
            ["LOOCV validation requires the full dataset",
             "To measure accuracy honestly (see Section 7.4), we must hold out one complete session at a time — this only makes sense once the session is fully finished."],
            ["Feature normalisation is stateful",
             "The wetness normalisation formula uses the minimum wetness of a session as a reference point. You cannot compute this until the session is complete."],
            ["Synthetic augmentation covers the full dataset",
             "The augmented sessions are generated from all real sessions together. Adding one new session means regenerating a better set of augmented data for everyone."],
        ],
        col_widths=[2.2, 4.4],
    )

    add_heading(doc, "11.3  Database Choice", 2)
    add_para(doc, (
        "The project uses SQLite for data storage. SQLite is a database that lives in a single file "
        "on the server machine. It requires no separate installation, no account, and no cost."
    ), size=11, space_after=6)
    add_two_col_table(doc,
        ["Option Considered", "Decision"],
        [
            ["SQLite (local file)", "✅ USED — zero cost, built into Python, sufficient for this data volume (~100 K rows/year max)"],
            ["AWS DynamoDB", "Can be adopted later if cloud storage is needed. Same DataStore abstraction, just swap the backend."],
            ["AWS RDS (PostgreSQL)", "Not recommended — free tier expires after 12 months."],
            ["Supabase", "Good alternative to DynamoDB if SQL queries are needed; adds an external dependency."],
        ],
        col_widths=[2.2, 4.4],
    )
    doc.add_page_break()

    # =========================================================================
    # SECTION 12 — FILE STRUCTURE
    # =========================================================================
    add_heading(doc, "12.  Project File Structure", 1, color=(15, 40, 90))
    add_para(doc, "Below is every important file in the project and what it does:", size=11, space_after=8)

    add_two_col_table(doc,
        ["File / Folder", "Purpose"],
        [
            ["dataset.csv", "The raw recorded drying sessions (~1,000 rows). The foundation of all training."],
            ["synthetic_sessions.csv", "~20,000 rows of artificially generated drying sessions. Auto-created by generate_synthetic_sessions.py."],
            ["preprocess.py", "Loads and cleans dataset.csv. Interpolates small gaps. Normalises the wetness reading. Adds derived features (drying rate, temperature/humidity ratio, etc.)."],
            ["augment.py", "Takes real sessions and creates time-scaled variants to expand the training dataset."],
            ["generate_synthetic_sessions.py", "Generates physics-based synthetic sessions from scratch, independent of the real data."],
            ["model_total_time.py", "Task 1 model code: feature extraction, 5 algorithm definitions, LOOCV validation, train_final_models() function."],
            ["model_remaining_time.py", "Task 2 prediction logic: 3-stage strategy (rate-based, logistic fit, late linear), plus the fallback Ridge model."],
            ["train_and_save.py", "One-time script: loads data, trains both models, saves them to server/models/ as .joblib files."],
            ["evaluate.py", "Runs LOOCV and prints accuracy reports. Used during development to compare algorithms."],
            ["analysis.py", "Exploratory script that plots the raw sessions and sensor behaviour. Used for understanding the data."],
            ["server/app.py", "The FastAPI web server. Defines all API endpoints. Manages startup/shutdown."],
            ["server/iot_client.py", "Connects to AWS IoT Core over MQTT and forwards incoming messages to the session manager."],
            ["server/session_manager.py", "Thread-safe buffer that accumulates readings, triggers predictions, persists to database, and detects session boundaries."],
            ["server/predictor.py", "Loads the .joblib model files and runs both predictions. Thread-safe hot-swap via reload()."],
            ["server/data_store.py", "SQLite abstraction: stores every reading, retrieves complete sessions for retraining."],
            ["server/retrainer.py", "Background retraining orchestrator: validates sessions, trains new models, saves atomically, hot-swaps."],
            ["server/config.py", "All configuration constants: AWS endpoint, MQTT topic, file paths, thresholds, feature toggles."],
            ["server/models/", "Folder containing the trained model files (.joblib). Auto-generated; not tracked in git."],
            ["server/certs/", "AWS IoT TLS certificate files. Not tracked in git; must be provided by the user."],
            ["server/sessions.db", "SQLite database file. Auto-created at first run; not tracked in git."],
            ["frontend/app/page.tsx", "The main dashboard page. Owns the SWR polling hooks and passes data to section components."],
            ["frontend/components/sections/", "HeroSection (fabric picker), PredictionSection, SensorChartSection, SessionInfoSection, DiagnosticsSection."],
            ["frontend/hooks/", "usePrediction, useSession, useStatus, useFabricMutation — the data-fetching hooks."],
            ["frontend/.env.local", "API URL configuration (NEXT_PUBLIC_API_URL=http://localhost:8000)."],
        ],
        col_widths=[2.6, 4.0],
    )
    doc.add_page_break()

    # =========================================================================
    # SECTION 13 — SETUP AND RUN
    # =========================================================================
    add_heading(doc, "13.  How to Set Up and Run the Project", 1, color=(15, 40, 90))

    add_heading(doc, "13.1  Prerequisites", 2)
    add_bullet(doc, "Python 3.11 or higher (python.org)")
    add_bullet(doc, "Node.js 20 or higher (nodejs.org)")
    add_bullet(doc, "An AWS account with IoT Core enabled")
    add_bullet(doc, "Three TLS certificate files from AWS IoT Core (device cert, private key, root CA)")
    doc.add_paragraph()

    add_heading(doc, "13.2  One-Time Setup", 2)
    add_numbered(doc, "Clone the repository to your machine.")
    add_numbered(doc, "Edit server/config.py — replace YOUR_ENDPOINT.iot.YOUR_REGION.amazonaws.com with your AWS IoT endpoint URL.")
    add_numbered(doc, "Place the three certificate files in server/certs/  (device.pem.crt,  private.pem.key,  root-CA.crt).")
    add_numbered(doc, "Install Python dependencies:")
    doc.add_paragraph()
    code_block(doc, "pip install -r requirements.txt\npip install matplotlib")
    add_numbered(doc, "Generate synthetic training data:")
    code_block(doc, "python generate_synthetic_sessions.py")
    add_numbered(doc, "Train and save the ML models:")
    code_block(doc, "python train_and_save.py")
    add_numbered(doc, "Install frontend dependencies:")
    code_block(doc, "cd frontend\nnpm install")

    add_heading(doc, "13.3  Running the Server", 2)
    code_block(doc, "cd server\nuvicorn app:app --host 0.0.0.0 --port 8000 --reload")
    add_para(doc, "The server will log:", size=11, space_after=4)
    add_bullet(doc, "Models loaded.")
    add_bullet(doc, "Data store ready.")
    add_bullet(doc, "Auto-retraining enabled.")
    add_bullet(doc, "Connected to AWS IoT Core (once the ESP32 starts sending).")
    doc.add_paragraph()

    add_heading(doc, "13.4  Running the Frontend", 2)
    add_para(doc, "Create frontend/.env.local with:", size=11, space_after=4)
    code_block(doc, "NEXT_PUBLIC_API_URL=http://localhost:8000")
    add_para(doc, "Then start the development server:", size=11, space_after=4)
    code_block(doc, "cd frontend\nnpm run dev")
    add_para(doc, "Open http://localhost:3000 in your browser.", size=11, space_after=8)

    add_heading(doc, "13.5  Retraining Models Manually", 2)
    add_para(doc, (
        "The server retrains automatically after each completed session. "
        "If you want to manually retrain (e.g. after adding sessions to dataset.csv):"
    ), size=11, space_after=4)
    code_block(doc, "# From the repository root:\npython train_and_save.py")
    add_para(doc, "Then restart the server to load the new models.", size=11, space_after=4)
    doc.add_page_break()

    # =========================================================================
    # SECTION 14 — API REFERENCE
    # =========================================================================
    add_heading(doc, "14.  API Reference", 1, color=(15, 40, 90))

    add_heading(doc, "GET /status", 2)
    add_para(doc, "Returns server health and current session overview.", size=11, space_after=4)
    code_block(doc, """{
  "status": "ok",
  "mqtt_connected": true,
  "model_loaded": true,
  "session_id": "1772908910",
  "readings_count": 47,
  "last_updated": "2026-03-27T14:32:00Z"
}""")

    add_heading(doc, "GET /prediction", 2)
    add_para(doc, "Returns the latest ML predictions for the active session.", size=11, space_after=4)
    code_block(doc, """{
  "session_id": "1772908910",
  "fabric_type": "handkerchief",
  "elapsed_min": 47,
  "current_wetness": 2300,
  "current_state": "WET",
  "prediction": {
    "remaining_min": 18.5,
    "total_min": 65.0,
    "std_min": null,
    "method": "logistic_fit",
    "predicted_at": "2026-03-27T14:32:00Z",
    "elapsed_min": 47
  },
  "readings_count": 47,
  "last_updated": "2026-03-27T14:32:00Z"
}""")

    add_heading(doc, "POST /session/fabric", 2)
    add_para(doc, "Set the fabric type for the current session. Must be called before drying starts.", size=11, space_after=4)
    add_para(doc, "Request body:", bold=True, size=10, space_after=2)
    code_block(doc, '{ "fabric_type": "handkerchief" }   // or "tshirt"')
    add_para(doc, "Response:", bold=True, size=10, space_after=2)
    code_block(doc, '{ "status": "ok", "fabric_type": "handkerchief" }')

    add_heading(doc, "GET /retrain/status", 2)
    add_para(doc, "Returns the current state of the continuous learning system.", size=11, space_after=4)
    code_block(doc, """{
  "auto_retrain": true,
  "retrain_in_progress": false,
  "last_retrain_at": "2026-03-27T13:00:00Z",
  "last_retrain_session": "1772908910",
  "last_mae": { "handkerchief": 4.2, "tshirt": null },
  "last_error": null,
  "sessions_in_db": 7
}""")
    add_para(doc, "  last_mae is the Mean Absolute Error in minutes — how far off the model's predictions were on average during the last validation run.", size=10, italic=True)
    doc.add_page_break()

    # =========================================================================
    # SECTION 15 — GLOSSARY
    # =========================================================================
    add_heading(doc, "15.  Glossary", 1, color=(15, 40, 90))
    add_para(doc, "A plain-English definition of every technical term used in this document:", size=11, space_after=8)

    terms = [
        ("ADC (Analogue-to-Digital Converter)",
         "A chip inside the ESP32 that converts a physical measurement (voltage from the wetness sensor) into a number between 0 and 4095."),
        ("API (Application Programming Interface)",
         "A set of URLs that a program exposes so other programs can request data from it. Like a waiter taking orders in a restaurant."),
        ("Augmentation",
         "Creating new artificial training examples by transforming existing real ones (e.g. stretching a session in time to simulate a faster-drying day)."),
        ("Batch retraining",
         "Retraining the model on the full accumulated dataset at once, after a complete session, rather than updating continuously."),
        ("Cross-validation (LOOCV)",
         "A technique for estimating how well a model will perform on new data by testing it on examples it has never seen during training."),
        ("Dashboard",
         "The web page that shows all live predictions, charts, and status information."),
        ("DHT22",
         "A sensor chip that measures temperature and relative humidity."),
        ("ESP32",
         "A small, inexpensive WiFi-capable microcontroller (tiny computer) that runs the device firmware."),
        ("Fabric class",
         "The category of clothing: handkerchief or t-shirt. Each class has different drying physics and gets its own separate AI model."),
        ("FastAPI",
         "A Python framework for building web APIs quickly. The server is built on FastAPI."),
        ("Feature",
         "A number that summarises one aspect of the data and is fed as input to the ML model. E.g. 'mean drying rate in the first 15 minutes'."),
        ("Gradient Boosting",
         "A machine learning algorithm that builds many simple decision trees in sequence, each one learning from the errors of the previous one."),
        ("Hot-swap",
         "Replacing the model in memory with a newly retrained version without restarting the server. Predictions continue without interruption."),
        ("joblib",
         "A Python library used to save and load trained ML model objects to/from files on disk."),
        ("JSON",
         "JavaScript Object Notation. A simple text format for sending structured data over the internet, e.g. {\"wetness\": 1843, \"temperature\": 28.5}."),
        ("Logistic (S-curve)",
         "A mathematical function that starts flat, rises steeply in the middle, then levels off at the top. Describes how the wetness sensor behaves."),
        ("MAE (Mean Absolute Error)",
         "The average size of prediction errors, in minutes. Lower is better. E.g. MAE=5 min means predictions are off by 5 minutes on average."),
        ("MQTT",
         "A lightweight messaging protocol used to send small data packets from IoT devices to cloud servers. Designed for low-bandwidth connections."),
        ("Next.js",
         "A React-based framework for building web applications. The dashboard frontend is built with Next.js."),
        ("Normalisation",
         "Scaling a number to a 0–1 range so different sensors can be compared fairly and the ML model isn't confused by different scales."),
        ("Predictor",
         "The Python class in server/predictor.py that loads the trained models and runs predictions on incoming sensor data."),
        ("Ridge regression",
         "A simple type of machine learning model that fits a straight line (or hyperplane) through data, with a penalty to prevent overfitting."),
        ("Session",
         "One complete drying cycle — from placing wet clothes out to dry until they are fully dry. Each session has a unique ID."),
        ("SQLite",
         "A lightweight database that lives in a single file. No server needed. Used here to store all sensor readings for continuous learning."),
        ("SWR (Stale-While-Revalidate)",
         "A data-fetching strategy used by the dashboard: show the last known data immediately, then silently fetch fresh data in the background."),
        ("Synthetic sessions",
         "Artificial drying sessions generated by physics equations, used to supplement the small real dataset for training."),
        ("TLS certificates",
         "Digital identity files that prove the server and device are who they claim to be, enabling encrypted communication with AWS IoT Core."),
        ("wetness_norm",
         "The normalised wetness value: 0.0 = as wet as the cloth was at the start, 1.0 = fully dry (ADC 4095). Used by the ML models."),
    ]
    add_two_col_table(doc,
        ["Term", "Definition"],
        terms,
        col_widths=[2.2, 4.4],
    )

    doc.add_page_break()

    # =========================================================================
    # BACK COVER
    # =========================================================================
    doc.add_paragraph()
    doc.add_paragraph()
    footer_p = doc.add_paragraph()
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = footer_p.add_run("Smart Cloth Drying Predictor — Project Documentation")
    r.bold = True
    r.font.size = Pt(13)
    r.font.color.rgb = RGBColor(15, 40, 90)

    footer_p2 = doc.add_paragraph()
    footer_p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = footer_p2.add_run(
        "Built with: ESP32  •  AWS IoT Core  •  Python / FastAPI  •  scikit-learn  •  Next.js\n"
        "Generated 2026-03-27"
    )
    r2.font.size = Pt(10)
    r2.font.color.rgb = RGBColor(100, 100, 100)

    return doc


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    output_path = "Drying_Predictor_Documentation.docx"
    print("Building documentation...")
    doc = build_doc()
    doc.save(output_path)
    print(f"Saved: {output_path}")
