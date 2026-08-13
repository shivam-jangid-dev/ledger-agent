from sentence_transformers import SentenceTransformer
from sentence_transformers import util

model = SentenceTransformer("all-MiniLM-L6-v2")
sentences = [
    "Revenue grew due to strong booking demand.",
    "Why did sales increase this year?",
    "The cat sat on the mat."
]

embeddings  = model.encode(sentences)
simarity_matrix = util.cos_sim(embeddings, embeddings)
print("Shape of one embedding:", embeddings[0].shape)
print("First 5 numbers of embedding 0:", embeddings[0][:5])
print("Similarity matrix:\n", simarity_matrix)