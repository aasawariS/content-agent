import hashlib
import math
import re
import requests
import time

from config import VOYAGE_API_KEY, VOYAGE_EMBEDDING_MODEL

EMBEDDINGS_URL = "https://ai.mongodb.com/v1/embeddings"
LOCAL_EMBEDDING_DIMENSIONS = 256


def _tokenize(text):
    return re.findall(r"\w+", text.lower())


def _local_embedding(text):
    vector = [0.0] * LOCAL_EMBEDDING_DIMENSIONS
    tokens = _tokenize(text)
    if not tokens:
        return vector

    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:2], "big") % LOCAL_EMBEDDING_DIMENSIONS
        sign = -1.0 if digest[2] % 2 else 1.0
        weight = 1.0 + (digest[3] / 255.0)
        vector[bucket] += sign * weight

    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def _local_embed_texts(texts):
    return [_local_embedding(text) for text in texts]

def embed_texts(texts, batch_size=5, pause=1, retries=3, backoff_factor=2):
    if not VOYAGE_API_KEY:
        return _local_embed_texts(texts)

    embeddings = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        attempt = 0
        delay = pause

        while attempt <= retries:
            try:
                res = requests.post(
                    EMBEDDINGS_URL,
                    json={
                        "input": batch,
                        "model": VOYAGE_EMBEDDING_MODEL
                    },
                    headers={"api-key": VOYAGE_API_KEY},
                    timeout=30,
                )
                res.raise_for_status()
                batch_embeddings = [item["embedding"] for item in res.json()["data"]]
                embeddings.extend(batch_embeddings)
                time.sleep(pause)
                break
            except requests.exceptions.HTTPError as e:
                if res.status_code in (429, 502, 503):  # rate limit or server errors
                    print(f"Request failed ({res.status_code}). Retrying in {delay}s...")
                    time.sleep(delay)
                    delay *= backoff_factor
                    attempt += 1
                elif res.status_code == 401:
                    return _local_embed_texts(texts)
                else:
                    raise e
            except Exception as e:
                return _local_embed_texts(texts)
        else:
            return _local_embed_texts(texts)

    return embeddings
