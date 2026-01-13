# Arquitectura del Wrapper MCP para RAG Knowledge Base

## Propósito
Este proyecto expone un servicio externo de RAG (Retrieval-Augmented Generation) como herramienta MCP para ser consumida por orquestadores vía JSON-RPC 2.0. La función Lambda recibe métodos MCP, valida argumentos y delega consultas a un backend RAG HTTP.

## Componentes principales
- **Handler Lambda**: [handler.py](../handler.py) procesa eventos JSON-RPC, enruta `tools/list` y `tools/call`, valida entradas y formatea respuestas MCP.
- **Definición de herramienta**: [tools/rag_knowledge_base.py](../tools/rag_knowledge_base.py) expone `get_tool_definition()` con el esquema JSON Schema y descripciones de uso.
- **Invocador RAG**: `invoke_rag_kb()` en [tools/rag_knowledge_base.py](../tools/rag_knowledge_base.py) construye el payload, hace POST HTTP con `httpx.AsyncClient`, maneja respuestas (incluido envoltorio API Gateway) y retorna estructura estandarizada.
- **Contenedor Lambda**: [Dockerfile](../Dockerfile) construye una imagen basada en `public.ecr.aws/lambda/python:3.12`, instala dependencias y empaca código.
- **Automatización**: [Makefile](../Makefile) ofrece tareas para build, push a ECR y actualización de la función Lambda.

## Flujo de solicitud (JSON-RPC 2.0)
1. **Entrada**: El evento incluye `jsonrpc`, `method`, `params`, `id`.
2. **tools/list**: Retorna definición de la herramienta (`name`, `description`, `inputSchema`). Sirve para descubrimiento por parte del orquestador.
3. **tools/call**:
   - Valida que `name` sea `query_helpdesk_knowledge_base`.
   - Extrae `question` (obligatoria) y `model` (opcional) de `params.arguments`.
   - Ejecuta `invoke_rag_kb()` de forma asíncrona.
4. **Respuesta**: Si la llamada es exitosa, envía `result.content[0].text` con el JSON devuelto por el backend RAG. En errores, devuelve objeto JSON-RPC `error` o un `result` con detalle estructurado.

## Esquema de la herramienta
- **Nombre**: `query_helpdesk_knowledge_base`.
- **Entradas**:
  - `question` (string, requerido): consulta a buscar en la base de conocimiento.
  - `model` (string, opcional): modelo de IA a usar; por defecto el configurado en el servicio.
- **Salida**: JSON con documentos relevantes, scores y metadata. El handler no transforma el contenido, solo lo encapsula en el contrato MCP.

## Interacción con el backend RAG
- URL configurada por `RAG_KB_URL` (default: endpoint en `us-west-2`).
- Timeout de 60s usando `httpx.AsyncClient`.
- Manejo de respuestas con `statusCode` y `body` (patrón API Gateway) antes de retornar al orquestador.

## Despliegue y entrega
- **Build**: `make build` crea imagen `linux/amd64` etiquetada con `IMAGE_URI` (`<account>.dkr.ecr.<region>.amazonaws.com/<repo>:<tag>`).
- **Push**: `make push` publica en ECR (requiere `make login-ecr`).
- **Deploy**: `make deploy` realiza build+push y actualiza la función Lambda con la imagen. `make deploy-quick` omite verificaciones previas.
- **Pruebas locales**: `make test-local` ejecuta el contenedor en `:8080` expuesto en `:9000` (requiere `.env`).

## Configuración
- **Variables de entorno**:
  - `RAG_KB_URL`: endpoint HTTP del servicio RAG. Si no se define, se usa el valor por defecto en el código.
- **Parámetros de build/deploy (Makefile)**:
  - `AWS_REGION`, `AWS_ACCOUNT_ID`, `ECR_REPOSITORY_NAME`, `LAMBDA_FUNCTION_NAME`, `IMAGE_TAG`.

## Observabilidad y manejo de errores
- Logging detallado en `handler.py` y `rag_knowledge_base.py` con niveles `INFO` y trazas en errores.
- Validación estricta de argumentos (sin valores por defecto implícitos) para evitar llamadas incompletas.
- Errores del backend HTTP se retornan con `success=False` y mensaje contextual.
- Excepciones generales se encapsulan como errores JSON-RPC `-32603`.

## Dependencias clave
- `httpx` para cliente HTTP asíncrono.
- `mcp`, `mcp-server` para tipos y contrato MCP.

## Suposiciones y limitaciones
- Se asume que el backend RAG retorna JSON válido; si no, se entrega como texto bruto en `knowledge_base_response.raw_response`.
- El esquema MCP expuesto contempla una única herramienta; añadir nuevas requerirá extender el enrutamiento en `handle_method` y el listado en `get_tool_definition()`.
- La latencia está sujeta al tiempo de respuesta del servicio RAG externo y al timeout de 60s configurado.