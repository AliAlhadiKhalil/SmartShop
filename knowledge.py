"""Role-filtered semantic retrieval with a lexical fallback on service/data failure."""
import math
import os
import re
from functools import lru_cache

import requests


def validate_vector(vector):
    if not isinstance(vector, list) or not vector:
        raise ValueError('Empty or invalid embedding')
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in vector):
        raise ValueError('Embedding must contain finite numbers')
    norm = math.hypot(*vector)
    if not math.isfinite(norm) or norm == 0:
        raise ValueError('Invalid embedding magnitude')
    return norm


@lru_cache(maxsize=512)
def embed(text):
    response = requests.post(
        os.getenv('OLLAMA_URL', 'http://localhost:11434') + '/api/embed',
        json={'model': os.getenv('EMBED_MODEL', 'nomic-embed-text'), 'input': text},
        timeout=15,
    )
    response.raise_for_status()
    embeddings = response.json()['embeddings']
    if not isinstance(embeddings, list) or not embeddings:
        raise ValueError('Missing embedding vector')
    vector = embeddings[0]
    validate_vector(vector)  # Failed responses must never enter the success cache.
    return vector


def rank(text, docs):
    if not docs:
        return [], 'none'
    try:
        query = embed(text)
        query_norm = validate_vector(query)

        def score(document):
            vector = embed(document['body'])
            norm = validate_vector(vector)
            if len(query) != len(vector):
                raise ValueError('Embedding dimension mismatch')
            return sum((a / query_norm) * (b / norm) for a, b in zip(query, vector))

        return sorted(docs, key=score, reverse=True)[:3], 'semantic'
    except (requests.RequestException, KeyError, IndexError, ValueError, TypeError, OverflowError):
        tokens = set(re.findall(r'\w+', text.lower()))
        return sorted(
            docs,
            key=lambda document: len(tokens & set(re.findall(r'\w+', document['body'].lower()))),
            reverse=True,
        )[:3], 'lexical fallback'
