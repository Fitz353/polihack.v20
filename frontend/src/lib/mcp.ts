// A small MCP client for our own endpoint (/api/mcp/, stateless JSON-RPC over HTTP): the chat opens MCP Apps with
// it, as the logged-in user (the session cookie goes along). Errors carry the server's own message (rule 6).
export type McpToolResult = {
  content?: { type: string; text?: string }[]
  structuredContent?: unknown
  isError?: boolean
}
type McpTool = { name: string; _meta?: { ui?: { resourceUri?: string } } }

let nextId = 0

async function rpc<T>(method: string, params: object): Promise<T> {
  const response = await fetch('/api/mcp/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
    body: JSON.stringify({ jsonrpc: '2.0', id: ++nextId, method, params }),
  })
  const text = await response.text()
  if (!response.ok) throw new Error(`MCP ${method} failed (${response.status}): ${text}`)
  const body = JSON.parse(text) as { result?: T; error?: { message: string } }
  if (body.error) throw new Error(`MCP ${method}: ${body.error.message}`)
  return body.result as T
}

// The app a tool names (its ui:// resource, read with resources/read), and the tool's result to show in it.
export async function openMcpApp(tool: string, args: object): Promise<{ html: string; result: McpToolResult }> {
  const { tools } = await rpc<{ tools: McpTool[] }>('tools/list', {})
  const uri = tools.find((t) => t.name === tool)?._meta?.ui?.resourceUri
  if (!uri) throw new Error(`The MCP tool ${tool} has no app`)
  const [result, resource] = await Promise.all([
    rpc<McpToolResult>('tools/call', { name: tool, arguments: args }),
    rpc<{ contents: { text?: string }[] }>('resources/read', { uri }),
  ])
  const html = resource.contents[0]?.text
  if (typeof html !== 'string') throw new Error(`The app ${uri} has no HTML`)
  return { html, result }
}
