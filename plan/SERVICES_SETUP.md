# External Services Setup Guide

This guide will walk you through setting up Google Calendar, Pinecone, and Supabase for your voice assistant.

---

## 1. Google Calendar Setup

### Step 1: Create a Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the **Google Calendar API**

### Step 2: Create a Service Account
1. Navigate to **IAM & Admin** → **Service Accounts**
2. Click **Create Service Account**
3. Name it (e.g., "dental-clinic-calendar")
4. Click **Create and Continue**
5. Skip permission grants and click **Done**

### Step 3: Generate JSON Key
1. Click on the created service account
2. Go to **Keys** → **Add Key** → **Create New Key**
3. Choose **JSON** format
4. Download the file and save it as `service-account.json` in your project root

### Step 4: Share Calendar
1. Go to [Google Calendar](https://calendar.google.com/)
2. Create a new calendar or use an existing one
3. Click the calendar's **Settings**
4. Scroll to **Share with specific people**
5. Add the service account email (from the JSON file) with **Make changes to events** permission
6. Copy the **Calendar ID** (found in calendar settings)

### Step 5: Update `.env`
```env
GOOGLE_CALENDAR_ID=your-calendar-id@group.calendar.google.com
GOOGLE_SERVICE_ACCOUNT_FILE=service-account.json
```

---

## 2. Pinecone Setup

### Step 1: Create Pinecone Account
1. Sign up at [pinecone.io](https://www.pinecone.io/)
2. Choose the **Starter** plan (free)

### Step 2: Get API Key
1. Go to **API Keys** in the dashboard
2. Copy your API key

### Step 3: Update `.env`
```env
PINECONE_API_KEY=your-api-key-here
PINECONE_ENVIRONMENT=us-east-1
PINECONE_INDEX_NAME=dental-knowledge
```

### Step 4: Load Knowledge Base
Run this Python script to populate Pinecone:

```python
from app.services.rag import load_knowledge_base

# This will create the index and upload the knowledge base
load_knowledge_base("data/knowledge_base.json")
```

Or via command line:
```bash
python -c "from app.services.rag import load_knowledge_base; load_knowledge_base()"
```

---

## 3. Supabase Setup

### Step 1: Create Supabase Project
1. Sign up at [supabase.com](https://supabase.com/)
2. Create a new project
3. Wait for it to provision (2-3 minutes)

### Step 2: Create Database Table
1. Go to **SQL Editor** in the Supabase dashboard
2. Run this SQL:

```sql
-- Create appointments table
CREATE TABLE appointments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_name TEXT NOT NULL,
    patient_email TEXT,
    patient_phone TEXT,
    appointment_date DATE NOT NULL,
    appointment_time TIME NOT NULL,
    appointment_type TEXT NOT NULL,
    calendar_event_id TEXT,
    status TEXT DEFAULT 'confirmed',
    created_at TIMESTAMP DEFAULT NOW()
);

-- Create indexes for faster queries
CREATE INDEX idx_appointments_date ON appointments(appointment_date);
CREATE INDEX idx_appointments_email ON appointments(patient_email);
```

### Step 3: Get API Credentials
1. Go to **Project Settings** → **API**
2. Copy:
   - **Project URL**
   - **anon public** key

### Step 4: Update `.env`
```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key-here
```

---

## 4. Verify Setup

After configuring all services, test the integration:

### Test Calendar
```python
from app.services.calendar import get_available_slots
import asyncio

slots = asyncio.run(get_available_slots("2024-03-15", "checkup"))
print(slots)  # Should show available time slots
```

### Test Pinecone RAG
```python
from app.services.rag import search_knowledge_base
import asyncio

answer = asyncio.run(search_knowledge_base("What are your office hours?"))
print(answer)  # Should return: "We're open Monday through Friday..."
```

### Test Supabase
```python
from app.services.database import save_appointment
import asyncio

appt_id = asyncio.run(save_appointment(
    patient_name="Test Patient",
    patient_email="test@example.com",
    patient_phone="555-1234",
    appointment_date="2024-03-15",
    appointment_time="14:00",
    appointment_type="checkup",
    calendar_event_id="test-event-123"
))
print(f"Created appointment: {appt_id}")
```

---

## 5. Graceful Fallbacks

The app is designed to work even without these services configured:

- **No Calendar**: Returns mock time slots
- **No Pinecone**: Falls back to LLM with general context
- **No Supabase**: Skips database persistence (calendar still works)

This allows you to test incrementally and deploy services one at a time.

---

## 6. Cost Estimate

**Free Tier:**
- Google Calendar API: Free (up to 1M requests/day)
- Pinecone Starter: Free (1 index, 100K vectors)
- Supabase Free Tier: Free (500MB database, 50MB file storage)

**Total: $0/month** for development/testing

---

## Next Steps

1. Complete the setup steps above
2. Run the app: `uvicorn app.main:app --port 8000`
3. Test via Vapi with real appointment booking
4. Monitor logs to verify external services are being called
