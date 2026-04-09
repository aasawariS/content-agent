from memory.mongo_client import raw_signals
from models.embeddings import embed_texts
from config import PROBLEM_SIGNAL_LIMIT, VECTOR_INDEX_NAME


def _dot_product(a, b):
    return sum(x * y for x, y in zip(a, b))


def _vector_search_fallback(query_emb, k, filters=None):
    mongo_filter = dict(filters or {})
    mongo_filter["vector"] = {"$exists": True}

    scored = []
    for doc in raw_signals.find(mongo_filter):
        vector = doc.get("vector") or []
        if not vector:
            continue
        doc["score"] = _dot_product(query_emb, vector)
        scored.append(doc)
    scored.sort(key=lambda doc: doc.get("score", float("-inf")), reverse=True)
    return scored[:k]


def ingest_vectors(product=None, batch_size=25):
    mongo_filter = {"vector": {"$exists": False}}
    if product:
        mongo_filter["product"] = product.lower()

    pending_docs = list(raw_signals.find(mongo_filter, {"_id": 1, "text": 1}).limit(5000))
    for start in range(0, len(pending_docs), batch_size):
        batch_docs = pending_docs[start:start + batch_size]
        embeddings = embed_texts([doc["text"] for doc in batch_docs])
        for doc, emb in zip(batch_docs, embeddings):
            raw_signals.update_one({"_id": doc["_id"]}, {"$set": {"vector": emb}})


def semantic_search(query, k=5, filters=None):
    query_emb = embed_texts([query])[0]
    vector_search = {
        "queryVector": query_emb,
        "path": "vector",
        "numCandidates": max(k * 5, 50),
        "limit": k,
        "index": VECTOR_INDEX_NAME,
    }
    if filters:
        vector_search["filter"] = filters

    pipeline = [{"$vectorSearch": vector_search}]
    try:
        return list(raw_signals.aggregate(pipeline))
    except Exception:
        return _vector_search_fallback(query_emb, k, filters=filters)


def get_problem_signals(product, limit=PROBLEM_SIGNAL_LIMIT):
    product_filter = {
        "product": product.lower(),
        "mentions_product": True,
        "vector": {"$exists": True},
    }

    query = f"{product} problem issue error failure crash not working troubleshooting debugging"
    candidates = semantic_search(query, k=limit * 2, filters=product_filter)

    filtered = []
    seen_keys = set()
    for doc in candidates:
        if not doc.get("is_problem"):
            continue
        signal_key = doc.get("signal_key") or str(doc.get("_id"))
        if signal_key in seen_keys:
            continue
        seen_keys.add(signal_key)
        filtered.append(doc)
        if len(filtered) >= limit:
            return filtered

    if len(filtered) < limit:
        for doc in raw_signals.find(
            {
                "product": product.lower(),
                "mentions_product": True,
                "is_problem": True,
            }
        ).sort("timestamp", -1).limit(limit * 2):
            signal_key = doc.get("signal_key") or str(doc.get("_id"))
            if signal_key in seen_keys:
                continue
            seen_keys.add(signal_key)
            filtered.append(doc)
            if len(filtered) >= limit:
                break

    return filtered
