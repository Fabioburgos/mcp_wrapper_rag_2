# handler.py (WRAPPER MCP - RAG 2 Knowledge Base)

import json
import logging
import asyncio
from tools.rag_knowledge_base import invoke_rag_kb, get_tool_definition

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event, context):
    """Handler MCP para invocación directa desde Lambda"""
    try:
        logger.info("=== MCP Wrapper Handler - RAG Knowledge Base ===")

        method = event.get('method')
        params = event.get('params', {})
        msg_id = event.get('id', 1)

        logger.info(f"Method: {method}")

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(handle_method(method, params, msg_id))
            return result
        finally:
            loop.close()

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32603, "message": str(e)}
        }


async def handle_method(method: str, params: dict, msg_id):
    """Maneja métodos MCP: tools/list y tools/call"""

    if method == "tools/list":
        logger.info("📋 Listing tools")
        tool_def = get_tool_definition()
        return {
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

    elif method == "tools/call":
        logger.info("🔧 Calling tool")
        tool_name = params.get('name')
        arguments = params.get('arguments', {})

        if tool_name != "query_helpdesk_knowledge_base":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Tool not found: {tool_name}"}
            }

        try:
            query = arguments.get('query')
            top_k = arguments.get('top_k', 5)
            result = await invoke_rag_kb(query, top_k)

            if result["success"]:
                kb_response = result.get('knowledge_base_response', {})
                documents = kb_response.get('documents', [])

                text_response = f"CONSULTA A BASE DE CONOCIMIENTO EXITOSA\n\n"
                text_response += f"Query: {query}\n"
                text_response += f"Documentos encontrados: {len(documents)}\n\n"

                if documents:
                    text_response += "Resultados más relevantes:\n"
                    for i, doc in enumerate(documents[:3], 1):
                        text_response += f"\n{i}. {doc.get('content', 'N/A')[:200]}...\n"
                        text_response += f"   Similitud: {doc.get('similarity', 0):.2%}\n"
                else:
                    text_response += "No se encontraron documentos relevantes.\n"

                text_response += f"\n\nRespuesta completa:\n{json.dumps(kb_response, indent=2, ensure_ascii=False)}"
            else:
                text_response = f"ERROR: {result.get('error', 'Unknown')}"

            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"content": [{"type": "text", "text": text_response}]}
            }

        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32603, "message": f"Tool execution failed: {str(e)}"}
            }

    else:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"}
        }
