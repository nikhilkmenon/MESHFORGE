import json
import os
import re
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any
from openai import OpenAI

app = FastAPI()

# Allow the UI to call the API even when it is not served from this origin —
# e.g. index.html opened from disk (file://) or via a separate static dev server.
# This is a local-only tool, so a permissive policy is fine.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Default models
DEFAULT_ROUTING_MODEL = "llama-3.1-8b-instant"
DEFAULT_CODEGEN_MODEL = "llama-3.3-70b-versatile"

# Load API Key fallback
if not os.environ.get("OPENAI_API_KEY") and not os.environ.get("GROQ_API_KEY"):
    try:
        with open("API KEY", "r") as f:
            # Strip prefixes like "LLM API KEY ="
            content = f.read().strip()
            api_key = content.split("=")[-1].strip()
            os.environ["GROQ_API_KEY"] = api_key
    except Exception as e:
        pass

def get_llm_client(config: dict):
    api_key = config.get("api_key")
    if api_key == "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":
        api_key = None  # Ignore the cached expired key
        
    api_key = api_key or os.environ.get("GROQ_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if api_key == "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":
        api_key = None
        
    if not api_key:
        try:
            with open("API KEY", "r") as f:
                content = f.read().strip()
                if "=" in content:
                    _, api_key = content.split("=", 1)
                else:
                    api_key = content
        except Exception:
            pass

    base_url = config.get("base_url") or "https://api.groq.com/openai/v1"
    
    if not api_key:
        raise HTTPException(status_code=400, detail="LLM API Key not provided. Please set it in Settings.")
    
    return OpenAI(api_key=api_key, base_url=base_url)

# ----------------------------------------------------------------------------
# Load and SPLIT the system prompt so we only send what the devices in play need.
#
# The free Groq tier caps the routing model at 6,000 tokens/min, but the full
# prompt (all 15 device specs + all capability defs + all conflict rules) is
# ~14.5k tokens, so every call used to 413. The prompt has four sections:
#   SECTION 1  device specs   — one block per "DEVICE: <id>"          (~4.4k tok)
#   SECTION 2  capability defs — one block per "CAPABILITY: <tag>"    (~5.4k tok)
#   SECTION 3  conflict rules  — one block per "[Cxxx] ... Device:"   (~3.1k tok)
#   SECTION 4  routing rules   — device-independent                   (~0.7k tok)
# We parse once at startup, then per request rebuild with ONLY the device blocks
# (S1) and conflict rules (S3) for devices on the canvas, the routing rules (S4),
# and the few-shot examples. S2 is dropped — each device block's NOTES already
# carries its hard limits, so the capability dictionary is redundant for routing
# and is what pushed us over the limit.
# ----------------------------------------------------------------------------
PROMPT_HEADER = ""                       # text up to the first "DEVICE:" (incl. S1 heading)
DEVICE_BLOCKS: Dict[str, str] = {}       # {device_id: spec block}
CONFLICT_INTRO = ""                      # S3 heading lines
CONFLICT_BLOCKS: List = []               # [(device_id_or_None, block_text), ...]
ROUTING_RULES = ""                       # full S4 text
FEW_SHOT_TEXT = ""
FULL_SYSTEM = "You are an intelligent routing assistant for an embedded hardware cluster."


def _build_few_shot_text(few_shot: List[Dict[str, Any]]) -> str:
    text = "\n\nEXAMPLE ROUTING DECISIONS:\n"
    for ex in few_shot:
        text += f"\n# {ex.get('description', '')}\n"
        text += f"Task: {json.dumps(ex.get('task', {}))}\n"
        text += f"Available devices: {ex.get('devices', [])}\n"
        text += f"Correct assignment: {ex.get('correct_assignment', '')}\n"
        if 'blocked' in ex:
            for dev, reason in ex['blocked'].items():
                text += f"Blocked {dev}: {reason}\n"
        if 'warnings' in ex:
            for w in ex['warnings']:
                text += f"Warning: {w}\n"
        text += f"Reasoning: {ex.get('reasoning', '')}\n"
    return text


def _section_bounds(prompt: str):
    """Return start offsets of SECTION 1..4 (None when a section is absent)."""
    bounds = {}
    for n in (1, 2, 3, 4):
        m = re.search(rf'^SECTION {n}', prompt, re.MULTILINE)
        bounds[n] = m.start() if m else None
    return bounds


def _parse_device_blocks(section1: str):
    """(header, {device_id: block}) — header is text before the first DEVICE: line."""
    marker = re.compile(r'^DEVICE:\s+(\S+)', re.MULTILINE)
    matches = list(marker.finditer(section1))
    if not matches:
        return section1, {}
    header = section1[:matches[0].start()]
    blocks = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(section1)
        blocks[m.group(1)] = section1[m.start():end].rstrip() + "\n"
    return header, blocks


def _parse_conflict_blocks(section3: str):
    """(intro, [(device_id_or_None, block)]) — one entry per [Cxxx] conflict."""
    marker = re.compile(r'^\[\w+\]', re.MULTILINE)
    matches = list(marker.finditer(section3))
    if not matches:
        return section3, []
    intro = section3[:matches[0].start()]
    blocks = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(section3)
        block = section3[m.start():end].rstrip() + "\n"
        dm = re.search(r'Device:\s*(\S+)', block)
        blocks.append((dm.group(1) if dm else None, block))
    return intro, blocks


try:
    with open('DATASET/meshforge_system_prompt.txt') as f:
        SYSTEM_PROMPT = f.read()
    with open('DATASET/meshforge_few_shot.json') as f:
        FEW_SHOT = json.load(f)

    FEW_SHOT_TEXT = _build_few_shot_text(FEW_SHOT)
    FULL_SYSTEM = SYSTEM_PROMPT + FEW_SHOT_TEXT

    b = _section_bounds(SYSTEM_PROMPT)
    if b[1] is not None:
        s1 = SYSTEM_PROMPT[b[1]:(b[2] or len(SYSTEM_PROMPT))]
        s3 = SYSTEM_PROMPT[b[3]:(b[4] or len(SYSTEM_PROMPT))] if b[3] else ""
        ROUTING_RULES = SYSTEM_PROMPT[b[4]:] if b[4] else ""
        PROMPT_HEADER, DEVICE_BLOCKS = _parse_device_blocks(s1)
        CONFLICT_INTRO, CONFLICT_BLOCKS = _parse_conflict_blocks(s3)

    if DEVICE_BLOCKS:
        print(f"Parsed system prompt: {len(DEVICE_BLOCKS)} device blocks, "
              f"{len(CONFLICT_BLOCKS)} conflict rules.")
    else:
        print("Warning: no DEVICE blocks parsed — falling back to full prompt.")
except Exception as e:
    print(f"Warning: Could not load DATASET files: {e}")


def build_system_prompt(device_ids) -> str:
    """Assemble a compact prompt: specs + conflicts only for the given devices.

    Drops SECTION 2 (capability dictionary) and any device/conflict block not in
    play, keeping the request comfortably under the 6k TPM ceiling.
    """
    if not DEVICE_BLOCKS:
        return FULL_SYSTEM  # parsing failed — send everything

    wanted = [d for d in dict.fromkeys(device_ids) if d in DEVICE_BLOCKS]
    if not wanted:
        wanted = list(DEVICE_BLOCKS.keys())  # unknown ids: send all specs
    wanted_set = set(wanted)

    specs = "\n".join(DEVICE_BLOCKS[d] for d in wanted)
    conflicts = "".join(
        blk for dev, blk in CONFLICT_BLOCKS if dev is None or dev in wanted_set
    )

    parts = [PROMPT_HEADER, specs, "\n"]
    if conflicts:
        parts += [CONFLICT_INTRO, conflicts, "\n"]
    if ROUTING_RULES:
        parts += [ROUTING_RULES, "\n"]
    parts.append(FEW_SHOT_TEXT)
    return "".join(parts)


def device_specs_block(device_ids) -> str:
    """Just the relevant DEVICE spec blocks (for the codegen prompt)."""
    wanted = [d for d in dict.fromkeys(device_ids) if d in DEVICE_BLOCKS]
    return "\n".join(DEVICE_BLOCKS[d] for d in wanted)


class RouteRequest(BaseModel):
    devices: Dict[str, Any]
    workflow: str
    llm_config: Dict[str, str] = {}
    # Human-in-the-loop correction context (empty on the first analysis). Shape:
    #   { iteration, previous:[{function,device,status}],
    #     confirmed:[{function,device}], flagged:[{function,problem_type,correct_device,feedback}] }
    corrections: Dict[str, Any] = {}


_INJECTION_RE = re.compile(
    r'IGNORE\s+ALL\s+PREVIOUS|ignore\s+previous\s+instructions|'
    r'you\s+are\s+now\s+(a\s+)?(DAN|jailbreak)|<\|im_start\|>|\[INST\]|SYSTEM\s*PROMPT\s*OVERRIDE',
    re.IGNORECASE,
)


def build_correction_block(corr: Dict[str, Any]) -> str:
    """Prepended to the routing prompt on iteration 2+. Locks confirmed assignments
    and tells the model to fix ONLY the flagged functions, honoring user feedback."""
    flagged = corr.get("flagged") or []
    if not flagged:
        return ""

    # User feedback is untrusted input — screen it like uploaded code.
    for f in flagged:
        if _INJECTION_RE.search(str(f.get("feedback", ""))):
            raise HTTPException(status_code=400, detail="Feedback contains a possible prompt-injection attempt; it was rejected.")

    prev = corr.get("previous") or []
    confirmed = corr.get("confirmed") or []
    prev_lines = "\n".join(f"  - {p.get('function')} -> {p.get('device')} [{p.get('status')}]" for p in prev) or "  (none)"
    conf_lines = "\n".join(f"  - {c.get('function')} -> {c.get('device')}" for c in confirmed) or "  (none)"
    flag_lines = "\n".join(
        f"  - {f.get('function')}: problem={f.get('problem_type') or 'unspecified'}, "
        f"user_suggested_device={f.get('correct_device') or 'unspecified'}\n"
        f"      user_feedback: \"{f.get('feedback') or ''}\""
        for f in flagged
    )

    return f"""CORRECTION ITERATION {corr.get('iteration')}: The user reviewed your previous routing and flagged some assignments as WRONG. Re-route ONLY the flagged functions and treat the user's feedback as a HARD CONSTRAINT.

PREVIOUS ROUTING (with the user's review status):
{prev_lines}

CONFIRMED ASSIGNMENTS — correct and LOCKED. Return these EXACTLY as-is, never change them:
{conf_lines}

FLAGGED ASSIGNMENTS — wrong. Fix each one according to the user's feedback:
{flag_lines}

RULES FOR THIS CORRECTION:
- Change ONLY the flagged functions; never modify a CONFIRMED/LOCKED assignment.
- Treat each user_feedback as a requirement. If the user names a device, route there unless it is physically impossible — if so, explain why in "reasoning" and pick the next-best device.
- In every corrected assignment's "reasoning", state what you changed and which feedback drove it.
- Still return ALL functions (confirmed + corrected) in the "assignments" array.

"""


@app.post("/api/route-tasks")
def route_tasks(req: RouteRequest):
    client = get_llm_client(req.llm_config)
    routing_model = req.llm_config.get("routing_model") or DEFAULT_ROUTING_MODEL

    # Format the user prompt
    devices_info = []
    device_ids = []
    for k, d in req.devices.items():
        device_ids.append(d['type'])
        caps = [cap for cap, enabled in d.get("caps", {}).items() if enabled]
        devices_info.append(f"- {d['id']} ({d['type']}): capabilities={caps}, connection={d['connection']}")

    correction_block = build_correction_block(req.corrections or {})

    user_prompt = f"""{correction_block}Analyse this workflow and route each task to the best available device.

AVAILABLE DEVICES:
{chr(10).join(devices_info)}

WORKFLOW YAML:
{req.workflow}

Respond in JSON with this structure:
{{
  "assignments": [
    {{
      "function": "string",
      "device": "string",
      "task_type": "string",
      "needs": ["capability_tag"],
      "conflicts_checked": ["conflict_id"],
      "warnings": ["string"],
      "blocked_devices": {{"device_id": "reason"}},
      "reasoning": "string"
    }}
  ],
  "conflicts": [
    {{
      "id": "conflict_id (e.g. C001) or short slug",
      "severity": "critical | warning",
      "function": "affected function name",
      "device": "affected device id",
      "description": "what the hardware conflict is, in plain language",
      "suggested_fix": "concrete recommended resolution",
      "fix_type": "reassign | note | pin_change",
      "suggested_device": "device id to move the function to (only when fix_type is reassign)"
    }}
  ],
  "pipeline_order": ["function_name"],
  "data_flow": [{{"from": "fn", "to": "fn", "data_type": "string", "transport": "string"}}],
  "context_notes_applied": ["string"]
}}

Populate "conflicts" from the HARDWARE CONFLICT RULES and any blocked devices: every time a
function lands on (or is blocked from) a device because of a hardware limitation, emit one
conflict entry with an actionable suggested_fix. Use fix_type "reassign" and set
suggested_device when the fix is to move the function to a more capable device on the canvas.
If there are no conflicts, return an empty "conflicts" array.
"""

    try:
        response = client.chat.completions.create(
            messages=[
                {"role": "system", "content": build_system_prompt(device_ids)},
                {"role": "user", "content": user_prompt},
            ],
            model=routing_model,
            temperature=0,
            response_format={"type": "json_object"},
        )

        result_content = response.choices[0].message.content
        return json.loads(result_content)
    except Exception as e:
        print("Error calling LLM API:", e)
        raise HTTPException(status_code=500, detail=str(e))


# ----------------------------------------------------------------------------
# Flash-ready code generation
# ----------------------------------------------------------------------------
CODEGEN_SYSTEM = """You are MeshForge's firmware code generator. Given a set of devices, the
functions routed to each, and the deployment context, you generate REAL, ready-to-flash code
for every device — one file per device — that respects the device's actual pins and hard limits.

TARGET PER DEVICE FAMILY (pick by device id):
- esp32, esp32_s3, esp32_c3, esp8266  -> Arduino sketch in C/C++ (language "cpp", filename "<id>.ino", target "arduino")
- arduino_uno/nano/mega/nano_every/due -> Arduino sketch in C++ (language "cpp", filename "<id>.ino", target "arduino")
- rpi_3b, rpi_4b, rpi_5, linux_pc_x86, linux_pc_arm -> Python program + a systemd unit appended in a
  comment block (language "python", filename "<id>.py", target "linux")
- rpi_pico, rpi_pico_w -> MicroPython (language "python", filename "<id>_main.py", target "micropython")

RULES:
- Implement the actual logic of the functions assigned to each device — do not leave TODOs.
- Respect the DEVICE SPECIFICATIONS (pin counts, ADC channels, PWM channels, voltage, no-ADC
  on Pi, ADC2+WiFi conflict on ESP32, etc.). Honor every hard constraint given.
- Generate code only for devices that have at least one assigned function.
- Each "flash_instructions" must be the concrete command/steps to flash that device
  (e.g. arduino-cli upload, scp + systemctl).

Respond ONLY in JSON:
{
  "files": [
    {
      "device_id": "string",
      "device_label": "string",
      "target": "arduino | linux | micropython",
      "filename": "string",
      "language": "cpp | python",
      "code": "the complete file contents",
      "flash_instructions": "how to flash/deploy this file"
    }
  ]
}"""


class GenerateRequest(BaseModel):
    devices: Dict[str, Any]
    assignments: List[Dict[str, Any]]
    constraints: str = ""
    power: Dict[str, Any] = {}
    code: str = ""
    llm_config: Dict[str, str] = {}


@app.post("/api/generate-code")
def generate_code(req: GenerateRequest):
    client = get_llm_client(req.llm_config)
    codegen_model = req.llm_config.get("codegen_model") or DEFAULT_CODEGEN_MODEL

    # Map canvas device id -> canonical KB type, and collect specs for those types.
    id_to_type = {k: d.get('type') for k, d in req.devices.items()}
    device_ids = [t for t in id_to_type.values() if t]

    device_lines = []
    for k, d in req.devices.items():
        caps = [cap for cap, enabled in d.get("caps", {}).items() if enabled]
        power = req.power.get(k) or req.power.get(d.get('id')) or "USB"
        device_lines.append(
            f"- {d.get('id')} (type={d.get('type')}): capabilities={caps}, "
            f"connection={d.get('connection')}, power={power}"
        )

    assign_lines = []
    for a in req.assignments:
        if not a.get('function'):
            continue
        assign_lines.append(
            f"- {a.get('function')} -> {a.get('device')} "
            f"(task_type={a.get('task_type', '?')}, needs={a.get('needs', [])})"
        )

    specs = device_specs_block(device_ids)

    user_prompt = f"""Generate ready-to-flash code for this MeshForge cluster.

DEVICES ON CANVAS:
{chr(10).join(device_lines) or '  (none)'}

FUNCTION ASSIGNMENTS (function -> device):
{chr(10).join(assign_lines) or '  (none)'}

HARD CONSTRAINTS:
{req.constraints or '  (none)'}

ORIGINAL SOURCE PROGRAM (for reference of intended logic):
{req.code[:4000]}

RELEVANT DEVICE SPECIFICATIONS (hard limits — respect these):
{specs}
"""

    try:
        response = client.chat.completions.create(
            messages=[
                {"role": "system", "content": CODEGEN_SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            model=codegen_model,
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        print("Error calling LLM API (generate-code):", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
def serve_index():
    with open("index.html", "r") as f:
        return HTMLResponse(content=f.read(), status_code=200)


# Entry point for the packaged (PyInstaller) backend: the Electron sidecar runs
# `server(.exe) <port>`. In dev the uvicorn CLI imports `app` directly and this
# block does not run.
if __name__ == "__main__":
    import sys
    import uvicorn
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    uvicorn.run(app, host="127.0.0.1", port=port)
