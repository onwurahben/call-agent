# **TECHNICAL REQUIREMENTS DOCUMENT (TRD)**
**Project:** SOTA Inbound Voice AI Agent (Python/Vapi Hybrid)  
**Version:** 1.0 (2026 Build Standards)  
**Status:** Implementation Ready

---

## **1. Project Overview**
The objective is to build a high-performance, low-latency inbound voice agent capable of replacing human appointment setters for dental and vision clinics. The system must prioritize **human-like turn-taking**, **zero hallucination**, and **autonomous execution** via custom backend logic.

## **2. The SOTA Tech Stack**
The developer must implement a **Hybrid Architecture** (Vapi for Telephony + Python for Logic).
*   **Orchestrator:** [Vapi](https://vapi.ai) (Utilizing Server URL architecture).
*   **Intelligence (LLM):** [OpenAI GPT-4o](https://openai.com) or [Claude 3.5 Sonnet](https://www.anthropic.com).
*   **STT (Speech-to-Text):** [Deepgram Nova-2](https://developers.deepgram.com) (Streaming mode).
*   **TTS (Text-to-Speech):** [ElevenLabs Turbo v2.5](https://elevenlabs.io) or [Cartesia Sonic](https://cartesia.ai).
*   **Backend Framework:** [FastAPI](https://fastapi.tiangolo.com) (Asynchronous Python 3.11+).
*   **Dialogue Management:** [LangGraph](https://www.langchain.com) (State-machine architecture).
*   **Data Validation:** [Pydantic v2](https://docs.pydantic.dev) (Strict schema enforcement).
*   **API Communication:** [HTTPX](https://www.python-httpx.org) (Asynchronous requests).

## **3. Required Edge-Case Engineering**
The Python backend must be engineered to handle conversational "chaos" using the following techniques:
1.  **Neural VAD & Barge-in:** Bot must stop speaking within **<500ms** of user interruption.
2.  **Stateful Recovery:** If a user changes their mind mid-flow (e.g., "Monday... no, wait, Tuesday"), [LangGraph](https://www.langchain.com) must update the state without restarting the conversation.
3.  **End-of-Turn Detection:** Dynamic silence thresholds (e.g., waiting longer if the user says "Let me check my calendar").
4.  **Graceful Fallback:** Catching 5xx errors or LLM failures and triggering a [SIP Transfer](https://docs.vapi.ai) to a human representative.

## **4. Data & Integration Requirements**
*   **Server-Side Tool Calling:** All tools must be defined in the **Vapi Dashboard as "Server Tools"** hitting the FastAPI `/webhook` endpoint.
*   **Knowledge Base (RAG):** Integration with [Pinecone](https://www.pinecone.io) or [pgvector](https://github.com) for clinic-specific FAQs.
*   **Security:** 
    *   Zero hard-coded keys (use `.env`).
    *   Validation of `X-Vapi-Secret` headers on all inbound requests.
*   **Database:** Real-time logging of call transcripts and lead data into [PostgreSQL](https://www.postgresql.org).

## **5. Acceptance Criteria (The "Stress Tests")**
Milestones are released only after the following tests pass on a **Vapi Web Link**:
*   **The Interruption Test:** Bot pivots immediately when talked over.
*   **The Rambler Test:** Bot ignores conversational "fluff" and extracts only the final intent.
*   **The Validation Test:** Bot catches invalid emails/dates via [Pydantic](https://docs.pydantic.dev) and asks for correction.
*   **Latency Benchmark:** Total Round-Trip Time (RTT) consistently **<800ms**.

## **6. Final Deliverables**
*   **GitHub Repository:** Clean, documented Python source code.
*   **Cloud Hosting:** Live deployment on [Railway.app](https://railway.app) or [AWS](https://aws.amazon.com).
*   **Admin Access:** Credentials for Vapi, OpenAI, ElevenLabs, and Database.
*   **Observability:** Setup of [LangSmith](https://www.langchain.com) or [Logfire](https://logfire.pydantic.dev) for call monitoring.

---
