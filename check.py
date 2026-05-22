from db import get_all_face_embeddings
import numpy as np

users = get_all_face_embeddings()

embs = []
for code, e in users:
    emb = np.frombuffer(e, dtype=np.float32).copy()
    emb /= np.linalg.norm(emb)
    embs.append((code, emb))

print("Potential duplicates:")
for i in range(len(embs)):
    for j in range(i + 1, len(embs)):
        sim = np.dot(embs[i][1], embs[j][1])
        if sim > 0.75:
            print(embs[i][0], embs[j][0], round(sim, 3))
