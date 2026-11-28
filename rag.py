from pathlib import Path
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DOCS=Path(__file__).parent/"documents"

def load_chunks():
    chunks=[]
    for file in sorted(DOCS.glob("*.md")):
        raw=file.read_text(encoding="utf-8")
        sections=re.split(r"(?m)(?=^#{1,3} )",raw)
        for index,section in enumerate(sections):
            if not section.strip(): continue
            lines=section.strip().splitlines()
            heading=lines[0].lstrip("# ").strip() if lines[0].startswith("#") else "Overview"
            chunks.append({"source":file.name,"section":heading,"text":section.strip()})
    return chunks

def retrieve(query,k=5):
    chunks=load_chunks()
    if not chunks: return []
    corpus=[c["text"] for c in chunks]+[query]
    vectorizer=TfidfVectorizer(stop_words="english",ngram_range=(1,2),sublinear_tf=True)
    matrix=vectorizer.fit_transform(corpus)
    scores=cosine_similarity(matrix[-1],matrix[:-1]).ravel()
    ranked=scores.argsort()[::-1][:k]
    return [{**chunks[i],"score":float(scores[i])} for i in ranked if scores[i]>0.015]
