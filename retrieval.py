"""Tiny dependency-free retrieval: chunk the markdown KB and rank with BM25.
Good enough for a ~15 KB demo KB. For production swap in multilingual embeddings + a vector DB
(pgvector / Qdrant) and keep the same Chunk / search() interface."""
import math
import pathlib
import re
from collections import Counter
from dataclasses import dataclass

STOP = set("""the a an of to in is are for and or on with at by from as it this that be your you i me my we our can
do does how what which when if not no yes please there their will would should may also any all""".split())


def tok(text: str):
    out = []
    for t in re.findall(r"[a-z0-9]+|[\u0900-\u097f]+", text.lower()):
        if t in STOP or len(t) < 2:
            continue
        if len(t) > 3 and t.endswith("s"):  # very light stemming: accounts -> account
            t = t[:-1]
        out.append(t)
    return out


@dataclass
class Chunk:
    id: str
    title: str
    source: str
    url: str
    text: str


def _front_matter(raw: str):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        return {}, raw
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(2)


def load_kb(kb_dir):
    chunks = []
    for path in sorted(pathlib.Path(kb_dir).glob("*.md")):
        if path.name.startswith(("00_", "12_")):  # readme + empty FAQ template are not customer facts
            continue
        meta, body = _front_matter(path.read_text(encoding="utf-8"))
        src = meta.get("source", path.name)
        url_m = re.search(r"https?://\S+", src)
        url = url_m.group(0).rstrip(";,)") if url_m else ""
        file_title = path.stem[3:].replace("_", " ").title()
        # split on headings; keep heading with its text
        sections, cur, head = [], [], file_title
        for line in body.splitlines():
            if line.startswith("#"):
                if cur:
                    sections.append((head, "\n".join(cur).strip()))
                head, cur = line.lstrip("# ").strip() or head, []
            else:
                cur.append(line)
        if cur:
            sections.append((head, "\n".join(cur).strip()))
        n = 0
        for head, text in sections:
            if not text:
                continue
            # further split long sections on blank lines / ~900 chars
            parts, buf = [], ""
            for line in text.splitlines():
                if len(buf) + len(line) > 900 and buf:
                    parts.append(buf)
                    buf = ""
                buf += line + "\n"
            if buf.strip():
                parts.append(buf)
            for p in parts:
                n += 1
                chunks.append(Chunk(f"{path.stem[:2]}-{n}", f"{file_title} - {head}", src, url,
                                    f"[{file_title} / {head}]\n{p.strip()}"))
    return chunks


class BM25:
    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.docs = [Counter(tok(c.text)) for c in chunks]
        self.len = [sum(d.values()) for d in self.docs]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 1
        df = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query, k=4, min_score=0.5):
        q = tok(query)
        scored = []
        for i, d in enumerate(self.docs):
            s = 0.0
            for t in q:
                if t in d:
                    f = d[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            if s >= min_score:
                scored.append((s, self.chunks[i]))
        scored.sort(key=lambda x: -x[0])
        return scored[:k]
