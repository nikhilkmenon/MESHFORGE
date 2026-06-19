"""
"""
import json

# Load all three dataset components
with open('/home/claude/meshforge_system_prompt.txt') as f:
    SYSTEM_PROMPT = f.read()

with open('/home/claude/meshforge_few_shot.json') as f:
    FEW_SHOT = json.load(f)

# Build few-shot examples block
few_shot_text = "\n\nEXAMPLE ROUTING DECISIONS:\n"
for ex in FEW_SHOT:
    few_shot_text += f"\n# {ex['description']}\n"
    few_shot_text += f"Task: {json.dumps(ex['task'])}\n"
    few_shot_text += f"Available devices: {ex['devices']}\n"
    few_shot_text += f"Correct assignment: {ex['correct_assignment']}\n"
    if 'blocked' in ex:
        for dev, reason in ex['blocked'].items():
            few_shot_text += f"Blocked {dev}: {reason}\n"
    if 'warnings' in ex:
        for w in ex['warnings']:
            few_shot_text += f"Warning: {w}\n"
    few_shot_text += f"Reasoning: {ex['reasoning']}\n"

FULL_SYSTEM = SYSTEM_PROMPT + few_shot_text

# Example: how you call the API
example_call = {
    "model": "llama-3.1-8b-instant",
    "max_tokens": 4096,
    "system": FULL_SYSTEM,
    "messages": [
        {
            "role": "user",
            "content": """Analyse this Python program and route each function to the best available device.

AVAILABLE DEVICES:
- arduino_uno (power: USB, location: near plant bed)
- esp32 (power: battery, location: garden sensor node)  
- rpi_4b (power: mains, location: control box)

CONSTRAINTS:
- read_temperature must run on arduino_uno (wired to pin A0)
- esp32 battery must last 7 days

DOMAIN NOTES:
- Soil sensor needs +12 calibration offset on raw ADC value
- Valve must not stay open longer than 30 seconds

PROGRAM:
def read_temperature(pin):
    return analogRead(pin)

def predict_watering(temp, moisture):
    return model.predict([temp, moisture])[0]

def open_valve(duration_ms):
    digitalWrite(5, HIGH)
    delay(duration_ms)
    digitalWrite(5, LOW)

def log_reading(temp, moisture, watered):
    db.execute("INSERT INTO logs VALUES (?,?,?)", (temp, moisture, watered))

def send_alert(message):
    mqtt.publish("alerts/greenhouse", message)

Respond in JSON with this structure:
{
  "assignments": [
    {
      "function": "string",
      "device": "string", 
      "task_type": "sensor|compute|actuator|storage|network",
      "needs": ["capability_tag"],
      "conflicts_checked": ["conflict_id"],
      "warnings": ["string"],
      "blocked_devices": {"device_id": "reason"},
      "reasoning": "string"
    }
  ],
  "pipeline_order": ["function_name"],
  "data_flow": [{"from": "fn", "to": "fn", "data_type": "string", "transport": "mqtt|serial|i2c"}],
  "context_notes_applied": ["string"]
}"""
        }
    ]
}

print("=" * 60)
print("SYSTEM PROMPT SIZE:")
print(f"  {len(FULL_SYSTEM):,} characters")
print(f"  ~{len(FULL_SYSTEM)//4:,} tokens (estimated)")
print()
print("EXAMPLE API CALL STRUCTURE:")
print(json.dumps({k: v if k != 'system' else f"[{len(FULL_SYSTEM)} chars]" 
                  for k, v in example_call.items()}, indent=2))
print()
print("The system prompt contains:")
print("  - 15 device specifications (full datasheet values)")
print("  - 21 capability tag definitions with routing weights")
print("  - 25 hardware conflict rules with mitigations")
print("  - 10 routing decision rules")
print("  - 5 few-shot examples with correct assignments")
