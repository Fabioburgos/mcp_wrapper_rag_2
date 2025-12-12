# tools/rag_knowledge_base.py - VERSIÓN CORREGIDA

import os
import json
import httpx
import logging
from mcp.types import Tool

logger = logging.getLogger(__name__)

# URL del servicio RAG 2 Knowledge Base desplegado en us-west-2
RAG_KB_URL = os.environ.get('RAG_KB_URL', 'https://pk2bpq8ew8.execute-api.us-west-2.amazonaws.com/rag')

def get_tool_definition():
    """
    Retorna la definición de la herramienta MCP para la base de conocimiento RAG.

    CAMBIO CRÍTICO: Schema ahora es EXPLÍCITO sobre las fuentes de datos
    """
    return Tool(
        name="query_helpdesk_knowledge_base",
        description=(
            "Consulta base de conocimiento de helpdesk usando búsqueda semántica RAG.\n\n"

            "CUÁNDO USAR:\n"
            "• Necesitas encontrar soluciones a problemas conocidos\n"
            "• Buscar procedimientos y guías de soporte\n"
            "• Consultar documentación técnica relevante\n"
            "• Obtener respuestas basadas en casos anteriores\n"
            "• Recuperar información de tickets resueltos similares\n"
            "• Buscar contexto histórico de problemas similares\n\n"

            "NO USAR PARA:\n"
            "• Clasificar tickets nuevos (usar classify_helpdesk_ticket)\n"
            "• Procesar emails entrantes\n"
            "• Crear nuevos tickets\n"
            "• Consultas en tiempo real de sistemas externos\n"
            "• Estandarización de datos (usar standardize_data)\n\n"

            "PROCESO AUTOMÁTICO:\n"
            "1. Convierte la consulta en embeddings vectoriales\n"
            "2. Busca documentos similares en Aurora pgvector\n"
            "3. Rankea por similitud semántica coseno\n"
            "4. Retorna documentos más relevantes con scores\n\n"

            "SALIDA:\n"
            "• Lista de documentos relevantes ordenados por similitud\n"
            "• Scores de confianza (0-100%)\n"
            "• Metadata de cada documento\n"
            "• Respuesta estructurada en JSON"
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "question": {
                    "type": "string",
                    "description": (
                        "OBLIGATORIO. Pregunta o consulta para buscar en la base de conocimiento.\n\n"

                        "FORMATO ESPERADO: String de texto con la pregunta o descripción del problema "
                        "que se quiere resolver. Puede ser una descripción de problema técnico, "
                        "solicitud de procedimiento, o consulta de documentación.\n\n"

                        "LONGITUD TÍPICA: Entre 20 y 500 caracteres.\n\n"

                        "EJEMPLOS DE USO:\n"
                        "• 'Cómo desbloquear cuenta de usuario en Active Directory?'\n"
                        "• 'Procedimiento para resetear contraseña de red corporativa'\n"
                        "• 'Solución para error de conexión VPN en Windows 10'\n"
                        "• 'Cómo configurar acceso a carpetas compartidas?'\n\n"

                        "IMPORTANTE: La pregunta debe ser específica y clara. Preguntas muy "
                        "genéricas pueden retornar resultados poco relevantes."
                    )
                },
                "model": {
                    "type": "string",
                    "description": (
                        "OPCIONAL. Modelo de IA a utilizar para la búsqueda.\n\n"

                        "MODELOS DISPONIBLES:\n"
                        "• 'Azure - GPT 4o' (por defecto, recomendado)\n"
                        "• Otros modelos configurados en el servicio RAG\n\n"

                        "SI NO SE ESPECIFICA: Se usará el modelo por defecto configurado "
                        "en el servicio (Azure - GPT 4o).\n\n"

                        "EJEMPLO DE USO:\n"
                        "model='Azure - GPT 4o'"
                    )
                }
            },
            "required": ["question"]
        }
    )

async def invoke_rag_kb(question: str, model: str = None) -> dict:
    """
    Invoca el servicio RAG Knowledge Base vía HTTP.

    CAMBIO CRÍTICO: Validación estricta sin fallbacks

    Args:
        question: Pregunta o consulta para buscar en la KB
        model: Modelo a utilizar (opcional)

    Returns:
        dict con 'success' y resultado de la búsqueda
    """
    try:
        logger.info("="*80)
        logger.info(f"[RAG KB] Invocando Knowledge Base")
        logger.info(f"[RAG KB] URL: {RAG_KB_URL}")
        logger.info(f"[RAG KB] Question length: {len(question) if question else 0} chars")
        logger.info("="*80)

        # VALIDACIÓN ESTRICTA - Sin fallbacks
        if not question or not question.strip():
            error_msg = (
                "PARÁMETRO REQUERIDO FALTANTE: 'question'\n\n"
                "La herramienta query_helpdesk_knowledge_base requiere una pregunta "
                "en el parámetro 'question'.\n\n"
                "CAUSA PROBABLE:\n"
                "• El LLM no está pasando el parámetro question correctamente\n"
                "• El schema MCP no es suficientemente claro\n"
                "• El routing prompt no especifica el mapeo de datos\n\n"
                "SOLUCIÓN:\n"
                "• Verifica que el schema especifique 'question' como required\n"
                "• Asegura que la descripción indique la fuente de datos\n"
                "• Revisa el routing prompt para incluir el mapeo explícito"
            )
            logger.error(error_msg)
            return {
                'success': False,
                'error': error_msg
            }

        # Log del contenido (preview)
        preview = question[:200] + ('...' if len(question) > 200 else '')
        logger.info(f"[RAG KB] Question preview:\n{preview}")

        if model:
            logger.info(f"[RAG KB] Model specified: {model}")
        else:
            logger.info(f"[RAG KB] Model not specified (usando default del servicio)")

        # Construir payload
        payload = {
            "question": question
        }

        # Agregar model solo si se proporcionó
        if model:
            payload["model"] = model

        logger.info(f"[RAG KB] Payload keys: {list(payload.keys())}")
        logger.info(f"[RAG KB] Payload: question=<{len(question)} chars>{', model=' + model if model else ''}")

        # Invocar servicio HTTP
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                RAG_KB_URL,
                json=payload,
                headers={'Content-Type': 'application/json'}
            )

        status_code = response.status_code
        logger.info(f"[RAG KB] Response status: {status_code}")

        # DIAGNÓSTICO: Loggear response completo
        logger.info(f"[RAG KB] Response headers: {dict(response.headers)}")
        logger.info(f"[RAG KB] Response content length: {len(response.content)} bytes")

        if status_code == 200:
            try:
                # Loggear el texto raw antes de parsear
                response_text = response.text
                logger.info(f"[RAG KB] Response text (first 500 chars): {response_text[:500]}")

                response_data = response.json()

                # DIAGNÓSTICO CRÍTICO: Loggear estructura completa
                logger.info(f"[RAG KB] Response JSON keys: {list(response_data.keys()) if isinstance(response_data, dict) else 'NOT A DICT'}")
                logger.info(f"[RAG KB] Response JSON type: {type(response_data)}")
                logger.info(f"[RAG KB] Full response data: {json.dumps(response_data, indent=2, ensure_ascii=False)}")

                # VERIFICAR SI ES RESPUESTA DE API GATEWAY (con statusCode y body)
                if isinstance(response_data, dict) and 'statusCode' in response_data:
                    logger.warning("[RAG KB] ⚠️ Detectada respuesta de API Gateway con statusCode")
                    logger.info(f"[RAG KB] API Gateway statusCode: {response_data.get('statusCode')}")

                    # Extraer el body si está presente
                    if 'body' in response_data:
                        body_content = response_data.get('body')
                        logger.info(f"[RAG KB] Body type: {type(body_content)}")

                        # Si body es string, parsearlo como JSON
                        if isinstance(body_content, str):
                            try:
                                actual_data = json.loads(body_content)
                                logger.info(f"[RAG KB] ✅ Body parseado correctamente")
                                logger.info(f"[RAG KB] Actual data keys: {list(actual_data.keys()) if isinstance(actual_data, dict) else 'NOT A DICT'}")
                                response_data = actual_data
                            except json.JSONDecodeError as e:
                                logger.error(f"[RAG KB] ❌ Error parseando body como JSON: {e}")
                        else:
                            response_data = body_content

                logger.info(f"[RAG KB] ✅ Búsqueda exitosa")
                return {
                    'success': True,
                    'knowledge_base_response': response_data,
                    'question_preview': preview,
                    'model': model
                }
            except json.JSONDecodeError:
                logger.warning("[RAG KB] Response no es JSON válido")
                return {
                    'success': True,
                    'knowledge_base_response': {'raw_response': response.text},
                    'question_preview': preview,
                    'model': model
                }
        else:
            try:
                error_data = response.json()
            except:
                error_data = {'error': response.text}

            logger.error(f"[RAG KB] Error HTTP {status_code}: {error_data}")
            return {
                'success': False,
                'error': error_data.get('error', f'HTTP {status_code}: {response.text}')
            }

    except httpx.TimeoutException:
        logger.error(f"[RAG KB] Timeout después de 60s")
        return {
            'success': False,
            'error': 'Timeout después de 60 segundos'
        }
    except Exception as e:
        logger.error(f"[RAG KB] Error: {e}", exc_info=True)
        return {
            'success': False,
            'error': str(e)
        }
