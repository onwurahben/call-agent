"""
Pinecone RAG integration using LangChain with production-grade features:
- Conversation-aware query reformulation
- Metadata filtering by category
- Optimized for voice bot interactions
"""
from fastembed import TextEmbedding
from langchain_pinecone import PineconeVectorStore
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from app.config import settings
from typing import Optional, List, Dict
from utils.logger import get_logger
import json
import os
import time

logger = get_logger("RAG")

# Global vector store instance (singleton)
_vector_store: Optional[PineconeVectorStore] = None
_embedding_model: Optional[TextEmbedding] = None
_pc: Optional[object] = None
_index: Optional[object] = None


def initialize_rag() -> bool:
    """
    Heavyweight initialization of Pinecone.
    Called at server startup to ensure index is ready and KB is loaded.
    """
    global _vector_store
    
    try:
        # Check if Pinecone is configured
        if not settings.PINECONE_API_KEY or settings.PINECONE_API_KEY == "your-api-key-here":
            logger.warning("Pinecone not configured (PINECONE_API_KEY missing).")
            return False
            
        from pinecone import Pinecone, ServerlessSpec
        
        logger.info("Initializing Pinecone connection...")
        pc = Pinecone(api_key=settings.PINECONE_API_KEY)
        # 2. Setup Vector Store instance
        global _embedding_model, _pc, _index
        
        # New name for local embedding index (dimension 384)
        local_index_name = "clinic-faqs-local"
        
        logger.info("Initializing FastEmbed local model (BAAI/bge-small-en-v1.5)...")
        _embedding_model = TextEmbedding("BAAI/bge-small-en-v1.5")
        
        # We still use LangChain's VectorStore, but we need an adapter or manual queries
        # For now, let's keep it simple and use Pinecone directly for search to avoid LangChain adapter overhead
        
        _pc = pc
        _index = pc.Index(local_index_name)
        
        # 2.1 Warm up local model with a dummy call
        logger.info("Warming up local FastEmbed model...")
        list(_embedding_model.embed(["warmup"]))
        
        # 3. Simple stats check for the local index
        stats = _index.describe_index_stats()
        current_count = stats.total_vector_count
        logger.info(f"Local index '{local_index_name}' contains {current_count} vectors.")
        
        if current_count == 0:
            logger.warning(f"Local index '{local_index_name}' is empty! Please run migrate_embeddings.py")
                    
        logger.info("✅ RAG service initialized and warmed up")
        return True
        
    except Exception as e:
        logger.error(f"❌ RAG Initialization failed: {e}", exc_info=True)
        return False


def get_vector_store() -> Optional[PineconeVectorStore]:
    """
    Lightweight accessor for the vector store.
    If not initialized, attempts a quick init (though startup init is preferred).
    """
    global _vector_store
    if _vector_store is None:
        logger.warning("RAG accessed before initialization - performing lazy init")
        initialize_rag()
    return _vector_store


def load_knowledge_base(json_file: str = "data/knowledge_base.json"):
    """
    Load and embed knowledge base into Pinecone using LangChain.
    Enhanced with category metadata for filtering.
    
    Args:
        json_file: Path to JSON file containing knowledge base items
    """
    if not os.path.exists(json_file):
        logger.warning(f"Knowledge base file not found: {json_file}")
        return
    
    try:
        # Load JSON data
        with open(json_file, 'r') as f:
            knowledge_items = json.load(f)
        
        logger.info(f"Loading {len(knowledge_items)} items into Pinecone via LangChain")
        
        # Convert to LangChain Documents with enhanced metadata
        documents: List[Document] = []
        for i, item in enumerate(knowledge_items):
            # Use ONLY the question for embedding (better matching with user queries)
            # Store the answer in metadata to return it
            text = item['question']
            
            doc = Document(
                page_content=text,
                metadata={
                    "question": item["question"],
                    "answer": item["answer"],
                    "category": item.get("category", "general"),
                    "keywords": ",".join(item.get("keywords", [])),
                    "source": "knowledge_base",
                    "id": f"kb_{i}"
                }
            )
            documents.append(doc)
        
        # Get vector store and add documents
        vector_store = get_vector_store()
        vector_store.add_documents(documents)
        
        logger.info(f"Successfully loaded {len(documents)} documents into Pinecone")
        
    except Exception as e:
        logger.exception(f"Error loading knowledge base: {e}")
        raise


def reformulate_query_with_history(
    query: str,
    chat_history: List[Dict[str, str]]
) -> str:
    """
    Reformulate user query based on conversation history.
    Critical for voice bots where users ask follow-up questions.
    
    Args:
        query: Current user question
        chat_history: List of {"role": "user/assistant", "content": "..."}
    
    Returns:
        Reformulated standalone question
    
    Example:
        History: "What are your hours?" -> "9-5 Monday-Friday"
        Query: "What about weekends?"
        Output: "What are the office hours on weekends?"
    """
    # If no history or query is already detailed, return as-is
    if not chat_history or len(query.split()) > 10:
        return query
    
    try:
        llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0,
            openai_api_key=settings.OPENAI_API_KEY
        )
        
        # Create condensed history (last 3 exchanges)
        recent_history = chat_history[-6:] if len(chat_history) > 6 else chat_history
        history_text = "\n".join([
            f"{msg['role'].capitalize()}: {msg['content']}"
            for msg in recent_history
        ])
        
        prompt = ChatPromptTemplate.from_template(
            """Given the conversation history and a follow-up question, rephrase the follow-up question to be a standalone question that captures the full context.

Conversation History:
{history}

Follow-up Question: {question}

Standalone Question:"""
        )
        
        chain = prompt | llm
        result = chain.invoke({"history": history_text, "question": query})
        reformulated = result.content.strip()
        
        logger.info(f"Reformulated query: '{query}' → '{reformulated}'")
        return reformulated
        
    except Exception as e:
        logger.warning(f"Query reformulation failed: {e}. Using original query.")
        return query


async def search_knowledge_base(
    query: str,
    chat_history: Optional[List[Dict[str, str]]] = None,
    category: Optional[str] = None,
    top_k: int = 3,
    similarity_threshold: float = 0.7
) -> Optional[str]:
    """
    Search knowledge base with manual timing for direct Pinecone/OpenAI calls.
    Returns: (answer, search_time)
    """
    global _embedding_model, _index
    try:
        start_total = time.time()
        
        # 1. Warm up/get vector store (singleton)
        if _index is None or _embedding_model is None:
            logger.info("RAG components missing - initializing...")
            initialize_rag()
            
        if _index is None or _embedding_model is None:
            logger.error("RAG failed to initialize clients.")
            return None
            
        # 2. Reformulate query (Commented out to maintain <1s latency)
        # if chat_history:
        #     query = reformulate_query_with_history(query, chat_history)
        
        # 3. Create Embedding (FastEmbed - Local)
        embed_start = time.time()
        # FastEmbed returns a generator, we take the first item
        embeddings_gen = _embedding_model.embed([query])
        query_vector = list(embeddings_gen)[0].tolist()
        embed_duration = time.time() - embed_start
        logger.info(f"Local FastEmbed took {embed_duration:.3f}s")
        
        # 4. Search Pinecone Direct
        filter_dict = {"category": category} if category else None
        
        search_start = time.time()
        results = _index.query(
            vector=query_vector,
            top_k=top_k,
            include_metadata=True,
            filter=filter_dict
        )
        search_duration = time.time() - search_start
        logger.info(f"Pinecone Query took {search_duration:.3f}s")
        
        if results.matches:
            match = results.matches[0]
            similarity = match.score
            
            if similarity >= similarity_threshold:
                answer = match.metadata.get("answer")
                logger.info(f"RAG Success: Similarity {similarity:.3f} in {time.time() - start_total:.3f}s")
                return answer
            else:
                logger.info(f"RAG No Match: Max similarity {similarity:.3f} < {similarity_threshold}")
                
        return None
        
    except Exception as e:
        logger.exception(f"Error in RAG search: {e}")
        return None
