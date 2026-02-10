import json
import logging
import time
from typing import List, Dict
from pinecone import Pinecone, ServerlessSpec
from fastembed import TextEmbedding
from app.config import settings

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("Migration")

def migrate_to_local_embeddings():
    """
    Re-indexes the knowledge base using FastEmbed (local) instead of OpenAI.
    New index dimension: 384 (BAAI/bge-small-en-v1.5)
    """
    # 1. Initialize local embedding model
    logger.info("Loading FastEmbed model: BAAI/bge-small-en-v1.5...")
    model = TextEmbedding("BAAI/bge-small-en-v1.5")
    
    # 2. Initialize Pinecone
    logger.info("Connecting to Pinecone...")
    pc = Pinecone(api_key=settings.PINECONE_API_KEY)
    
    # New index name for local embeddings
    # Note: We use a new name because dimension 1536 -> 384 requires a new index
    new_index_name = "clinic-faqs-local"
    
    # 3. Create new index if it doesn't exist
    existing_indexes = [idx.name for idx in pc.list_indexes()]
    if new_index_name not in existing_indexes:
        logger.info(f"Creating new index '{new_index_name}' with dimension 384...")
        pc.create_index(
            name=new_index_name,
            dimension=384,
            metric='cosine',
            spec=ServerlessSpec(cloud='aws', region='us-east-1')
        )
        # Wait for index to be ready
        while not pc.describe_index(new_index_name).status['ready']:
            time.sleep(1)
    
    index = pc.Index(new_index_name)
    
    # 4. Load knowledge base
    kb_path = "data/knowledge_base.json"
    logger.info(f"Loading knowledge base from {kb_path}...")
    with open(kb_path, "r") as f:
        kb_data = json.load(f)
    
    # 5. Generate embeddings and upsert
    logger.info(f"Generating embeddings for {len(kb_data)} items...")
    
    vectors = []
    for i, item in enumerate(kb_data):
        # We embed the question for query matching
        text_to_embed = item["question"]
        
        # FastEmbed returns a generator
        embeddings = list(model.embed([text_to_embed]))
        vector = embeddings[0].tolist()
        
        vectors.append({
            "id": f"kb_{i}",
            "values": vector,
            "metadata": {
                "question": item["question"],
                "answer": item["answer"],
                "category": item.get("category", "general")
            }
        })
    
    # Upsert in chunks if KB is large (here it's small, but good practice)
    logger.info(f"Upserting vectors to '{new_index_name}'...")
    index.upsert(vectors=vectors)
    
    logger.info("Migration complete! Local embedding index is ready.")
    logger.info(f"New Index: {new_index_name} (Dimension: 384)")

if __name__ == "__main__":
    try:
        migrate_to_local_embeddings()
    except Exception as e:
        logger.error(f"Migration failed: {e}")
