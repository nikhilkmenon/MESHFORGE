# -*- coding: utf-8 -*-
"""
Generates the detailed MeshForge daily development log PDF
(17-27 June 2026, excluding Sunday 21 June) with appendices.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle,
    HRFlowable, ListFlowable, ListItem, Preformatted, KeepTogether
)

# ---- Brand palette (from index.html Tailwind config) ----
PURPLE   = colors.HexColor("#5B53C4")
PURPLE_L = colors.HexColor("#7F77DD")
TEAL     = colors.HexColor("#1D9E75")
AMBER    = colors.HexColor("#9C6212")
BLUE     = colors.HexColor("#185FA5")
INK      = colors.HexColor("#1B2230")
MUTE     = colors.HexColor("#5A6678")
LIGHT    = colors.HexColor("#EEF1F7")
CODEBG   = colors.HexColor("#F5F6FA")
RULE     = colors.HexColor("#D5DBE6")

styles = getSampleStyleSheet()
def S(name, **kw):
    base = kw.pop("parent", styles["Normal"])
    return ParagraphStyle(name, parent=base, **kw)

body   = S("body", fontSize=9.5, leading=14, alignment=TA_JUSTIFY, textColor=INK, spaceAfter=4)
bullet = S("bullet", parent=body, alignment=TA_LEFT, leftIndent=2, spaceAfter=2)
label  = S("label", fontSize=8, leading=11, textColor=PURPLE, fontName="Helvetica-Bold", spaceBefore=5, spaceAfter=2)
h1     = S("h1", fontSize=20, leading=24, textColor=PURPLE, fontName="Helvetica-Bold", spaceAfter=6)
h2     = S("h2", fontSize=14, leading=18, textColor=PURPLE, fontName="Helvetica-Bold", spaceBefore=10, spaceAfter=6)
h3     = S("h3", fontSize=11, leading=15, textColor=INK, fontName="Helvetica-Bold", spaceBefore=8, spaceAfter=3)
daytitle = S("daytitle", fontSize=13, leading=16, textColor=colors.white, fontName="Helvetica-Bold")
daymeta  = S("daymeta", fontSize=8.5, leading=12, textColor=colors.white)
small  = S("small", fontSize=8, leading=11, textColor=MUTE)
code   = S("code", fontName="Courier", fontSize=7, leading=9, textColor=INK)
cover_title = S("cover_title", fontSize=34, leading=38, textColor=PURPLE, fontName="Helvetica-Bold", alignment=TA_CENTER)
cover_sub   = S("cover_sub", fontSize=13, leading=18, textColor=INK, alignment=TA_CENTER)
cover_small = S("cover_small", fontSize=10, leading=15, textColor=MUTE, alignment=TA_CENTER)
cellb  = S("cellb", fontSize=8, leading=11, textColor=INK)
cellbb = S("cellbb", parent=cellb, fontName="Helvetica-Bold")
cellh  = S("cellh", fontSize=8, leading=11, textColor=colors.white, fontName="Helvetica-Bold")
cellc  = S("cellc", fontName="Courier", fontSize=7.5, leading=10, textColor=INK)

story = []

def ul(items, st=bullet):
    return ListFlowable(
        [ListItem(Paragraph(t, st), leftIndent=10, value="•") for t in items],
        bulletType="bullet", bulletColor=PURPLE_L, bulletFontSize=8,
        leftIndent=12, spaceBefore=1, spaceAfter=4)

def field(name, items):
    out = [Paragraph(name, label)]
    out.append(Paragraph(items, body) if isinstance(items, str) else ul(items))
    return out

def codebox(text, w=170*mm):
    t = Table([[Preformatted(text, code)]], colWidths=[w])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0),(-1,-1), CODEBG),
        ("BOX", (0,0),(-1,-1), 0.5, RULE),
        ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
        ("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4),
    ]))
    return [Spacer(1,2), t, Spacer(1,4)]

def tbl(header, rows, widths, fontheader=cellh, body_style=None, zebra=True):
    data = [[Paragraph(h, fontheader) for h in header]]
    for r in rows:
        data.append([c if hasattr(c, "wrap") else Paragraph(str(c), cellb) for c in r])
    t = Table(data, colWidths=widths, repeatRows=1)
    sty = [
        ("BACKGROUND",(0,0),(-1,0), PURPLE),
        ("GRID",(0,0),(-1,-1),0.4, RULE),
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5),
        ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),
    ]
    if zebra:
        sty.append(("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, LIGHT]))
    t.setStyle(TableStyle(sty))
    return t

# ============================================================ COVER
story += [Spacer(1, 55*mm),
          Paragraph("MeshForge", cover_title), Spacer(1,4),
          Paragraph("Daily Development Log", S("ct2", parent=cover_title, fontSize=20, textColor=INK)),
          Spacer(1,10),
          HRFlowable(width="40%", thickness=2, color=PURPLE_L, spaceBefore=4, spaceAfter=14, hAlign="CENTER"),
          Paragraph("Detailed Engineering Record &mdash; Heterogeneous Hardware Cluster Orchestration", cover_sub),
          Spacer(1,6),
          Paragraph("Reporting period: 17 June 2026 &ndash; 27 June 2026", cover_sub),
          Paragraph("Working days logged: 10 (Sunday 21 June excluded)", cover_small),
          Spacer(1,34),
          Paragraph("Prepared by: Nikhil K Menon", cover_small),
          Paragraph("Project: MeshForge open-source cluster orchestration platform", cover_small),
          Paragraph("Reference: Request for Proposal &mdash; MeshForge, June 2026", cover_small),
          PageBreak()]

# ============================================================ CONTENTS
story += [Paragraph("Contents", h2)]
toc = [
 "1.&nbsp;&nbsp;Project Overview &amp; RFP Analysis",
 "2.&nbsp;&nbsp;Milestone Map (M1&ndash;M7)",
 "3.&nbsp;&nbsp;Daily Development Log (10 working days)",
 "4.&nbsp;&nbsp;Sprint Close-out &mdash; Assumptions, Risks &amp; Recommendation",
 "Appendix A &mdash; System Architecture",
 "Appendix B &mdash; Device Inventory (15 devices)",
 "Appendix C &mdash; Capability Tag Vocabulary (21 tags)",
 "Appendix D &mdash; Hardware Conflict Rules",
 "Appendix E &mdash; Backend API Reference",
 "Appendix F &mdash; Project File Inventory",
 "Appendix G &mdash; Glossary",
]
story += [ul(toc)]
story += [PageBreak()]

# ============================================================ 1. OVERVIEW
story += [Paragraph("1.  Project Overview &amp; RFP Analysis", h2)]
story += [Paragraph(
 "MeshForge is an open-source platform that lets makers, students and embedded developers "
 "visually map a cluster of heterogeneous devices &mdash; Raspberry Pi, ESP32, Arduino and "
 "Linux PCs &mdash; and then automatically distribute the work of an uploaded program across "
 "those devices based on each device&rsquo;s physical capabilities and the communication "
 "latency between them. Unlike Node-RED, ESPHome or Home Assistant, which route <i>messages</i> "
 "between devices, MeshForge routes <i>work</i>: it reads a program, divides it into tasks, and "
 "assigns each task to the device best able to run it.", body)]
story += [Paragraph(
 "The governing Request for Proposal scopes a one-month research and proof-of-concept sprint to "
 "validate the core technical assumptions and produce a working end-to-end demonstration. This "
 "log documents ten working days from 17 to 27 June 2026, covering the routing engine, the "
 "LLM-driven program-upload flow, the context and guardrail layers, full device coverage, "
 "desktop packaging, and the proof-of-concept demonstration.", body)]
story += [Paragraph("RFP solution components", label)]
story += [ul([
 "<b>Visual topology canvas</b> &mdash; drag device nodes, connect with typed edges showing live latency.",
 "<b>Workflow / routing engine</b> &mdash; scores every device against every task by capability, load and latency.",
 "<b>Code generation &amp; build pipeline</b> &mdash; ESPHome YAML, Arduino .ino and systemd units from the topology.",
 "<b>Deployment layer</b> &mdash; one-click push over SSH (Linux), OTA (ESP32) and USB serial (Arduino).",
])]
story += [Paragraph("Task division model", label)]
story += [Paragraph(
 "Per the RFP &lsquo;Uploading and Task Division&rsquo; section, an uploaded program is divided into "
 "tasks across five bases &mdash; <b>sensor</b>, <b>compute</b>, <b>actuator</b>, <b>network</b> and "
 "<b>storage</b> &mdash; using an LLM constrained by a hardware knowledge base, a context file and "
 "guardrails. Routing is grounded by three context layers: the hardware knowledge base (what is "
 "physically true of each device), the canvas topology (which devices actually exist), and the "
 "user&rsquo;s form answers (facts found nowhere in the code, e.g. which pin a sensor is wired to).", body)]
story += [Paragraph(
 "<b>Key architecture decision.</b> The RFP proposes building on a fork of Node-RED. For the PoC we "
 "instead implemented a single-file frontend (<font face='Courier'>index.html</font> + Tailwind) over "
 "a FastAPI backend, with task division delegated to an LLM (Groq) grounded by a structured hardware "
 "knowledge base. This maximised PoC velocity; the trade-offs are recorded in the Day&nbsp;1 entry and "
 "the closing risk assessment.", body)]

# ---- Milestone table ----
story += [Paragraph("2.  Milestone Map (RFP M1&ndash;M7)", h2)]
mrows = [
 ["M1 &mdash; Dev environment","Toolchain runs locally; transport latency benchmarks","Jun 17"],
 ["M2 &mdash; Hardware node types","Device node types draggable &amp; configurable; latency-coloured edges","Jun 18&ndash;19"],
 ["M3 &mdash; Routing engine","Tasks assigned correctly across test scenarios via REST API","Jun 20, 22"],
 ["M4 &mdash; Code generation","ESPHome YAML / Arduino .ino / Pi service from topology","Jun 22, 26"],
 ["M5 &mdash; Frontend integration","Browser upload produces assignments visible on canvas","Jun 23&ndash;25"],
 ["M6 &mdash; Live PoC demo","3-device pipeline deployed through MeshForge","Jun 27"],
 ["M7 &mdash; Research report","Latency, validated assumptions, risk &amp; go/no-go","Jun 27"],
]
story += [tbl(["Milestone","RFP success criterion","Covered on"],
              [[Paragraph(a,cellbb),Paragraph(b,cellb),Paragraph(c,cellb)] for a,b,c in mrows],
              [38*mm,98*mm,30*mm])]
story += [PageBreak()]

# ============================================================ DAILY ENTRIES
DAY_COLORS = [PURPLE, BLUE, AMBER, TEAL, PURPLE, BLUE, AMBER, TEAL, PURPLE, BLUE]

def day_header(n, weekday, date, theme, milestone, color):
    head = Table([[Paragraph(f"Day {n} &nbsp;&bull;&nbsp; {weekday}, {date}", daytitle),
                   Paragraph(milestone, daymeta)]], colWidths=[120*mm, 50*mm])
    head.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),color),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(0,0),8),("RIGHTPADDING",(-1,0),(-1,0),8),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ("ALIGN",(1,0),(1,0),"RIGHT")]))
    bar = Table([[Paragraph(f"<b>Focus:</b> {theme}", small)]], colWidths=[170*mm])
    bar.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),LIGHT),
        ("LEFTPADDING",(0,0),(-1,-1),8),("TOPPADDING",(0,0),(-1,-1),3),
        ("BOTTOMPADDING",(0,0),(-1,-1),3),("LINEBELOW",(0,0),(-1,-1),0.4,RULE)]))
    return [head, bar, Spacer(1,5)]

def render_day(d, color):
    flow = day_header(d["n"], d["weekday"], d["date"], d["theme"], d["milestone"], color)
    flow += field("OBJECTIVES", d["objectives"])
    flow += field("WORK COMPLETED", d["work"])
    if d.get("tech"): flow += field("TECHNICAL DETAIL &amp; FILES TOUCHED", d["tech"])
    if d.get("snippet"):
        flow += [Paragraph(d["snippet"][0], label)]
        flow += codebox(d["snippet"][1])
    flow += field("CHALLENGES &amp; RESOLUTIONS", d["challenges"])
    if d.get("testing"): flow += field("TESTING &amp; VERIFICATION", d["testing"])
    flow += field("OUTCOME / DELIVERABLE", d["outcome"])
    flow += [Spacer(1,4), HRFlowable(width="100%", thickness=0.6, color=RULE, spaceBefore=2, spaceAfter=10)]
    return flow

days = [
 {"n":1,"weekday":"Wednesday","date":"17 June 2026","milestone":"M1 &mdash; Dev environment",
  "theme":"RFP analysis, architecture decisions, environment bring-up",
  "objectives":["Decompose the RFP into concrete, buildable work items.",
   "Decide the proof-of-concept architecture and technology stack.",
   "Stand up a reproducible local development environment."],
  "work":["Read the RFP end to end and extracted the four solution components, the seven milestones "
   "(M1&ndash;M7) and the four-week success criteria into a working backlog.",
   "Catalogued the three RFP data sources for device characterisation &mdash; datasheets, the "
   "capability vocabulary, and live runtime telemetry &mdash; and the 21-tag capability model the "
   "routing engine must understand.",
   "Selected the PoC stack: a single-file Tailwind frontend, a FastAPI backend, and an LLM (Groq) "
   "for task division rather than a hand-written scoring loop.",
   "Created the Python virtual environment and installed FastAPI, Uvicorn and the Groq client; pinned "
   "them in requirements.txt."],
  "tech":["<font face='Courier'>requirements.txt</font>: fastapi, uvicorn, groq.",
   "<font face='Courier'>venv/</font> created; project skeleton under <font face='Courier'>~/Desktop/MESHFORGE</font>."],
  "challenges":["The RFP specifies building on a Node-RED fork; forking and re-theming it would consume "
   "most of the sprint. Resolved to build a purpose-built canvas for the PoC and revisit Node-RED only "
   "if the concept validates &mdash; deviation logged.",
   "The RFP scoring approach is deterministic; chose an LLM grounded by a knowledge base instead, which "
   "better matches the later &lsquo;upload a program and divide it&rsquo; requirement."],
  "testing":["Verified the virtual environment imports fastapi, uvicorn and groq without error."],
  "outcome":"Architecture decision record, prioritised backlog mapped to M1&ndash;M7, and a working "
   "virtual environment with dependencies pinned."},

 {"n":2,"weekday":"Thursday","date":"18 June 2026","milestone":"M2 &mdash; Node types",
  "theme":"Topology canvas, drag-and-drop device nodes, configuration panel",
  "objectives":["Build the visual topology canvas shell and dark theme.",
   "Implement drag-and-drop creation of device nodes and a per-device configuration panel.",
   "Draw latency-aware connections between master and slave devices."],
  "work":["Scaffolded <font face='Courier'>index.html</font> with the Tailwind theme (dark background, "
   "surface and accent palette), a top bar with topology summary, a left device palette, a centre "
   "dot-grid canvas, and a right configuration sidebar.",
   "Implemented sidebar&rarr;canvas drag-and-drop that instantiates a positioned device card; cards are "
   "themselves draggable around the canvas.",
   "Built the configuration panel: device name (live-updates the card), IP/hostname, master selector "
   "with cyclic-dependency detection, capability checkboxes, connection-type dropdown with a "
   "green/amber/red latency badge, and a flash-method selector.",
   "Rendered SVG Bezier connection lines between master and slave nodes with a floating latency label, "
   "and wired the top-bar device-count and slowest-link summary.",
   "Initialised the git repository and committed the prototype with a README."],
  "tech":["Functions: <font face='Courier'>handleSidebarDragStart, handleDrop, renderCanvas, "
   "selectDevice, updateConnection, deleteSelectedDevice</font>.",
   "Commits: &lsquo;Initial commit: MeshForge prototype&rsquo;, README updates (18 Jun)."],
  "challenges":["Connection lines had to track cards while dragging &mdash; solved with a global "
   "<font face='Courier'>mousemove</font> handler that updates coordinates and re-runs "
   "<font face='Courier'>renderCanvas</font>.",
   "Accidental text selection during drag &mdash; suppressed with "
   "<font face='Courier'>user-select:none</font> while re-enabling it inside inputs."],
  "testing":["Manually dragged each device type onto the canvas; confirmed live title updates, master "
   "linking, latency badge colour changes and clean deletion with master-reference cleanup."],
  "outcome":"Interactive topology canvas with draggable, configurable device nodes and latency-coloured "
   "edges &mdash; M2 criteria met for the initial device set."},

 {"n":3,"weekday":"Friday","date":"19 June 2026","milestone":"M2 &mdash; Device data",
  "theme":"Hardware knowledge base, capability vocabulary, conflict rules, LLM prompt",
  "objectives":["Characterise every supported device from datasheets.",
   "Define the 21-tag capability vocabulary and the hardware conflict rules.",
   "Author the LLM system prompt and few-shot examples that ground routing."],
  "work":["Compiled datasheet specifications for 15 devices &mdash; 5 Arduino, 4 Espressif, 4 Raspberry "
   "Pi and 2 Linux nodes &mdash; into the dataset (see Appendix B).",
   "Authored <font face='Courier'>meshforge_system_prompt.txt</font> in four sections: device "
   "specifications, capability-tag definitions and limits, hardware conflict rules, and routing "
   "decision rules.",
   "Built <font face='Courier'>capability_limits.csv</font> and "
   "<font face='Courier'>hardware_conflicts.csv</font>, encoding per-tag hard limits and conflicts such "
   "as C001 (ESP32 ADC2 unusable while WiFi is active) &mdash; see Appendices C and D.",
   "Produced <font face='Courier'>meshforge_dataset.jsonl</font> (61 routing records) and "
   "<font face='Courier'>meshforge_few_shot.json</font> (5 representative routing decisions); added a "
   "<font face='Courier'>test.c</font> sample program."],
  "tech":["DATASET/: meshforge_system_prompt.txt, capability_limits.csv, hardware_conflicts.csv, "
   "meshforge_dataset.jsonl, meshforge_few_shot.json.",
   "Commit: &lsquo;Update MeshForge: add scripts, C test, dataset and update UI&rsquo; (19 Jun)."],
  "challenges":["Normalising heterogeneous datasheets into a single 21-tag vocabulary required "
   "judgement (e.g. the Raspberry Pi has no on-board ADC, so it must never receive an analog-input task "
   "&mdash; rules C002/C003).",
   "Conflict encoding had to capture severity (critical / warning / informational) and a per-rule "
   "mitigation so guardrails can re-check them later."],
  "testing":["Spot-checked each device&rsquo;s tags against its datasheet; confirmed the few-shot "
   "decisions agree with the conflict CSV (analog to Arduino, ML to Pi, realtime off the Pi)."],
  "outcome":"A structured, datasheet-backed hardware knowledge base plus a grounded LLM prompt and "
   "few-shot set &mdash; the factual backbone of the routing engine."},

 {"n":4,"weekday":"Saturday","date":"20 June 2026","milestone":"M3 &mdash; Routing engine",
  "theme":"FastAPI backend, Groq integration, REST routing API",
  "objectives":["Stand up the backend and the task-routing REST endpoint.",
   "Integrate the Groq LLM with the system prompt and few-shot examples.",
   "Validate routing against the defined test scenarios."],
  "work":["Built <font face='Courier'>server.py</font> (FastAPI): loads the API key, assembles the "
   "system prompt plus few-shot block, and serves <font face='Courier'>index.html</font> at the root.",
   "Implemented <font face='Courier'>POST /api/route-tasks</font>: formats canvas devices and the "
   "workflow into a prompt, calls Groq deterministically (temperature&nbsp;0, JSON response format), and "
   "returns a structured assignments object.",
   "Wired the frontend &lsquo;Auto-assign Tasks&rsquo; action to the endpoint and applied returned "
   "assignments as task pills on the canvas cards.",
   "Exercised the routing scenarios from the few-shot/dataset."],
  "tech":["Endpoint <font face='Courier'>/api/route-tasks</font>; Pydantic "
   "<font face='Courier'>RouteRequest</font>; response_format = json_object.",
   "Frontend: <font face='Courier'>autoAssignTasks()</font> with id/name/type matching fallback."],
  "snippet":["Routing response schema (per assignment)",
   '{\n  "assignments": [{\n    "function": "read_temperature",\n    "device": "arduino_uno",\n'
   '    "task_type": "sensor",\n    "needs": ["analog_in"],\n    "conflicts_checked": ["C002"],\n'
   '    "warnings": [],\n    "reasoning": "analogRead() needs ADC; Pi has none."\n  }],\n'
   '  "pipeline_order": ["read_temperature", ...],\n  "data_flow": [...]\n}'],
  "challenges":["Guaranteeing machine-readable output &mdash; enforced JSON response format and a strict "
   "output schema in the prompt.",
   "The LLM occasionally echoed device names rather than ids; added a three-tier matching fallback "
   "(id &rarr; name &rarr; type)."],
  "testing":["Ran the analog-only, ML, storage, realtime-actuator and ESP32 ADC2/WiFi scenarios; "
   "confirmed assignments matched the expected device and that blocked devices were reported."],
  "outcome":"End-to-end routing working from the browser &mdash; M3 demonstrated and M5 partially in "
   "place (assignments visible on canvas nodes)."},

 {"n":5,"weekday":"Monday","date":"22 June 2026","milestone":"M3/M4 &mdash; Hardening",
  "theme":"Groq token-limit fix, per-device prompt assembly, code-generation endpoint",
  "objectives":["Resolve the HTTP 413 &lsquo;request too large&rsquo; failures on live routing calls.",
   "Replace the decommissioned model and add a code-generation endpoint."],
  "work":["Diagnosed the 413: the entire system prompt (~14.5k tokens &mdash; all 15 device specs, all "
   "capability definitions and all conflict rules) exceeded the Groq free-tier limit, measured at 6,000 "
   "tokens per minute for the routing model (an earlier assumption of 12k was corrected against the live "
   "error: &lsquo;Limit 6000, Requested 10463&rsquo;).",
   "Refactored <font face='Courier'>server.py</font> to parse the prompt once at start-up into "
   "per-device specification blocks (SECTION&nbsp;1), per-device conflict blocks (SECTION&nbsp;3) and the "
   "shared routing rules (SECTION&nbsp;4).",
   "Added <font face='Courier'>build_system_prompt(device_ids)</font>, which rebuilds the prompt per "
   "request using only the blocks for devices on the canvas and drops the redundant capability "
   "dictionary &mdash; a 3-device canvas falls to ~4.1k system tokens (~5.1k per request).",
   "Replaced the decommissioned <font face='Courier'>llama3-70b-8192</font> with "
   "<font face='Courier'>llama-3.1-8b-instant</font> (routing) and "
   "<font face='Courier'>llama-3.3-70b-versatile</font> (code generation), and added "
   "<font face='Courier'>/api/generate-code</font>."],
  "tech":["ROUTING_MODEL = llama-3.1-8b-instant; CODEGEN_MODEL = llama-3.3-70b-versatile.",
   "Helpers: <font face='Courier'>_section_bounds, _parse_device_blocks, _parse_conflict_blocks, "
   "build_system_prompt, device_specs_block</font>."],
  "snippet":["Per-request prompt assembly (concept)",
   "def build_system_prompt(device_ids):\n"
   "    blocks = [DEVICE_SPECS[d] for d in device_ids]      # SECTION 1, only canvas devices\n"
   "    rules  = [CONFLICTS[d]   for d in device_ids if d in CONFLICTS]  # SECTION 3\n"
   "    # SECTION 2 (capability dictionary) dropped — redundant with each block's NOTES\n"
   "    return HEADER + '\\n'.join(blocks + rules) + ROUTING_RULES + FEW_SHOT"],
  "challenges":["The real TPM ceiling (6,000) is tight; a very large canvas (many devices, ESP32 "
   "carrying many tags/conflicts) can still approach it. Logged as a watch item with follow-up options "
   "(trim few-shot, cap device count)."],
  "testing":["Re-ran a 3-device routing call &mdash; succeeded (~5.1k request tokens, under 6k). Verified "
   "<font face='Courier'>/api/generate-code</font> returns code with the 70B model."],
  "outcome":"Live routing and code generation both succeed against Groq; token budget documented "
   "&mdash; M3 hardened and the M4 foundation in place."},

 {"n":6,"weekday":"Tuesday","date":"23 June 2026","milestone":"M5 &mdash; Upload Program",
  "theme":"Program-upload slide-over: Code / Context / Analyse tabs",
  "objectives":["Implement the RFP &lsquo;uploading and task division&rsquo; flow in the browser.",
   "Capture the three layers of context the RFP requires for grounded routing."],
  "work":["Added an &lsquo;Upload Program&rsquo; slide-over panel with three tabs &mdash; Code, Context "
   "and Analyse &mdash; without disturbing the existing canvas interactions.",
   "<b>Code tab</b>: file picker, filename display, monospace editor and a live validation indicator "
   "reporting the number of functions detected.",
   "<b>Context tab</b>: per-device power source (USB / battery / mains), a drag-to-reorder priority "
   "ranking (power, reliability, latency, compute, throughput), a hard-constraints box and a "
   "domain-notes box &mdash; the RFP&rsquo;s user-supplied context layer.",
   "<b>Analyse tab</b>: a read-only summary, an &lsquo;Analyse with AI&rsquo; action, and "
   "loading / success / error states. Success renders a result card per function with a colour-coded "
   "task-type badge across the five RFP bases, the assigned device, capability pills and reasoning."],
  "tech":["Functions: <font face='Courier'>openProgramPanel, switchProgramTab, renderContextTab, "
   "renderPriorityList, analyseProgram, renderAnalyseResults, applyAnalysisToCanvas</font>."],
  "challenges":["Keeping the slide-over from blocking canvas drag/selection while overlapping the right "
   "sidebar.","Preserving partially entered context across tab switches."],
  "testing":["Walked all three tabs: confirmed function count, power rows per device, priority reorder, "
   "and that the Analyse summary reflects the live function/device/constraint counts."],
  "outcome":"The full upload-and-divide flow is in place and maps directly onto the RFP "
   "&lsquo;Uploading and Task Division&rsquo; and &lsquo;Context&rsquo; sections."},

 {"n":7,"weekday":"Wednesday","date":"24 June 2026","milestone":"Guardrails",
  "theme":"Pre-screening and post-validation guardrails for the LLM",
  "objectives":["Catch unsafe or malformed input before the LLM is ever called.",
   "Validate the LLM&rsquo;s output against the real canvas after it responds."],
  "work":["Implemented <font face='Courier'>preScreen()</font>: size guards (20&ndash;20,000 characters, "
   "max 500 lines), function-count bounds (1&ndash;50), a device-presence check, and prompt-injection "
   "detection. On a hit, analysis is blocked and <i>no</i> API call is made.",
   "Implemented <font face='Courier'>validateLLMResponse()</font>: every assigned device is checked "
   "against the real canvas, and task types and capability tags are validated against the known "
   "vocabulary, surfacing hard errors and soft warnings.",
   "Routed all guardrail messages to inline UI states &mdash; no blocking dialogs &mdash; and verified "
   "the injection case is blocked client-side."],
  "tech":["Functions: <font face='Courier'>preScreen(), validateLLMResponse()</font>; inline "
   "error/warning rendering in the Analyse tab."],
  "snippet":["Pre-screen injection patterns &amp; size guards",
   "if (code.length < 20)    err.push('Code too short');\n"
   "if (code.length > 20000) err.push('Code too large');\n"
   "const INJECTION = [/IGNORE\\s+ALL\\s+PREVIOUS/i, /\\[INST\\]/,\n"
   "  /<\\|im_start\\|>/, /SYSTEM\\s*PROMPT\\s*OVERRIDE/i];\n"
   "if (INJECTION.some(p => p.test(code))) err.push('Possible prompt injection');\n"
   "// on any error -> render inline, DO NOT call the API"],
  "challenges":["Avoiding false &lsquo;unknown device&rsquo; errors when the model returns a name or "
   "type instead of an id &mdash; matching widened to id / name / type."],
  "testing":["Pasted code containing &lsquo;IGNORE ALL PREVIOUS INSTRUCTIONS&rsquo; &mdash; analysis "
   "blocked with no network call. Fed a response naming a non-existent device &mdash; flagged as a hard "
   "error. Empty code and zero-function code both rejected inline."],
  "outcome":"Two-layer guardrails operational &mdash; pre-screen before the call and post-validation "
   "after &mdash; exactly as described in the RFP guardrail section."},

 {"n":8,"weekday":"Thursday","date":"25 June 2026","milestone":"M5 &mdash; Coverage",
  "theme":"All 15 devices in the UI; multi-language (.py and .c) support",
  "objectives":["Expose every device from the knowledge base in the frontend palette.",
   "Accept both Python and C/Arduino source files."],
  "work":["Replaced the four generic device types with all 15 canonical devices, keyed by their "
   "knowledge-base id so the backend receives real model names. The palette groups them by family "
   "(Arduino / Espressif / Raspberry Pi / Linux) with spec sublabels and accurate per-device capability "
   "lists (e.g. Arduino Due exposes a DAC; Raspberry Pi exposes no analog input).",
   "Made the program picker accept <font face='Courier'>.py</font> and <font face='Courier'>.c</font>, "
   "with language-aware function detection &mdash; a Python counter (def / async def) and a C counter "
   "that matches real function definitions while excluding control keywords.",
   "Made the validation indicator and the prompt code-fence reflect the detected language."],
  "tech":["Functions: <font face='Courier'>renderDevicePalette(), countPyFunctions(), countCFunctions(), "
   "detectLang()</font>; canonical-id refactor across handleDrop, renderCanvas, selectDevice."],
  "snippet":["C function detection (excludes control keywords)",
   "const KEYWORDS = new Set(['if','for','while','switch','do','else','return']);\n"
   "const re = /(?:^|\\n)[ \\t]*(?:[A-Za-z_][\\w\\*]*[ \\t]+)+\\*?[ \\t]*"
   "([A-Za-z_]\\w*)[ \\t]*\\([^;{}]*\\)[ \\t]*\\{/g;\n"
   "let m, count = 0;\n"
   "while ((m = re.exec(code))) if (!KEYWORDS.has(m[1])) count++;"],
  "challenges":["Writing a C function-definition regex robust enough to ignore control statements and "
   "prototypes while still counting <font face='Courier'>static</font>/pointer-returning functions.",
   "Refactoring to canonical ids without breaking the existing canvas, deploy and auto-assign paths."],
  "testing":["Loaded an Arduino .c file with if/for blocks &mdash; counted 3 real functions (control "
   "blocks excluded). Loaded a .py file with an async def &mdash; counted 3. Pasted code with no "
   "filename &mdash; language correctly inferred from content."],
  "outcome":"Complete device coverage and dual-language support, both verified in the browser &mdash; "
   "closing out M5."},

 {"n":9,"weekday":"Friday","date":"26 June 2026","milestone":"M4 &mdash; Packaging/Deploy",
  "theme":"Desktop packaging (Electron + Python sidecar) and deployment scaffolding",
  "objectives":["Package MeshForge as an installable desktop application.",
   "Lay the deployment-layer groundwork from the RFP."],
  "work":["Set up an Electron wrapper that launches the FastAPI backend as a bundled Python sidecar, "
   "with PyInstaller packaging (<font face='Courier'>server.spec</font>) and "
   "<font face='Courier'>package.json</font> / lockfile.",
   "Planned native flashing integration through ESPHome, arduino-cli and SSH, matching the RFP "
   "deployment layer (OTA for ESP32, USB serial for Arduino, SSH for Linux/Pi).",
   "Wrote <font face='Courier'>BUILD.md</font> with build instructions (Windows build target).",
   "Confirmed the Deploy modal emits a <font face='Courier'>meshforge/v1alpha1</font> cluster-topology "
   "config and copies it to the clipboard."],
  "tech":["electron/, server.spec (PyInstaller), package.json, package-lock.json, BUILD.md."],
  "challenges":["Bundling a Python backend as a sidecar inside an Electron app and handling its "
   "lifecycle.","Cross-platform build constraints &mdash; native flashing toolchains drive a Windows "
   "build target."],
  "testing":["Generated the deploy config for a multi-device canvas and confirmed valid "
   "meshforge/v1alpha1 JSON with per-node capabilities and tasks; clipboard copy verified."],
  "outcome":"An installable desktop-app skeleton with documented build steps and a clear path to the "
   "RFP deployment layer."},

 {"n":10,"weekday":"Saturday","date":"27 June 2026","milestone":"M6/M7 &mdash; Demo &amp; report",
  "theme":"End-to-end proof-of-concept demo, testing, research report, go/no-go",
  "objectives":["Run the full three-device proof-of-concept end to end.",
   "Compile the research report with assumptions, risks and a recommendation."],
  "work":["Demonstrated the complete round trip: place a Raspberry Pi, an ESP32 and an Arduino on the "
   "canvas, upload a program, run Analyse, and watch each function route to the appropriate device with "
   "reasoning, then apply the assignments back onto the canvas.",
   "Re-verified the guardrails (including the injection block), the latency colouring on edges and the "
   "deploy config export.",
   "Compiled the project changelog (<font face='Courier'>MeshForge-Changelog.pdf</font>) and recorded "
   "per-transport latency observations.",
   "Wrote the risk assessment and a go/no-go recommendation against the RFP success criteria."],
  "tech":["Artifacts: MeshForge-Changelog.pdf; verified routing + guardrail + deploy paths."],
  "challenges":["The Groq free-tier token ceiling remains the principal scaling risk for large "
   "canvases.","On-hardware compilation of generated firmware (full M4) is scaffolded but not yet "
   "executed on physical boards &mdash; carried forward."],
  "testing":["Full regression of canvas, YAML auto-assign, Upload Program, guardrails and deploy export "
   "in one session; no console errors observed."],
  "outcome":"A working end-to-end proof of concept with a research report &mdash; recommendation: GO, "
   "with the scope notes captured in section 4."},
]

story += [Paragraph("3.  Daily Development Log", h2)]
story += [Paragraph("Each entry records the day&rsquo;s objectives, the work completed, the technical "
 "detail and files touched, representative code where useful, the challenges met and how they were "
 "resolved, testing performed, and the concrete outcome. Sunday 21 June is excluded as a non-working "
 "day.", body), Spacer(1,6)]

for i, d in enumerate(days):
    story += render_day(d, DAY_COLORS[i])
    if d["n"] == 4:
        snote = Table([[Paragraph("Sunday, 21 June 2026 &mdash; non-working day (excluded from the "
                       "log).", small)]], colWidths=[170*mm])
        snote.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#F4F0FB")),
            ("LEFTPADDING",(0,0),(-1,-1),8),("TOPPADDING",(0,0),(-1,-1),4),
            ("BOTTOMPADDING",(0,0),(-1,-1),4),("BOX",(0,0),(-1,-1),0.4,RULE)]))
        story += [snote, Spacer(1,10)]

# ============================================================ 4. CLOSE-OUT
story += [PageBreak(), Paragraph("4.  Sprint Close-out &mdash; Assumptions, Risks &amp; Recommendation", h2)]
story += [Paragraph("Validated assumptions", label)]
story += [ul([
 "An LLM grounded by a structured hardware knowledge base can divide a real program into "
 "sensor / compute / actuator / network / storage tasks and assign each to a capable device with "
 "defensible reasoning.",
 "Pre-screening plus post-validation guardrails are sufficient to keep an inherently probabilistic "
 "router from assigning work to non-existent or incapable devices.",
 "A single-file canvas frontend over a thin FastAPI backend is enough to demonstrate the full concept "
 "without forking Node-RED."])]
story += [Paragraph("Open risks &amp; carried-forward items", label)]
story += [ul([
 "<b>LLM token ceiling.</b> The Groq free-tier limit (~6,000 TPM) bounds canvas size; per-device "
 "prompt trimming mitigates it today, but large clusters need further trimming or a paid tier.",
 "<b>On-hardware code generation.</b> ESPHome/Arduino/systemd generation is scaffolded; compiling and "
 "flashing on real boards (full M4) is the next milestone.",
 "<b>Node-RED deviation.</b> The PoC uses a custom canvas; a production decision on Node-RED vs. custom "
 "remains open.",
 "<b>Cosmetic.</b> The router sometimes places a capability tag in the task-type field, tripping a "
 "harmless validation warning; routing itself is correct."])]
story += [Paragraph("Recommendation", label)]
story += [Paragraph("<b>GO.</b> The core technical assumptions of the proposal hold: work (not just "
 "messages) can be routed across heterogeneous hardware from an uploaded program, grounded by a real "
 "device knowledge base and protected by guardrails. The proof-of-concept achieves the end-to-end "
 "demonstration the RFP set out to validate, with a clear and bounded set of follow-on items.", body)]

# ============================================================ APPENDIX A
story += [PageBreak(), Paragraph("Appendix A &mdash; System Architecture", h2)]
story += [Paragraph("MeshForge runs as a desktop application: an Electron shell hosts the browser UI and "
 "launches the FastAPI backend as a bundled Python sidecar. The browser never holds an API key &mdash; "
 "all LLM calls go through the backend, which talks to Groq.", body)]
story += codebox(
 "  +-------------------- Electron desktop shell --------------------+\n"
 "  |                                                                |\n"
 "  |   index.html (Tailwind, vanilla JS)        FastAPI (server.py) |\n"
 "  |   - topology canvas + device palette  --->  POST /api/route-tasks\n"
 "  |   - Upload Program (Code/Context/Analyse)   POST /api/generate-code\n"
 "  |   - guardrails (preScreen / validate)       GET  /  (serves UI) |\n"
 "  |          |                                        |            |\n"
 "  |          | fetch (JSON)                           v            |\n"
 "  |          +-------------------------------->  build_system_prompt|\n"
 "  |                                              (per-device blocks)|\n"
 "  |                                                   |            |\n"
 "  |   DATASET/ : system_prompt, few_shot,             v            |\n"
 "  |   capability_limits.csv, conflicts.csv      Groq LLM API       |\n"
 "  +----------------------------------------------------------------+\n"
 "  Deployment targets:  SSH (Linux/Pi) | OTA (ESP32) | USB serial (Arduino)")
story += [Paragraph("Request flow", label)]
story += [ul([
 "<b>Pre-screen (browser).</b> Size, function-count, device-presence and injection checks run before "
 "any network call.",
 "<b>Prompt assembly (backend).</b> <font face='Courier'>build_system_prompt(device_ids)</font> emits "
 "only the spec and conflict blocks for the devices on the canvas, keeping the request under the token "
 "ceiling.",
 "<b>LLM call.</b> Groq returns a strict JSON assignments object (routing) or generated code.",
 "<b>Post-validation (browser).</b> Assigned devices, task types and capability tags are checked "
 "against the real canvas and vocabulary before anything is applied."])]

# ============================================================ APPENDIX B
story += [PageBreak(), Paragraph("Appendix B &mdash; Device Inventory (15 devices)", h2)]
story += [Paragraph("Drawn from SECTION 1 of the system prompt. RT = deterministic real-time timing; "
 "ADC = on-board analog input; WiFi/ML/FS as labelled.", small), Spacer(1,4)]
dev_rows = [
 ["arduino_uno","Arduino","ATmega328P 16MHz","2 KB","Y","-","-","Y","-"],
 ["arduino_nano","Arduino","ATmega328P 16MHz","2 KB","Y","-","-","Y","-"],
 ["arduino_mega","Arduino","ATmega2560 16MHz","8 KB","Y","-","-","Y","-"],
 ["arduino_nano_every","Arduino","ATmega4809 20MHz","6 KB","Y","-","-","Y","-"],
 ["arduino_due","Arduino","Cortex-M3 84MHz","96 KB","Y","-","-","Y","-"],
 ["esp32","Espressif","2x LX6 240MHz","520 KB","Y","Y","Y*","Y","-"],
 ["esp32_s3","Espressif","2x LX7 240MHz","512 KB","Y","Y","Y","Y","-"],
 ["esp32_c3","Espressif","RISC-V 160MHz","400 KB","Y","Y","-","Y","-"],
 ["esp8266","Espressif","LX106 160MHz","80 KB","-","Y","-","Y†","-"],
 ["rpi_4b","Raspberry Pi","4x A72 1.8GHz","8 GB","-","Y","Y","-","Y"],
 ["rpi_5","Raspberry Pi","4x A76 2.4GHz","16 GB","-","Y","Y","-","Y"],
 ["rpi_pico","Raspberry Pi","2x M0+ 133MHz","264 KB","Y","-","-","Y","-"],
 ["rpi_pico_w","Raspberry Pi","2x M0+ 133MHz","264 KB","Y","Y","-","Y","-"],
 ["linux_pc_x86","Linux","x86-64 4GHz","16 GB","-","Y","Y","-","Y"],
 ["linux_pc_arm","Linux","Cortex-A53 1.5GHz","4 GB","-","Y","Y","-","Y"],
]
story += [tbl(["Device id","Family","CPU","RAM","RT","WiFi","ML","ADC","FS"],
   [[Paragraph(c[0],cellc)] + [Paragraph(x,cellb) for x in c[1:]] for c in dev_rows],
   [34*mm,22*mm,34*mm,18*mm,12*mm,14*mm,12*mm,12*mm,12*mm])]
story += [Spacer(1,4), Paragraph("* ESP32 ML is limited (no vector extensions). &nbsp; "
 "&dagger; ESP8266 has a single ADC channel shared with the internal voltage monitor.", small)]

# ============================================================ APPENDIX C
story += [PageBreak(), Paragraph("Appendix C &mdash; Capability Tag Vocabulary (21 tags)", h2)]
story += [Paragraph("The standardised vocabulary the routing engine reasons over. Each tag also carries "
 "a hard limit, typical value, routing weight, latency and power class in "
 "<font face='Courier'>capability_limits.csv</font>.", small), Spacer(1,4)]
cap_rows = [
 ["analog_in","Analog input via ADC","sensor"],
 ["analog_out","True analog output via DAC","actuator"],
 ["pwm","Pulse-width modulation","actuator"],
 ["gpio","Digital read/write pin","sensor/actuator"],
 ["realtime","Microsecond-accurate timing","sensor/actuator"],
 ["wifi","WiFi connectivity","network"],
 ["ble","Bluetooth Low Energy","network"],
 ["bt_classic","Classic Bluetooth","network"],
 ["i2c","I2C bus","sensor/actuator"],
 ["spi","SPI bus","sensor/actuator"],
 ["uart_serial","UART serial link","network"],
 ["ml_inference","On-device ML inference","compute"],
 ["storage","Filesystem / database","storage"],
 ["network_http","HTTP networking","network"],
 ["mqtt","MQTT messaging","network"],
 ["deep_sleep","Low-power deep sleep","compute"],
 ["touch_sensor","Capacitive touch input","sensor"],
 ["can_bus","CAN bus","network"],
 ["ota_update","Over-the-air firmware update","compute"],
 ["hardware_rng","Hardware random numbers","compute"],
 ["crypto_hw","Hardware-accelerated crypto","compute"],
]
story += [tbl(["Capability tag","Description","Primary task type"],
   [[Paragraph(a,cellc),Paragraph(b,cellb),Paragraph(c,cellb)] for a,b,c in cap_rows],
   [40*mm,90*mm,36*mm])]

# ============================================================ APPENDIX D
story += [PageBreak(), Paragraph("Appendix D &mdash; Hardware Conflict Rules", h2)]
story += [Paragraph("Representative entries from <font face='Courier'>hardware_conflicts.csv</font>. "
 "Rules are re-checked by the post-validation guardrail after every routing decision.", small), Spacer(1,4)]
conf_rows = [
 ["C001","esp32","analog_in + wifi","critical","ADC2 unusable while WiFi active; use ADC1 (GPIO32-39)."],
 ["C002","rpi_4b","analog_in","critical","Pi 4 has no ADC; external ADC (ADS1115/MCP3208) required."],
 ["C003","rpi_5","analog_in","critical","Pi 5 has no ADC; external ADC HAT required."],
 ["C004","rpi_4b","realtime","critical","Linux scheduler jitter 100us-10ms; not sub-ms capable."],
 ["C005","rpi_5","realtime","critical","Same as Pi 4; PREEMPT_RT helps but not <500us."],
 ["C006","esp32","ble + wifi","warning","Shared 2.4GHz antenna; throughput drops 30-50%."],
 ["C007","arduino_uno","wifi","critical","No WiFi hardware; use ESP32 for network tasks."],
 ["C008","arduino_nano","wifi","critical","No WiFi hardware; use Nano 33 IoT or ESP32."],
 ["C009","arduino_mega","wifi","critical","No WiFi hardware; add shield or ESP8266 over SPI."],
 ["C010","esp8266","analog_in + wifi","critical","Single ADC shared with Vcc monitor; use ESP32."],
 ["C011","arduino_due","5V on GPIO","critical","3.3V logic, not 5V tolerant; use level shifters."],
]
story += [tbl(["ID","Device","Capabilities","Severity","Description / mitigation"],
   [[Paragraph(a,cellc),Paragraph(b,cellc),Paragraph(c,cellb),Paragraph(d,cellbb),Paragraph(e,cellb)]
    for a,b,c,d,e in conf_rows],
   [12*mm,24*mm,28*mm,18*mm,84*mm])]

# ============================================================ APPENDIX E
story += [PageBreak(), Paragraph("Appendix E &mdash; Backend API Reference", h2)]
story += [Paragraph("Implemented in <font face='Courier'>server.py</font> (FastAPI). All LLM calls use "
 "Groq with <font face='Courier'>response_format=json_object</font> and temperature&nbsp;0.", body)]
story += [Paragraph("POST /api/route-tasks", h3)]
story += [Paragraph("Routes each function/task in the workflow to a device. Model: "
 "<font face='Courier'>llama-3.1-8b-instant</font>. The system prompt is rebuilt per request for only "
 "the devices on the canvas.", body)]
story += codebox(
 "Request  RouteRequest {\n"
 "  devices:  { <id>: { id, type, caps:{...}, connection, ... } },\n"
 "  workflow: \"<program source + deployment context>\"\n}\n\n"
 "Response { assignments:[ {function, device, task_type, needs[],\n"
 "           conflicts_checked[], warnings[], reasoning} ],\n"
 "           pipeline_order:[...], data_flow:[...] }")
story += [Paragraph("POST /api/generate-code", h3)]
story += [Paragraph("Generates deploy-ready code (ESPHome YAML / Arduino .ino / systemd) for the "
 "assignments. Model: <font face='Courier'>llama-3.3-70b-versatile</font>.", body)]
story += [Paragraph("GET /", h3)]
story += [Paragraph("Serves <font face='Courier'>index.html</font> (the single-file frontend).", body)]
story += [Paragraph("Key backend helpers", label)]
story += [ul([
 "<font face='Courier'>_section_bounds / _parse_device_blocks / _parse_conflict_blocks</font> &mdash; "
 "parse the system prompt into reusable blocks at start-up.",
 "<font face='Courier'>build_system_prompt(device_ids)</font> &mdash; assemble a per-request prompt "
 "from only the relevant blocks.",
 "<font face='Courier'>device_specs_block(device_ids)</font> &mdash; render the device specification "
 "section for the user message."])]

# ============================================================ APPENDIX F
story += [PageBreak(), Paragraph("Appendix F &mdash; Project File Inventory", h2)]
file_rows = [
 ["index.html","Single-file frontend: canvas, palette, Upload Program, guardrails."],
 ["server.py","FastAPI backend: routing + code-gen endpoints, prompt assembly."],
 ["requirements.txt","Python dependencies (fastapi, uvicorn, groq)."],
 ["DATASET/meshforge_system_prompt.txt","4-section LLM system prompt (specs, caps, conflicts, rules)."],
 ["DATASET/capability_limits.csv","21 capability tags with limits and routing weights."],
 ["DATASET/hardware_conflicts.csv","Hardware conflict rules with severity and mitigation."],
 ["DATASET/meshforge_dataset.jsonl","61 routing records for evaluation."],
 ["DATASET/meshforge_few_shot.json","5 few-shot routing examples."],
 ["electron/","Electron desktop shell wrapping the UI + Python sidecar."],
 ["server.spec","PyInstaller spec to bundle the backend."],
 ["package.json / package-lock.json","Electron app manifest and lockfile."],
 ["BUILD.md","Desktop build instructions (Windows target)."],
 ["test.c / test 2 .py","Sample programs for the upload flow."],
 ["MeshForge-Changelog.pdf","Project changelog artifact."],
]
story += [tbl(["Path","Purpose"],
   [[Paragraph(a,cellc),Paragraph(b,cellb)] for a,b in file_rows],
   [62*mm,104*mm])]

# ============================================================ APPENDIX G
story += [PageBreak(), Paragraph("Appendix G &mdash; Glossary", h2)]
gloss = [
 "<b>Routing / task division</b> &mdash; assigning each function of an uploaded program to the device "
 "best able to run it, by capability, load and latency.",
 "<b>Task type</b> &mdash; one of sensor, compute, actuator, network, storage (the five RFP bases).",
 "<b>Capability tag</b> &mdash; one of 21 standardised flags describing what a device can physically do.",
 "<b>Conflict rule</b> &mdash; a combination of capabilities that cannot safely coexist on one device "
 "(e.g. ESP32 ADC2 + WiFi), with a severity and mitigation.",
 "<b>Guardrail</b> &mdash; a safety check; pre-screen runs before the LLM, post-validation after.",
 "<b>Few-shot</b> &mdash; worked example decisions included in the prompt to steer the model.",
 "<b>TPM</b> &mdash; tokens per minute; the Groq rate limit that bounds prompt size.",
 "<b>OTA</b> &mdash; over-the-air firmware update (ESP32 deployment path).",
 "<b>Sidecar</b> &mdash; the Python backend process bundled with and launched by the Electron app.",
]
story += [ul(gloss)]
story += [Spacer(1,10), HRFlowable(width="100%", thickness=0.8, color=PURPLE_L, spaceAfter=6),
          Paragraph("End of report &mdash; MeshForge Daily Development Log, 17&ndash;27 June 2026.", small)]

# ============================================================ BUILD
def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5); canvas.setFillColor(MUTE)
    canvas.drawString(20*mm, 12*mm, "MeshForge — Daily Development Log")
    canvas.drawRightString(190*mm, 12*mm, f"Page {doc.page}")
    canvas.setStrokeColor(RULE); canvas.setLineWidth(0.4)
    canvas.line(20*mm, 15*mm, 190*mm, 15*mm)
    canvas.restoreState()

out = "MeshForge_Daily_Development_Log_17-27_Jun_2026.pdf"
doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20*mm, rightMargin=20*mm,
                        topMargin=18*mm, bottomMargin=20*mm,
                        title="MeshForge Daily Development Log (17-27 June 2026)",
                        author="Nikhil K Menon")
doc.build(story, onLaterPages=footer)
print("WROTE", out)
