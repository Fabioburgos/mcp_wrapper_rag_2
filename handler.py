# handler.py (WRAPPER MCP - RAG 2 Knowledge Base) - VERSIÓN CORREGIDA

import json
import logging
import asyncio
from tools.rag_knowledge_base import invoke_rag_kb, get_tool_definition

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event, context):
    """
    Handler MCP para invocación directa desde Lambda.

    CAMBIOS CRÍTICOS:
    1. Validación estricta de argumentos (sin fallbacks)
    2. Logging detallado para debugging
    3. Mensajes de error claros y accionables
    """
    try:
        logger.info("="*80)
        logger.info("MCP WRAPPER HANDLER - RAG 2 KNOWLEDGE BASE (VERSIÓN CORREGIDA)")
        logger.info("="*80)

        method = event.get('method')
        params = event.get('params', {})
        msg_id = event.get('id', 1)

        logger.info(f"Method: {method}")
        logger.info(f"Message ID: {msg_id}")
        logger.info(f"Params keys: {list(params.keys())}")

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(handle_method(method, params, msg_id))
            return result
        finally:
            loop.close()

    except Exception as e:
        logger.error(f"Error crítico en wrapper: {e}", exc_info=True)
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32603, "message": str(e)}
        }


async def handle_method(method: str, params: dict, msg_id):
    """
    Maneja métodos MCP: tools/list y tools/call.

    CAMBIO: tools/list ahora registra el schema completo
    """

    if method == "tools/list":
        logger.info("→ Listing tools")
        tool_def = get_tool_definition()

        # LOG DETALLADO DEL SCHEMA
        logger.info(f"Tool name: {tool_def.name}")
        logger.info(f"Schema properties: {list(tool_def.inputSchema['properties'].keys())}")
        logger.info(f"Schema required: {tool_def.inputSchema.get('required', [])}")

        # Log de las descripciones (para verificar claridad)
        for prop_name, prop_def in tool_def.inputSchema['properties'].items():
            desc_preview = prop_def['description'][:100] + '...'
            logger.info(f"  - {prop_name}: {desc_preview}")

        result = {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "tools": [{
                    "name": tool_def.name,
                    "description": tool_def.description,
                    "inputSchema": tool_def.inputSchema
                }]
            }
        }

        return result

    elif method == "tools/call":
        logger.info("→ Calling tool")

        tool_name = params.get('name')
        arguments = params.get('arguments', {})

        logger.info(f"Tool name: {tool_name}")
        logger.info(f"Arguments received: {list(arguments.keys())}")

        # VALIDACIÓN DETALLADA DE ARGUMENTOS
        logger.info("="*80)
        logger.info("VALIDACIÓN DE ARGUMENTOS RECIBIDOS")
        logger.info("="*80)

        for key, value in arguments.items():
            if isinstance(value, str):
                value_preview = value[:100] + ('...' if len(value) > 100 else '')
                logger.info(f"  ✓ {key}: {value_preview}")
                logger.info(f"    Length: {len(value)} chars")
            else:
                logger.info(f"  ✓ {key}: {value}")

        logger.info("="*80)

        if tool_name != "query_helpdesk_knowledge_base":
            error_msg = f"Tool not found: {tool_name}"
            logger.error(error_msg)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": error_msg}
            }

        try:
            # EXTRACCIÓN ESTRICTA (sin fallbacks)
            question = arguments.get('question')
            model = arguments.get('model')

            logger.info("="*80)
            logger.info("VALIDACIÓN DE PARÁMETROS REQUERIDOS")
            logger.info("="*80)

            # Validar question
            if not question or not isinstance(question, str) or not question.strip():
                error_msg = (
                    "ERROR CRÍTICO: Parámetro 'question' requerido pero no proporcionado.\n\n"

                    "ARGUMENTOS RECIBIDOS:\n"
                    f"  - Keys: {list(arguments.keys())}\n"
                    f"  - question: {repr(question)}\n\n"

                    "LA HERRAMIENTA REQUIERE:\n"
                    "  • question (str): Pregunta o consulta para buscar\n"
                    "  • model (str, opcional): Modelo a utilizar\n\n"

                    "CAUSA PROBABLE:\n"
                    "  • El LLM no está mapeando question correctamente\n"
                    "  • El schema MCP no es suficientemente explícito\n"
                    "  • El routing prompt no tiene el mapeo de datos\n\n"

                    "SOLUCIÓN:\n"
                    "  1. Revisar schema en get_tool_definition()\n"
                    "  2. Verificar routing_prompt.txt tiene tabla de mapeos\n"
                    "  3. Confirmar que tool_loader genera schema correcto"
                )
                logger.error(error_msg)
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32602, "message": error_msg}
                }

            logger.info(f"'question' válido: {len(question)} caracteres")
            logger.info(f"   Preview: {question[:100]}...")

            # Validar model (opcional)
            if model:
                logger.info(f"'model' proporcionado: {model}")
            else:
                logger.info("'model' no proporcionado (se usará el default)")

            logger.info("="*80)

            # INVOCAR RAG KB (sin fallbacks)
            result = await invoke_rag_kb(
                question=question,
                model=model
            )

            # DIAGNÓSTICO CRÍTICO: Loggear resultado completo
            logger.info("="*80)
            logger.info("RESULTADO DE INVOKE_RAG_KB")
            logger.info("="*80)
            logger.info(f"Result keys: {list(result.keys())}")
            logger.info(f"Success: {result.get('success')}")
            logger.info(f"Full result: {json.dumps(result, indent=2, ensure_ascii=False, default=str)}")
            logger.info("="*80)

            # Formatear respuesta
            if result["success"]:
                kb_response = result.get('knowledge_base_response', {})

                # DIAGNÓSTICO: Loggear kb_response
                logger.info(f"KB Response type: {type(kb_response)}")
                logger.info(f"KB Response keys: {list(kb_response.keys()) if isinstance(kb_response, dict) else 'NOT A DICT'}")
                logger.info(f"KB Response content: {json.dumps(kb_response, indent=2, ensure_ascii=False, default=str)}")

                # Retornar JSON puro siguiendo filosofía MCP
                # El LLM recibirá la estructura completa y decidirá cómo interpretarla
                text_response = json.dumps(kb_response, ensure_ascii=False, indent=2)

                logger.info("Consulta a KB completada exitosamente")
                logger.info(f"Retornando JSON estructurado al orquestador ({len(text_response)} caracteres)")

                # Respuesta MCP estándar con JSON puro
                # El orquestador parseará automáticamente y el LLM interpretará la estructura
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": text_response
                            }
                        ]
                    }
                }
            else:
                error_msg = result.get('error', 'Unknown error')
                logger.error(f"Consulta a KB falló: {error_msg}")

                # Retornar error como JSON estructurado
                error_response = {
                    "success": False,
                    "error": error_msg,
                    "question": question
                }
                text_response = json.dumps(error_response, ensure_ascii=False, indent=2)

                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {"content": [{"type": "text", "text": text_response}]}
                }

        except Exception as e:
            error_msg = f"Tool execution failed: {str(e)}"
            logger.error(error_msg, exc_info=True)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32603, "message": error_msg}
            }

    else:
        error_msg = f"Method not found: {method}"
        logger.error(error_msg)
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": error_msg}
        }
