import os
import traceback
from flask import Flask, request, jsonify
from openai import OpenAI

# NOTE: Azure Speech does NOT work well on free cloud servers (requires sound drivers).
# Since your Android App handles the speaking now, we don't need Azure here!
# We just send the text to the phone.

app = Flask(__name__)

# --- KEYS ---
# (Ideally use Environment Variables, but for your project deadline, hardcoding is fine)
GITHUB_TOKEN = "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" 

client = OpenAI(
    base_url="https://models.github.ai/inference",
    api_key=GITHUB_TOKEN,
)

# --- MAP DATA ---
maps_data = {
    "1": {
        "nodes": {
            "Entrance": ["Reception", "Stairs"],
            "Reception": ["Entrance", "Reading Room", "Help Desk"],
            "Stairs": ["Entrance", "2nd Floor"],
            "Reading Room": ["Reception", "Bookshelf A", "Bookshelf B"],
            "Bookshelf A": ["Reading Room"],
            "Bookshelf B": ["Reading Room"],
            "Help Desk": ["Reception"],
            "2nd Floor": ["Stairs"]
        }
    }
}

step_distances = {
    "Entrance-Reception": 10,
    "Reception-Reading Room": 15,
    "Reception-Help Desk": 5,
    "Entrance-Stairs": 20,
    "Stairs-2nd Floor": 25,
    "Reading Room-Bookshelf A": 8,
    "Reading Room-Bookshelf B": 8,
}

# --- HELPERS ---
def find_shortest_path(graph, start, end):
    queue = [[start]]
    visited = set()
    if start == end: return [start]
    while queue:
        path = queue.pop(0)
        node = path[-1]
        if node not in visited:
            neighbors = graph.get(node, [])
            for neighbor in neighbors:
                new_path = list(path)
                new_path.append(neighbor)
                if neighbor == end: return new_path
                queue.append(new_path)
            visited.add(node)
    return None

def calculate_total_steps(path):
    total = 0
    if not path: return 0
    for i in range(len(path) - 1):
        key1 = f"{path[i]}-{path[i+1]}"
        key2 = f"{path[i+1]}-{path[i]}"
        total += step_distances.get(key1) or step_distances.get(key2) or 5
    return total

# --- ROUTE ---
@app.route('/', methods=['GET'])
def home():
    return "EcoPath Brain is Online 🧠"

@app.route('/navigate', methods=['POST'])
def navigate():
    try:
        data = request.json
        user_voice_text = (data.get('command') or data.get('voice_text') or data.get('text') or '').lower()
        current_node = data.get('current_node', 'Entrance')

        print(f"Request: {user_voice_text}")

        # 1. AI Destination
        map_nodes = list(maps_data["1"]["nodes"].keys())
        prompt = f"Map nodes: {', '.join(map_nodes)}. User says: '{user_voice_text}'. Return ONLY the exact node name from the list. If unknown, say UNKNOWN."
        
        gpt_res = client.chat.completions.create(
            messages=[{"role": "system", "content": prompt}],
            model="gpt-4o",
            temperature=0
        )
        destination = gpt_res.choices[0].message.content.strip().replace(".", "")

        if destination == "UNKNOWN" or destination not in map_nodes:
            return jsonify({
                "status": "error", 
                "message": "Location not found",
                "speech": "I couldn't find that location.", 
                "path": []
            })

        # 2. Logic
        path = find_shortest_path(maps_data["1"]["nodes"], current_node, destination)
        total_steps = calculate_total_steps(path)
        
        # 3. Simple Instruction
        instruction = f"Proceed {total_steps} steps to {destination}."

        response = {
            "status": "success",
            "speech": instruction,
            "path": path,
            "destination": destination,
            "steps": total_steps
        }
        return jsonify(response)

    except Exception as e:
        return jsonify({
            "status": "error", 
            "message": str(e),
            "speech": "System error.",
            "path": []
        }), 500

if __name__ == '__main__':
    # Cloud requires PORT env var
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)