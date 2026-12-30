"""Stand-in model provider for local testing: no API key, deterministic, and not intelligent.

Matching is by shared words, so ask questions using words that appear in the document.
"""
import json
import math
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zlib import crc32

DIMENSIONS = 256


def words(text):
    return set(re.findall(r"[a-z0-9]{3,}", text.lower()))


def embed(text):
    vector = [0.0] * DIMENSIONS
    for word in words(text):
        vector[crc32(word.encode()) % DIMENSIONS] += 1.0
    norm = math.sqrt(sum(value * value for value in vector))
    return [value / norm for value in vector] if norm else [1.0] + vector[1:]


def overlap(query, document):
    wanted = words(query)
    return len(wanted & words(document)) / (len(wanted) or 1)


def chat(messages):
    system, user = messages[0]["content"], messages[-1]["content"]
    question, _, context = user.partition("\n\nContext:\n")
    if "Reply only JSON" in system:
        return json.dumps({"relevant": overlap(question.removeprefix("Question:"), context) > 0})
    if "Rewrite a retrieval query" in system:
        return user
    return f"[fake model] Best matching text: {context.split(chr(10) * 2)[0]}" if context.strip() else "[fake model] No matching document text."


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "embeddings" in self.path:
            inputs = body["input"] if isinstance(body["input"], list) else [body["input"]]
            result = {"object": "list", "model": body["model"], "data": [{"object": "embedding", "index": i, "embedding": embed(text)} for i, text in enumerate(inputs)], "usage": {"prompt_tokens": 1, "total_tokens": 1}}
        elif "rerank" in self.path:
            scores = [{"index": i, "relevance_score": overlap(body["query"], text)} for i, text in enumerate(body["documents"])]
            result = {"id": "fake", "results": sorted(scores, key=lambda item: -item["relevance_score"]), "meta": {}}
        else:
            result = {"id": "fake", "object": "chat.completion", "created": 0, "model": body["model"], "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": chat(body["messages"])}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        payload = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
