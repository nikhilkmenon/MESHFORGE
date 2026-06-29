import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { SSEClientTransport } from "@modelcontextprotocol/sdk/client/sse.js";

async function main() {
    const transport = new SSEClientTransport(
        new URL("https://stitch.googleapis.com/mcp"),
        {
            headers: {
                "X-Goog-Api-Key": "AQ.Ab8RN6K0IVExdi2czWusV6JnHnupDtsBiRUZWNrCQXZQ2S4LBg"
            }
        }
    );

    const client = new Client(
        { name: "antigravity-client", version: "1.0.0" },
        { capabilities: {} }
    );

    console.log("Connecting to Stitch MCP server...");
    await client.connect(transport);
    console.log("Connected!");

    const tools = await client.listTools();
    console.log("Available tools:");
    console.log(JSON.stringify(tools, null, 2));

    process.exit(0);
}

main().catch(err => {
    console.error(err);
    process.exit(1);
});
