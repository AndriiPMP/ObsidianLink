from configuration import MONGODB_COLLECTION
from script.others.ai_integr import generate_embedding
from script.mongo.mongo_integr import add_document, mongo_client


def process_and_add_doc(task: dict):

    file_path = task.get("path")

    formated_path = task.get("formated_path")
    
    content = task.get("content")

    embedding = generate_embedding(content)

    add_document(
        client=mongo_client,
        collection_name=MONGODB_COLLECTION,
        vector=embedding,
        formated_path=formated_path,
        full_path=file_path,
        content=content
    )
