# Documentación del Wrapper MCP para RAG Knowledge Base

Este documento proporciona una descripción técnica del proyecto del wrapper MCP (Model-Centric Programming), diseñado para integrar un servicio de RAG (Retrieval-Augmented Generation) con un orquestador compatible con MCP.

## 1. Propósito del Wrapper (Adaptador MCP)

El propósito principal de este proyecto es actuar como un **adaptador MCP** para una base de conocimientos externa basada en RAG. Su función es envolver el servicio RAG, exponiéndolo como una herramienta que puede ser descubierta e invocada a través del protocolo **JSON-RPC 2.0**.

Este wrapper soluciona el problema de integrar un sistema de conocimiento especializado (en este caso, una base de datos de un helpdesk) dentro de un ecosistema más grande que utiliza MCP para la orquestación de herramientas y modelos de lenguaje (LLM). Abstrae la comunicación directa vía HTTP con el servicio RAG, proporcionando una interfaz estandarizada y reconocible para el orquestador.

La herramienta principal expuesta es `query_helpdesk_knowledge_base`, diseñada para buscar soluciones, procedimientos y documentación técnica en la base de conocimientos del helpdesk.

## 2. Transformación JSON-RPC ↔ Proyecto

El sistema maneja las solicitudes JSON-RPC a través de la función `handler` en el archivo `handler.py`. El flujo de transformación es el siguiente:

1.  **Recepción de la Solicitud:** El `handler` recibe una solicitud JSON-RPC, típicamente como un payload de un evento de AWS Lambda.

2.  **Enrutamiento de Métodos:**
    *   **`tools/list` (Descubrimiento de herramientas):** Si el método es `tools/list`, el sistema invoca la función `get_tools_list` del módulo `rag_knowledge_base`. Esta función devuelve una definición estructurada de la herramienta `query_helpdesk_knowledge_base`, incluyendo su nombre, descripción y un esquema detallado de sus parámetros de entrada. Esta definición se formatea en una respuesta JSON-RPC estándar.
    *   **`tools/call` (Ejecución de herramientas):** Si el método es `tools/call`, el sistema espera que los parámetros (`params`) contengan el nombre de la herramienta a ejecutar (`name`) y sus argumentos (`arguments`).

3.  **Invocación de la Herramienta:**
    *   El `handler` valida que el `name` de la herramienta sea `query_helpdesk_knowledge_base`.
    *   Extrae los argumentos `question` (obligatorio) y `model` (opcional) de los `arguments`.
    *   Invoca la función asíncrona `query_helpdesk_knowledge_base` del módulo `rag_knowledge_base`.

4.  **Interacción con el Backend:**
    *   La función `query_helpdesk_knowledge_base` construye un nuevo payload JSON.
    *   Realiza una solicitud HTTP POST a la URL del servicio RAG externo, definida por la variable de entorno `RAG_KNOWLEDGE_BASE_API_URL`.

5.  **Transformación de la Respuesta:**
    *   La respuesta JSON del servicio RAG es recibida.
    *   El `handler` formatea esta respuesta dentro del campo `result` de un objeto de respuesta JSON-RPC 2.0, que se devuelve al llamador original.
    *   Cualquier error durante el proceso es capturado y devuelto como un objeto de error JSON-RPC estructurado.

## 3. Configuración Necesaria

Para configurar y desplegar el proyecto, se requieren los siguientes ajustes:

### Variables de Entorno

*   `RAG_KNOWLEDGE_BASE_API_URL`: La URL del endpoint de la API del servicio RAG externo. Aunque hay un valor por defecto en `handler.py`, esta variable debe ser configurada en el entorno de despliegue (ej. AWS Lambda) para apuntar al servicio correcto.

### Configuración del `Makefile`

El `Makefile` contiene variables críticas para el despliegue en AWS:

*   `AWS_REGION`: La región de AWS donde se desplegarán los recursos (ej. `us-east-2`).
*   `AWS_ACCOUNT_ID`: El ID de 12 dígitos de la cuenta de AWS.
*   `ECR_REPOSITORY_NAME`: El nombre del repositorio de ECR donde se almacenará la imagen Docker (ej. `serverless-dev-mcp-wrapper-rag-2`).
*   `LAMBDA_FUNCTION_NAME`: El nombre de la función Lambda que se creará (ej. `dev-mcp-wrapper-rag-2`).

### Prerrequisitos del Entorno

El entorno de desarrollo y despliegue requiere las siguientes herramientas:
*   `docker`
*   `aws-cli`
*   `make`
*   `git`

El script `verify-setup.sh` está disponible para verificar que estos prerrequisitos estén instalados y que las variables del `Makefile` estén configuradas correctamente.

## 4. Invocación desde un Orquestador

El servicio está diseñado para ser invocado por un orquestador que se comunica mediante el protocolo JSON-RPC 2.0. El punto de entrada es la función de AWS Lambda.

### Patrones de Invocación

#### 1. Descubrimiento de Herramientas (`tools/list`)

El orquestador envía una solicitud para descubrir las herramientas disponibles.

**Ejemplo de Solicitud:**
```json
{
  "jsonrpc": "2.0",
  "method": "tools/list",
  "params": {},
  "id": 1
}
```

#### 2. Ejecución de Herramientas (`tools/call`)

Una vez descubierta la herramienta, el orquestador puede invocarla por su nombre.

**Ejemplo de Solicitud:**
```json
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "params": {
    "name": "query_helpdesk_knowledge_base",
    "arguments": {
      "question": "¿Cómo reinicio mi contraseña de la VPN?",
      "model": "Azure - GPT 4o"
    }
  },
  "id": 2
}
```
El argumento `question` es obligatorio, mientras que `model` es opcional. La respuesta del servicio contendrá los resultados de la consulta a la base de conocimientos en el campo `result`.
