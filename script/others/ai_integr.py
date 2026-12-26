import os
from openai import OpenAI

import configuration

client = OpenAI (
    base_url="http://127.0.0.1:1234/v1", 
    api_key="not_needed"
)

def generate_embedding(text):

    model = os.getenv("EMBEDDING_MODEL", "").strip() or configuration.EMBEDDING_MODEL

    responce = client.embeddings.create( 

        model=model,

        input=text
    )
    
    return responce.data[0].embedding


def generate_text(prompt: str) -> str:

    responce = client.chat.completions.create(
        model="qwen/qwen3.5-9b",  
        messages=[
            {"role": "user", "content": prompt}
        ]
    )

    return responce.choices[0].message.content