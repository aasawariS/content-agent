import datetime
import hashlib
import re
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup
from googleapiclient.discovery import build

from config import (
    ENABLE_REDDIT,
    REDDIT_CLIENT_ID,
    REDDIT_CLIENT_SECRET,
    REDDIT_TARGET,
    REDDIT_USER_AGENT,
    SIGNAL_TARGET_TOTAL,
    STACKOVERFLOW_TARGET,
    YOUTUBE_API_KEY,
    YOUTUBE_TARGET,
)
from memory.mongo_client import raw_signals

PROBLEM_KEYWORDS = (
    "issue",
    "issues",
    "problem",
    "problems",
    "error",
    "errors",
    "failing",
    "failed",
    "failure",
    "broken",
    "stuck",
    "timeout",
    "timeouts",
    "crash",
    "crashes",
    "not working",
    "doesn't work",
    "does not work",
    "troubleshoot",
    "troubleshooting",
    "latency",
    "slow",
    "unable",
    "cannot",
    "can't",
    "warning",
    "bug",
    "buggy",
)

NON_PROBLEM_PATTERNS = (
    "crash course",
    "for beginners",
    "beginner tutorial",
    "what is ",
    "overview",
    "introduction to ",
)


class IngestionAgent:
    def _request_json(self, method, url, **kwargs):
        try:
            response = requests.request(method, url, timeout=20, **kwargs)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.ProxyError as e:
            raise RuntimeError(
                "Network request failed because the current proxy settings are invalid. "
                "Unset HTTP_PROXY/HTTPS_PROXY/ALL_PROXY or point them to a working proxy."
            ) from e
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Network request failed for {url}: {e}") from e

    def _request_text(self, method, url, **kwargs):
        try:
            response = requests.request(method, url, timeout=20, **kwargs)
            response.raise_for_status()
            return response.text
        except requests.exceptions.ProxyError as e:
            raise RuntimeError(
                "Network request failed because the current proxy settings are invalid. "
                "Unset HTTP_PROXY/HTTPS_PROXY/ALL_PROXY or point them to a working proxy."
            ) from e
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Network request failed for {url}: {e}") from e

    def _query_variants(self, product):
        return [
            f"{product} issue",
            f"{product} issues",
            f"{product} error",
            f"{product} errors",
            f"{product} problem",
            f"{product} troubleshooting",
            f"{product} performance",
            f"{product} not working",
            f"{product} failed",
            f"{product} timeout",
            f"{product} production issue",
        ]

    def _normalize_text(self, text):
        return re.sub(r"\s+", " ", (text or "")).strip()

    def _signal_key(self, source, product, url, text):
        base = f"{source}|{product.lower()}|{url or ''}|{text[:300]}"
        return hashlib.sha256(base.encode("utf-8")).hexdigest()

    def _mentions_product(self, text, product):
        text_lower = (text or "").lower()
        product_lower = product.lower()
        return product_lower in text_lower

    def _is_problem_signal(self, text):
        text_lower = (text or "").lower()
        if any(pattern in text_lower for pattern in NON_PROBLEM_PATTERNS):
            strong_problem_terms = ("error", "issue", "problem", "failed", "timeout", "not working", "rbac", "imagepullbackoff", "crashloopbackoff")
            return any(term in text_lower for term in strong_problem_terms)
        return any(keyword in text_lower for keyword in PROBLEM_KEYWORDS)

    def _upsert_signal(self, product, source, text, url=None, query=None, extra=None):
        normalized_text = self._normalize_text(text)
        if not normalized_text:
            return None

        doc = {
            "product": product.lower(),
            "source": source,
            "text": normalized_text,
            "url": url,
            "query": query,
            "mentions_product": self._mentions_product(normalized_text, product),
            "is_problem": self._is_problem_signal(normalized_text),
            "timestamp": datetime.datetime.utcnow(),
        }
        if extra:
            doc.update(extra)

        if source == "youtube" and not doc["is_problem"]:
            return None

        signal_key = self._signal_key(source, product, url, normalized_text)
        doc["signal_key"] = signal_key

        raw_signals.update_one(
            {"signal_key": signal_key},
            {
                "$set": doc,
                "$setOnInsert": {"created_at": datetime.datetime.utcnow()},
            },
            upsert=True,
        )
        return doc

    def _reddit_headers(self):
        return {"User-Agent": REDDIT_USER_AGENT}

    def _reddit_access_token(self):
        if not (REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET):
            return None

        payload = self._request_json(
            "POST",
            "https://www.reddit.com/api/v1/access_token",
            headers=self._reddit_headers(),
            auth=(REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET),
            data={"grant_type": "client_credentials"},
        )
        return payload.get("access_token")

    def reddit(self, product, target=REDDIT_TARGET):
        if not ENABLE_REDDIT:
            return []

        collected = []
        seen_urls = set()
        access_token = self._reddit_access_token()

        for query in self._query_variants(product):
            after = None
            while len(collected) < target:
                params = {
                    "q": query,
                    "limit": min(100, max(25, target - len(collected))),
                    "sort": "relevance",
                    "t": "all",
                    "type": "link",
                    "raw_json": 1,
                }
                if after:
                    params["after"] = after

                if access_token:
                    payload = self._request_json(
                        "GET",
                        "https://oauth.reddit.com/search",
                        headers={
                            **self._reddit_headers(),
                            "Authorization": f"Bearer {access_token}",
                        },
                        params=params,
                    )
                else:
                    payload = self._request_json(
                        "GET",
                        "https://www.reddit.com/search.json",
                        headers=self._reddit_headers(),
                        params=params,
                    )

                data = payload.get("data", {})
                children = data.get("children", [])
                if not children:
                    break

                for child in children:
                    post = child.get("data", {})
                    title = self._normalize_text(post.get("title"))
                    body = self._normalize_text(post.get("selftext"))
                    text = self._normalize_text(" ".join(part for part in (title, body) if part))
                    url = post.get("url_overridden_by_dest") or f"https://www.reddit.com{post.get('permalink', '')}"
                    if not text or url in seen_urls:
                        continue
                    seen_urls.add(url)
                    stored = self._upsert_signal(
                        product,
                        "reddit",
                        text,
                        url=url,
                        query=query,
                        extra={"subreddit": post.get("subreddit")},
                    )
                    if stored:
                        collected.append(stored)
                    if len(collected) >= target:
                        break

                after = data.get("after")
                if not after or len(collected) >= target:
                    break

        return collected

    def stackoverflow(self, product, target=STACKOVERFLOW_TARGET):
        collected = []
        seen_urls = set()

        for query in self._query_variants(product):
            page = 1
            while len(collected) < target:
                payload = self._request_json(
                    "GET",
                    "https://api.stackexchange.com/2.3/search/advanced",
                    params={
                        "q": query,
                        "site": "stackoverflow",
                        "pagesize": min(100, max(25, target - len(collected))),
                        "page": page,
                        "order": "desc",
                        "sort": "relevance",
                        "filter": "default",
                    },
                )
                items = payload.get("items", [])
                if not items:
                    break

                for item in items:
                    url = item.get("link")
                    if not url or url in seen_urls:
                        continue
                    seen_urls.add(url)
                    tags = ", ".join(item.get("tags", []))
                    text = self._normalize_text(
                        " ".join(part for part in (item.get("title"), tags) if part)
                    )
                    stored = self._upsert_signal(
                        product,
                        "stackoverflow",
                        text,
                        url=url,
                        query=query,
                        extra={"tags": item.get("tags", []), "score": item.get("score")},
                    )
                    if stored:
                        collected.append(stored)
                    if len(collected) >= target:
                        break

                if not payload.get("has_more") or len(collected) >= target:
                    break
                page += 1

        return collected

    def _youtube_public_search(self, product, target=YOUTUBE_TARGET):
        collected = []
        seen_urls = set()

        for query in self._query_variants(product):
            html = self._request_text(
                "GET",
                f"https://www.youtube.com/results?search_query={quote_plus(query)}",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            soup = BeautifulSoup(html, "html.parser")
            for anchor in soup.select("a[href^='/watch']"):
                href = anchor.get("href", "")
                title = self._normalize_text(anchor.get("title") or anchor.get_text(" ", strip=True))
                if not href or not title:
                    continue
                url = f"https://www.youtube.com{href.split('&')[0]}"
                if url in seen_urls:
                    continue
                seen_urls.add(url)
                stored = self._upsert_signal(
                    product,
                    "youtube",
                    title,
                    url=url,
                    query=query,
                )
                if stored:
                    collected.append(stored)
                if len(collected) >= target:
                    return collected

            for match in re.finditer(r'"videoId":"(?P<id>[^"]+)".+?"title":\{"runs":\[\{"text":"(?P<title>[^"]+)"\}\]', html):
                video_id = match.group("id")
                title = self._normalize_text(match.group("title"))
                url = f"https://www.youtube.com/watch?v={video_id}"
                if not title or url in seen_urls:
                    continue
                seen_urls.add(url)
                stored = self._upsert_signal(
                    product,
                    "youtube",
                    title,
                    url=url,
                    query=query,
                )
                if stored:
                    collected.append(stored)
                if len(collected) >= target:
                    return collected

        return collected

    def youtube(self, product, target=YOUTUBE_TARGET):
        if not YOUTUBE_API_KEY:
            return self._youtube_public_search(product, target=target)

        collected = []
        seen_urls = set()

        for query in self._query_variants(product):
            page_token = None
            while len(collected) < target:
                response = build("youtube", "v3", developerKey=YOUTUBE_API_KEY).search().list(
                    q=query,
                    part="snippet",
                    maxResults=min(50, max(10, target - len(collected))),
                    pageToken=page_token,
                    type="video",
                ).execute()
                items = response.get("items", [])
                if not items:
                    break

                for item in items:
                    video_id = item.get("id", {}).get("videoId")
                    snippet = item.get("snippet", {})
                    if not video_id:
                        continue
                    url = f"https://www.youtube.com/watch?v={video_id}"
                    if url in seen_urls:
                        continue
                    seen_urls.add(url)
                    text = self._normalize_text(
                        " ".join(
                            part for part in (snippet.get("title"), snippet.get("description")) if part
                        )
                    )
                    stored = self._upsert_signal(
                        product,
                        "youtube",
                        text,
                        url=url,
                        query=query,
                        extra={"channel": snippet.get("channelTitle")},
                    )
                    if stored:
                        collected.append(stored)
                    if len(collected) >= target:
                        break

                page_token = response.get("nextPageToken")
                if not page_token or len(collected) >= target:
                    break

        return collected

    def collect(self, product):
        collected = []
        source_counts = {}

        for source_name, source_fn in (
            ("reddit", self.reddit),
            ("stackoverflow", self.stackoverflow),
            ("youtube", self.youtube),
        ):
            try:
                source_docs = source_fn(product)
                source_counts[source_name] = len(source_docs)
                collected.extend(source_docs)
                print(f"Collected {len(source_docs)} {source_name} signals")
            except Exception as e:
                source_counts[source_name] = 0
                print(f"Skipping {source_name}: {e}")

        print(f"Collected {len(collected)} total signals for {product}")
        if len(collected) < SIGNAL_TARGET_TOTAL:
            print(
                f"Warning: collected fewer than the target of {SIGNAL_TARGET_TOTAL} signals. "
                f"Current source counts: {source_counts}"
            )

        return collected
