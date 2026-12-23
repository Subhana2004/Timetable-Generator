from flask import Flask, jsonify, request

from planner import generate

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.post("/api/generate")
def solve():
    try:
        return jsonify(generate(request.get_json()))
    except (TypeError, ValueError, TimeoutError) as exc:
        return jsonify(error=str(exc)), 422


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
