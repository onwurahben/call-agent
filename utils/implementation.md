# Implementation Plan: SOTA Inbound Voice AI Agent

This document outlines the technical steps to build a high-performance, HIPAA-compliant inbound voice agent for dental and vision clinics.

> [!NOTE]
> **Two-Track Strategy**: We will follow a "Development Track" (building the bot) and a "Compliance Track" (legal/vendor setup) in parallel to ensure the project remains feasible and sellable.

## User Review Required

> [!IMPORTANT]
> **Booking System API**: We need to confirm the target booking system (e.g., Dentrix, Open Dental, or a custom REST API). The implementation assumes a generic REST structure for now.
> **HIPAA Guardrails**: We will implement PII scrubbing in the backend, but the production environment (AWS/Railway) must be configured for HIPAA compliance independently.

## **Business Readiness & Compliance Roadmap**

To sell this to US clinics, you don't need to be a lawyer. You just need to follow these three vendor steps:

### **Track 1: Infrastructure BAAs (Business Associate Agreements)**
A BAA is a legal agreement where a vendor (like Vapi) says "We will protect your PHI data."

| Vendor | Process | Cost Impact |
| :--- | :--- | :--- |
| **Vapi** | Contact sales for the HIPAA tier. They sign a BAA with you. | Higher per-minute rate. |
| **OpenAI** | Sign the BAA in the "Organization Settings" (Team/Enterprise plans). | $25/mo/user (min 2 users). |
| **AWS** | Use **AWS Artifact** (Self-service click-to-sign agreement). | Standard AWS usage fees. |

### **Track 2: The "Selling" Strategy**
1.  **The Demo**: Build the bot using **Dummy Data** (fictional patients). You can sell this version to clinics without any HIPAA risk because no real PHI is involved.
2.  **The Pilot**: Once a clinic signs up, you upgrade your Vapi/OpenAI accounts and sign the BAAs *before* you connect the clinic's real database.

### **Track 3: Integration Bridge**
Use a service like **NexHealth** or **Practicely**. They handle the "Hard PMS Integration" and are already HIPAA compliant. You just connect your bot to their existing API.

---

## Proposed Structure

### **Phase 1: Project Scaffolding & Environment**
Initialize the Python environment and core directory structure.

*   **Config**: `app/config.py` using `pydantic-settings`.
*   **Dependencies**: `requirements.txt` with `fastapi`, `langgraph`, `baml-py`, `redis`, `pinecone-client`, etc.

---

### **Phase 2: Core Backend (FastAPI)**
Build the webhook listener for Vapi's Server URL architecture.

*   **Endpoint**: `/webhook` in `app/main.py`.
*   **Security**: `X-Vapi-Secret` header validation.

---

### **Phase 3: Dialogue Management (LangGraph)**
Define the conversation state machine.

*   **State**: `AgentState` in `app/graph/state.py`.
*   **Nodes**: Greeting, Capture Details, Check Availability, Confirmation.

---

### **Phase 4: Tooling & External Integrations**
Implement server-side tools triggered by the LLM.

*   **Booking**: `check_slots`, `book_appointment`.
*   **Communication**: SMS follow-up via Twilio/Vapi.

---

### **Phase 5: Knowledge Base & RAG (Pinecone)**
Implement the retrieval logic for clinic FAQs.

*   **Service**: `app/services/rag_service.py` using Pinecone + OpenAI Embeddings.
*   **Integration**: Knowledge Node in LangGraph for semantic search.

---

### **Phase 6: Observability & Security**
Add monitoring and HIPAA-compliant logging.

*   **Logger**: PII scrubbing logic in `app/services/logger.py` and `utils/logger.py`.
*   **Telemetry**: Logfire/LangSmith integration.

## Verification Plan

### Automated Tests
*   **Pytest**: Logic testing for LangGraph and RAG retrieval.
*   **BAML Test**: Extraction pattern validation.

### Manual Verification (Vapi Dashboard)
*   **Interruption Test**: Verify <500ms stoppage.
*   **Rambler Test**: Verify intent extraction from long stories.
*   **State Recovery**: Verify handling of mid-flow corrections.
