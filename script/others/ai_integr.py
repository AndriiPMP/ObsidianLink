from openai import OpenAI

from script.others.set_embedding_model import get_embedding_model, get_vector_dimensions

client = OpenAI (
    base_url="http://127.0.0.1:1234/v1", 
    api_key="not_needed"
)

def generate_embedding(text):

    model = get_embedding_model()
    dimensions = get_vector_dimensions()

    responce = client.embeddings.create( 

        model=model,

        input=text,

        dimensions=dimensions,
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