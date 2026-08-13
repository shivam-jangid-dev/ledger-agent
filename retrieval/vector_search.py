from sentence_transformers import SentenceTransformer, util

model = SentenceTransformer("all-MiniLM-L6-v2")

def embed_chunks(chunks):
    """
    Takes your list of chunk dicts (from chunk_narrative) and adds
    an 'embedding' field to each one.
    """
    texts = [c["text"] for c in chunks]
    embeddings = model.encode(texts)
    for chunk, emb in zip(chunks, embeddings):
        chunk["embedding"] = emb
    return chunks

def search(query, embedded_chunks, top_k=3):
    """
    Embeds the query, compares against all chunk embeddings,
    returns the top_k most similar chunks.
    """
    query_embedding = model.encode(query)
    chunk_embeddings = [c["embedding"] for c in embedded_chunks]

    scores = util.cos_sim(query_embedding, chunk_embeddings)[0]

    socred_chunks = list(zip(embedded_chunks, scores))
    socred_chunks.sort(key=lambda x: x[1], reverse=True)

    return socred_chunks[:top_k]