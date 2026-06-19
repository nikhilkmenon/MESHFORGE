import json
import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Dict, Any
from groq import Groq

app = FastAPI()

# Load API Key
try:
    with open("API KEY", "r") as f:
        # Strip prefixes like "LLM API KEY ="
        content = f.read().strip()
        api_key = content.split("=")[-1].strip()
        os.environ["GROQ_API_KEY"] = api_key
except Exception as e:
    print(f"Warning: Could not load API KEY from file: {e}")

# Load System Prompt and Few-Shot
try:
    with open('DATASET/meshforge_system_prompt.txt') as f:
        SYSTEM_PROMPT = f.read()

    with open('DATASET/meshforge_few_shot.json') as f:
        FEW_SHOT = json.load(f)

    # Build few-shot examples block
    few_shot_text = "\n\nEXAMPLE ROUTING DECISIONS:\n"
    for ex in FEW_SHOT:
        few_shot_text += f"\n# {ex.get('description', '')}\n"
        few_shot_text += f"Task: {json.dumps(ex.get('task', {}))}\n"
        few_shot_text += f"Available devices: {ex.get('devices', [])}\n"
        few_shot_text += f"Correct assignment: {ex.get('correct_assignment', '')}\n"
        if 'blocked' in ex:
            for dev, reason in ex['blocked'].items():
                few_shot_text += f"Blocked {dev}: {reason}\n"
        if 'warnings' in ex:
            for w in ex['warnings']:
                few_shot_text += f"Warning: {w}\n"
        few_shot_text += f"Reasoning: {ex.get('reasoning', '')}\n"

    FULL_SYSTEM = SYSTEM_PROMPT + few_shot_text
except Exception as e:
    print(f"Warning: Could not load DATASET files: {e}")
    FULL_SYSTEM = "You are an intelligent routing assistant for an embedded hardware cluster."

class RouteRequest(BaseModel):
    devices: Dict[str, Any]
    workflow: str

@app.post("/api/route-tasks")
def route_tasks(req: RouteRequest):
    client = Groq()

    # Format the user prompt
    devices_info = []
    for k, d in req.devices.items():
        caps = [cap for cap, enabled in d.get("caps", {}).items() if enabled]
        devices_info.append(f"- {d['id']} ({d['type']}): capabilities={caps}, connection={d['connection']}")
    
    user_prompt = f"""Analyse this workflow and route each task to the best available device.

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
  "pipeline_order": ["function_name"],
  "data_flow": [{{"from": "fn", "to": "fn", "data_type": "string", "transport": "string"}}],
  "context_notes_applied": ["string"]
}}
"""

    try:
        response = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": FULL_SYSTEM
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            model="llama-3.3-70b-versatile",
            temperature=0,
            response_format={"type": "json_object"}
        )
        
        result_content = response.choices[0].message.content
        return json.loads(result_content)
    except Exception as e:
        print("Error calling Groq API:", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
def serve_index():
    with open("index.html", "r") as f:
        return HTMLResponse(content=f.read(), status_code=200)
