from abc import ABC, abstractmethod
import random
import os
from typing import List, Dict, Any
from dotenv import load_dotenv

load_dotenv() # Load environment variables from .env file

class LLMClient(ABC):
    @abstractmethod
    def generate_sql(self, question: str, schema_context: str, **kwargs) -> str:
        """
        Generates a SQL query given a natural language question and schema context.
        """
        pass

class MockLLM(LLMClient):
    """
    Mock LLM for testing purposes. Returns random valid-looking SQL or empty strings.
    """
    def generate_sql(self, question: str, schema_context: str, **kwargs) -> str:
        # Simple mock response
        return "SELECT * FROM table"

class SimulatedLLM(LLMClient):
    """
    Simulates an LLM with a specific accuracy rate by cheating (using gold_sql).
    """
    def __init__(self, accuracy: float = 0.5):
        self.accuracy = accuracy
        
    def generate_sql(self, question: str, schema_context: str, **kwargs) -> str:
        gold_sql = kwargs.get('gold_sql')
        if not gold_sql:
            return "SELECT * FROM error_no_gold"
            
        if random.random() < self.accuracy:
            return gold_sql
        return "SELECT * FROM wrong_prediction"

class OpenAIClient(LLMClient):
    """
    Client for OpenAI API (or compatible endpoints).
    Requires OPENAI_API_KEY environment variable.
    """
    def __init__(self, model: str = "gpt-3.5-turbo"):
        self.model = model
        # Import here to avoid hard dependency if not used
        try:
            import openai
            from openai import OpenAI
            self.client = OpenAI()
        except ImportError:
            print("Warning: openai package not installed. OpenAIClient will fail.")
            self.client = None

    def generate_sql(self, question: str, schema_context: str, **kwargs) -> str:
        if not self.client:
            raise RuntimeError("OpenAI client not initialized. Install 'openai' package.")
        
        prompt = f"""You are a SQL expert. Generate a SQL query for the following question and schema.
Guidelines:
- Do NOT use aliases for column names (e.g. do not use 'AS count').
- Do NOT use aliases for table names (e.g. do not use 'stadium s', just use 'stadium').
- Do NOT add a semicolon at the end.
- Output ONLY the raw SQL query.
- Use the exact column names as provided in the schema.

Schema:
{schema_context}

Question: {question}

SQL:"""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful SQL assistant."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"Error calling OpenAI: {e}")
            return "SELECT * FROM error_table"
