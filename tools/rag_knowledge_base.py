import os
import json
import httpx
import logging

logger = logging.getLogger(__name__)

# URL del servicio RAG 2 Knowledge Base desplegado en us-west-2
RAG_KB_URL = os.environ.get('RAG_KB_URL', 'https://sdp5ep2xw2.execute-api.us-west-2.amazonaws.com/query')

def get_tool_definition():
    """
    Retorna la definición de la herramienta MCP para la base de conocimiento RAG.
    """
    from mcp.types import Tool

    return Tool(
        name="query_helpdesk_knowledge_base",
        description=(
            "Consulta base de conocimiento de helpdesk usando búsqueda semántica RAG.\n\n"

            "CASOS DE USO PRINCIPALES:\n"
            "• Búsqueda de soluciones a problemas conocidos\n"
            "• Consulta de procedimientos y guías de soporte\n"
            "• Encontrar documentación técnica relevante\n"
            "• Obtener respuestas basadas en casos anteriores\n"
            "• Recuperar información de tickets resueltos similares\n\n"

            "PROCESO AUTOMÁTICO:\n"
            "1. Convierte la consulta en embeddings vectoriales\n"
            "2. Busca documentos similares en Aurora pgvector\n"
            "3. Rankea por similitud semántica\n"
            "4. Retorna los documentos más relevantes con sus scores\n\n"

            "USAR CUANDO necesitas:\n"
            "• Encontrar soluciones a problemas técnicos\n"
            "• Buscar procedimientos o guías paso a paso\n"
            "• Consultar documentación de sistemas\n"
            "• Obtener contexto de tickets similares\n"
            "• Recuperar información histórica de soporte\n\n"

            "NO USAR para:\n"
            "• Clasificar tickets (usar rag-classifier-1)\n"
            "• Procesar emails (usar email-classifier)\n"
            "• Crear nuevos tickets\n"
            "• Consultas en tiempo real que requieran datos actuales"
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Consulta o pregunta para buscar en la base de conocimiento"
                },
                "top_k": {
                    "type": "integer",
                    "description": "Número de documentos más relevantes a retornar (default: 5)",
                    "default": 5,
                    "minimum": 1,
                    "maximum": 20
                }
            },
            "required": ["query"]
        }
    )

async def invoke_rag_kb(query: str, top_k: int = 5) -> dict:
    """
    Invoca el servicio RAG Knowledge Base vía HTTP.
    """
    try:
        logger.info(f"Invocando RAG Knowledge Base: {RAG_KB_URL}")

        # Validar que query no sea None o vacío
        if not query or not query.strip():
            logger.error("query es None o vacío")
            return {
                'success': False,
                'error': 'query es requerido pero no fue proporcionado o está vacío'
            }

        # Validar top_k
        if top_k < 1 or top_k > 20:
            logger.warning(f"top_k={top_k} fuera de rango, ajustando a 5")
            top_k = 5

        logger.info(f"Query: {query[:100]}... | top_k: {top_k}")

        payload = {
            "query": query,
            "top_k": top_k
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                RAG_KB_URL,
                json=payload,
                headers={'Content-Type': 'application/json'}
            )

        status_code = response.status_code
        logger.info(f"Response status: {status_code}")

        if status_code == 200:
            try:
                response_data = response.json()
                return {
                    'success': True,
                    'knowledge_base_response': response_data,
                    'query': query,
                    'top_k': top_k
                }
            except json.JSONDecodeError:
                return {
                    'success': True,
                    'knowledge_base_response': {'raw_response': response.text},
                    'query': query,
                    'top_k': top_k
                }
        else:
            try:
                error_data = response.json()
            except:
                error_data = {'error': response.text}

            return {
                'success': False,
                'error': error_data.get('error', f'HTTP {status_code}: {response.text}'),
                'query': query
            }

    except httpx.TimeoutException:
        logger.error(f"Timeout invocando RAG KB después de 60s")
        return {
            'success': False,
            'error': 'Timeout después de 60 segundos',
            'query': query
        }
    except Exception as e:
        logger.error(f"Error invocando RAG KB: {e}", exc_info=True)
        return {
            'success': False,
            'error': str(e),
            'query': query
        }
