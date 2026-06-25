import http.client
import json


class ModelHttpClient:
    @staticmethod
    def get_embeddings(text: str = ''):
        payload = {
            "model": "batiai/qwen3-embedding:0.6b",
            "input": text
        }

        conn = http.client.HTTPConnection("localhost", 11435)

        conn.request(
            "POST",
            "/api/embed",
            body=json.dumps(payload),
            headers={
                "Content-Type": "application/json"
            }
        )

        response = conn.getresponse()

        return json.loads(response.read().decode("utf-8"))