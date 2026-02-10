# **TECHNICAL REQUIREMENTS DOCUMENT (TRD) V2.0**
**Project:** SOTA Inbound Voice AI Agent (HIPAA Compliant / Vapi Hybrid)  
**Version:** 2.0 (Enhanced 2026 Build Standards)  
**Status:** Implementation Ready (Improved)

---

## **1. Project Overview**
The objective is to build a high-performance, low-latency inbound voice agent for dental and vision clinics. The system must prioritize **human-like turn-taking**, **zero hallucination**, **HIPAA-compliant security**, and **autonomous execution** via custom backend logic.

## **2. The SOTA Tech Stack**
*   **Orchestrator:** [Vapi](https://vapi.ai) (Server URL / Custom LLM architecture).
*   **Intelligence (LLM):** [OpenAI GPT-4o](https://openai.com) or [Claude 3.5 Sonnet](https://www.anthropic.com).
*   **Structured Output:** [BAML](https://www.boundaryml.com/) or [Instructor](https://github.com/jxnl/instructor) for strict schema enforcement.
*   **STT (Speech-to-Text):** [Deepgram Nova-2](https://developers.deepgram.com) (Streaming mode).
*   **TTS (Text-to-Speech):** [ElevenLabs Turbo v2.5](https://elevenlabs.io) or [Cartesia Sonic](https://cartesia.ai).
*   **Backend Framework:** [FastAPI](https://fastapi.tiangolo.com) (Asynchronous Python 3.11+).
*   **Dialogue Management:** [LangGraph](https://www.langchain.com) (State-machine architecture).
*   **Data Validation:** [Pydantic v2](https://docs.pydantic.dev) (Strict schema enforcement).
*   **API Communication:** [HTTPX](https://www.python-httpx.org) (Asynchronous).
*   **Caching & Concurrency:** [Redis](https://redis.io/) (For distributed locking and session state).

## **3. Required Edge-Case Engineering**
1.  **Neural VAD & Barge-in:** Bot must stop speaking within **<500ms** of user interruption.
2.  **Stateful Recovery:** LangGraph must update conversation state (e.g., date changes) without flow disruption.
3.  **Dynamic Silence Thresholds:** Increase `max_silence_timeout` when user indicates cognitive load (e.g., "Checking calendar").
4.  **Graceful Fallback & SIP Transfer:** Automated transfer to human agents on 5xx errors or high sentiment-detected frustration.
5.  **Compassion Layer:** LLM must acknowledge patient pain/priority before pivoting to scheduling logic.

## **4. Data, Security & Integration**
*   **HIPAA Compliance:**
    *   Encryption at rest/transit for all PHI.
    *   PII/PHI scrubbing for non-BAA observability logs.
    *   Audit logging of all database access.
*   **Integration Targets:** 
    *   Direct API integration with clinic booking systems (e.g., Open Dental, Dentrix, or custom API).
    *   Conflict resolution logic for race conditions during booking.
*   **Knowledge Base (RAG):** [Pinecone](https://www.pinecone.io) or [pgvector](https://github.com) for clinic-specific FAQs.
*   **Database:** [PostgreSQL](https://www.postgresql.org) for call transcripts, telemetry, and lead data.
*   **SMS Follow-up:** Automated confirmation via Twilio/Vapi SMS after successful call.

## **5. Acceptance Criteria (The "Stress Tests")**
*   **The Interruption Test:** Bot pivots immediately when talked over.
*   **The Rambler Test:** Bot extracts intent from long, unstructured patient stories.
*   **The Validation Test:** Bot catches invalid PHI/dates via Pydantic and recovers gracefully.
*   **Latency Benchmark:** Total Round-Trip Time (RTT) consistently **<800ms**.
*   **HIPAA Audit:** No unencrypted PHI found in application logs.

## **6. Final Deliverables**
*   **GitHub Repository:** Documented Python source code with environment separation (.env).
*   **Cloud Hosting:** Deployment on [Railway.app](https://railway.app) or [AWS](https://aws.amazon.com).
*   **Observability:** [LangSmith](https://www.langchain.com) + [Logfire](https://logfire.pydantic.dev) for real-time monitoring.
*   **Admin Access:** Secure credentials for all 3rd party services.
