from sentence_transformers import SentenceTransformer

m = SentenceTransformer("all-MiniLM-L6-v2")
pairs = [
    ("What is the average marks of the students?", "What is the total mean of the marks?"),
    ("Who scored the highest marks?", "Which student has the top score?"),
    ("how many students are there", "How many records are present?"),
    ("Show students in section B", "Which students belong to section B?"),
]
for a, b in pairs:
    s = float(m.encode(a, normalize_embeddings=True) @ m.encode(b, normalize_embeddings=True))
    print(round(s, 2), "|", a, "<->", b)