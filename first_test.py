from pathlib import Path

from langchain_nvidia_ai_endpoints import ChatNVIDIA
from langchain_core.messages import SystemMessage, HumanMessage
from dotenv import load_dotenv

load_dotenv()

# ---------- MODEL CONFIGURATION ----------
MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
# -----------------------------------------

# 1. Read the schema from disk
schema_path = Path(__file__).resolve().parent / "db" / "schema.sql"
with schema_path.open(encoding="utf-8") as f:
    schema = f.read().strip()

# 2. Question
question = "Who scored the most runs in 2025?"

# 3. Build the prompt
system_msg = (
    "You are a text-to-SQL generator. "
    "Given a database schema and a question, return a single SQL query that answers it. "
    "Use SQLite syntax. Return only the SQL query."
)

user_msg = f"Schema:\n{schema}\n\nQuestion: {question}\n\nSQL:"

# 4. Connect via NVIDIA NIM
llm = ChatNVIDIA(
    model=MODEL,
    temperature=0,
)

# 5. Send messages
messages = [
    SystemMessage(content=system_msg),
    HumanMessage(content=user_msg),
]

response = llm.invoke(messages)

raw_sql = response.content

# 6. Print raw output
print("=" * 60)
print("QUESTION:", question)
print("=" * 60)
print("RAW MODEL OUTPUT:")
print(raw_sql)
print("=" * 60)