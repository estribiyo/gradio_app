
CREATE TABLE rag_configs (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  qdrant_collection TEXT NOT NULL,
  system_prompt TEXT NOT NULL DEFAULT '',
  llm_model TEXT NOT NULL DEFAULT 'qwen2.5:7b',
  embedding_model TEXT NOT NULL DEFAULT 'nomic-embed-text:latest',
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

-- Relación usuario → RAG (reemplaza qdrant_collection en users)
ALTER TABLE users ADD COLUMN rag_config_id INTEGER REFERENCES rag_configs(id);