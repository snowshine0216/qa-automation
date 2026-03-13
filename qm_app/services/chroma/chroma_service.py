# qm_app/services/chroma/chroma_service.py
from typing import Any, Dict, List, Optional, Union
from chromadb.api.types import QueryResult
from django.conf import settings
import sys
from pathlib import Path
from chromadb import HttpClient, EmbeddingFunction, Embeddings
from chromadb.config import Settings
import os
# import chromadb

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))


# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models
import django
django.setup()

from qm_app.utils.logger import app_logger as logger
from qm_app.services.llm.llm_service import LLMService


class ChromaEmbeddingFunction(EmbeddingFunction):
    def __call__(self, documents: List[str]) -> Embeddings:
        result = []
        for document in documents:
            result.append(LLMService().generate_embeddings(document))
        return result


class ChromaService:
    def __init__(self, collection_name: str = 'aba', configuration: Optional[Dict[str, Any]] = None):
        # Set up embeddings with telemetry disabled to fix capture() error
        client_settings = Settings(
            anonymized_telemetry=False  # This disables telemetry that causes the capture() error
        )

        self._client = HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
            settings=client_settings  # Pass settings to disable telemetry
        )
        # self._client = chromadb.Client()
        self._client.heartbeat()
        self._embedding_function = ChromaEmbeddingFunction()
        self.collection = self._client.get_or_create_collection(
            name=collection_name,
            embedding_function=self._embedding_function,
            configuration=configuration,  # type: ignore
            metadata={"hnsw:M": 1024}
        ) if configuration is not None else self._client.get_or_create_collection(
            name=collection_name,
            embedding_function=self._embedding_function,
            metadata={"hnsw:M": 1024}
        )

    def store_document(self, ids: Union[List[str], str], documents: Union[List[str], str], metadatas: Optional[Union[Dict[str, Any], List[Dict[str, Any]]]] = None):
        """
        Store a document in the vector database
        Reference:
        https://docs.trychroma.com/docs/collections/update-data
        collection.upsert(
        ids=["id1", "id2", "id3", ...],
        embeddings=[[1.1, 2.3, 3.2], [4.5, 6.9, 4.4], [1.1, 2.3, 3.2], ...],
        metadatas=[{"chapter": "3", "verse": "16"}, {"chapter": "3", "verse": "5"}, {"chapter": "29", "verse": "11"}, ...],
        documents=["doc1", "doc2", "doc3", ...],
        )
        """
        assert metadatas is not None, "Metadata is required and should be a dictionary or a list of dictionaries"
        assert documents is not None, "Document text is required, and should be string or a list of string"
        if isinstance(metadatas, dict):
            metadatas = [metadatas]
        if isinstance(documents, str):
            documents = [documents]
        if isinstance(ids, str):
            ids = [ids]
        if isinstance(ids, int):
            ids = [str(ids)]
        assert len(ids) == len(documents), "Ids and documents should have the same length"
        logger.info(f"Storing {len(ids)} documents with ids {ids}")
        try:
            self.collection.upsert(
                ids=ids,
                metadatas=metadatas,  # type: ignore
                documents=documents
            )
            logger.info(f"Documents with ids {ids} stored")
            return ids
        except Exception as e:
            logger.error(f"Error storing documents: {e}")
            raise e

    def search_documents(self, query_texts: Union[str, List[str]], metadata_filter: Optional[Dict[str, Any]] = None, document_filter: Optional[Dict[str, Any]] = None, limit=5) -> QueryResult:
        """
        Search for similar documents

        Args:
            query_text (str): list of query text
            k (int): Number of results to return

        Returns:
            list: List of documents with similarity scores

        examples:
            where={"metadata_field": "is_equal_to_this"},
            where_document={"$contains":"search_string"}
        https://docs.trychroma.com/docs/querying-collections/metadata-filtering
        https://github.com/chroma-core/chroma/blob/main/examples/basic_functionality/in_not_in_filtering.ipynb

            {
                "$and": [
                    {
                    "metadata_field": {
                        <Operator>: <Value>
                    }
                },
                {
                    "metadata_field": {
                        <Operator>: <Value>
                        }
                    }
                ]
            }

        return:
        {'ids': [['id1']],
        'distances': [[0.7936042146724787]],
        'embeddings': None,
        'metadatas': [[{'chapter': '3', 'verse': '16'}]],
        'documents': [['doc1']],
        'uris': None,
        'data': None,
        'included': ['distances', 'documents', 'metadatas']}
        """
        if isinstance(query_texts, str):
            query_texts = [query_texts]
        return self.collection.query(
            query_texts=query_texts,
            n_results=limit,
            where=metadata_filter,
            where_document=document_filter  # type: ignore
        )

    def delete_collection(self, collection_name: str):
        """
        Delete a collection from the vector database
        """
        self._client.delete_collection(collection_name)
        logger.info(f"Collection {collection_name} deleted")

    def delete_by_filter(self, ids: List[str], metadata_filter: Optional[Dict[str, Any]] = None):
        """
        Delete documents by ids
        """
        self.collection.delete(ids=ids, where=metadata_filter)
        logger.info(f"Documents with ids {ids}, where {metadata_filter} deleted")

    def get_chroma_collection(self):
        return self.collection


if __name__ == "__main__":
    chroma_service = ChromaService()
    collection = chroma_service.get_chroma_collection()
    # result = collection.get(
    #     where={
    #         "note_id": {
    #             "$eq": "BH-2531"
    #         }
    #     }
    # )
    result = collection.get(
        where={
            "build_number": {
                "$in": ["11.5.0400.0086"]
            }
        }
    )
    # chroma_service.store_document(
    #     ids=["id1", "id2"],
    #     documents=["doc1", "doc2"],
    #     metadatas=[{"chapter": "3", "verse": "16"}, {"chapter": "3", "verse": "5"}]
    # )
    # # chroma_service.delete_by_filter(
    # #     ids=["id1", "id2"],
    # # )
    # log = """csv failed"""
    # result = chroma_service.search_documents(
    #     query_texts=log,
    #     limit=10,
    #     metadata_filter={
    #         "test_name": {
    #             "$eq": "T688.EmbeddedSDK"
    #         }
    #     }
    # )
    #     # metadata_filter={
    #     #     "$and": [
    #     #         {
    #     #             "test_name": {
    #     #                 "$eq": "T15.MDUpdate_FT"
    #     #             }
    #     #         },
    #     #         {
    #     #             "build_number": {
    #     #                 "$in": ["11.5.0600.0061", "11.5.0600.007"]
    #     #             }
    #     #         }
    #     #     ]
    #     # }
    # )
    # print(result)

    # ids = result.get('ids')[0]
    # metadata = result.get('metadatas')[0][0]
    # metadata['test_name'] = 'test_name1'
    # chroma_service.store_document(ids, result.get('documents')[0], metadata)
    # The line `chroma_taon from the vector database. In this case, it is deleting the collection
    # named 'default'.
    # chroma_service.delete_collection('aba')
    # result = chroma_service.search_documents(
    #     query_texts="failz:\yatiests\functionality613.newexportengine\output\windowsnt\log.html#s1-s3-t31.  open browser to folder page  52748d7743a0d71b80c1039c11b1157f  {project}2.  login  user13.  ",
    # )
    # print(result)
    print(chroma_service.collection.peek())
