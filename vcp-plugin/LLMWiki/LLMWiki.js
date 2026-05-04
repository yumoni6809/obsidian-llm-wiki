#!/usr/bin/env node
const http = require('http');
const https = require('https');
const { URL } = require('url');

const stdin = require('process').stdin;

function request(urlStr, options, body) {
    return new Promise((resolve, reject) => {
        const parsed = new URL(urlStr);
        const mod = parsed.protocol === 'https:' ? https : http;
        const req = mod.request(urlStr, options, (res) => {
            let data = '';
            res.setEncoding('utf8');
            res.on('data', chunk => data += chunk);
            res.on('end', () => {
                try {
                    resolve({ status: res.statusCode, data: JSON.parse(data) });
                } catch (e) {
                    resolve({ status: res.statusCode, data: data });
                }
            });
        });
        req.on('error', reject);
        req.setTimeout(25000, () => { req.destroy(); reject(new Error('Request timeout')); });
        if (body) req.write(body);
        req.end();
    });
}

async function wikiSearch(baseUrl, apiKey, query, topK) {
    const url = `${baseUrl}/search`;
    const body = JSON.stringify({ query, top_k: topK || 5 });
    const resp = await request(url, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-API-Key': apiKey
        }
    }, body);

    if (resp.status !== 200) {
        throw new Error(`LLM Wiki API error: HTTP ${resp.status} - ${JSON.stringify(resp.data)}`);
    }

    const results = resp.data.results || [];
    if (results.length === 0) {
        return '在知识库中未找到相关内容。';
    }

    let output = `### LLM Wiki 搜索结果 (共 ${results.length} 条)\n\n`;
    results.forEach((item, i) => {
        output += `${i + 1}. **${item.title}**\n`;
        output += `   - 来源: ${item.source_path}\n`;
        output += `   - Wiki文件: ${item.wiki_path}\n`;
        if (item.snippet) {
            output += `   - 摘要: ${item.snippet}\n`;
        }
        output += '\n';
    });
    output += '提示: 可使用 LLMWikiPage 工具配合 wiki_path 读取完整页面内容。';
    return output;
}

async function wikiPage(baseUrl, apiKey, wikiPath) {
    const url = `${baseUrl}/page`;
    const body = JSON.stringify({ wiki_path: wikiPath });
    const resp = await request(url, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-API-Key': apiKey
        }
    }, body);

    if (resp.status === 404) {
        throw new Error(`Wiki 页面不存在: ${wikiPath}`);
    }
    if (resp.status !== 200) {
        throw new Error(`LLM Wiki API error: HTTP ${resp.status} - ${JSON.stringify(resp.data)}`);
    }

    return resp.data.content;
}

async function main() {
    let inputData = '';
    stdin.setEncoding('utf8');

    stdin.on('data', function(chunk) {
        inputData += chunk;
    });

    stdin.on('end', async function() {
        let output = {};

        try {
            if (!inputData.trim()) {
                throw new Error("No input data received from stdin.");
            }

            const data = JSON.parse(inputData);
            const baseUrl = process.env.LLMWIKI_BASE_URL;
            const apiKey = process.env.LLMWIKI_API_KEY;

            if (!baseUrl) throw new Error("LLMWIKI_BASE_URL environment variable not set.");
            if (!apiKey) throw new Error("LLMWIKI_API_KEY environment variable not set.");

            const action = data.action || 'search';

            if (action === 'page' || data.wiki_path) {
                const wikiPath = data.wiki_path;
                if (!wikiPath) throw new Error("Missing required argument: wiki_path");
                const result = await wikiPage(baseUrl, apiKey, wikiPath);
                output = { status: "success", result: result };
            } else {
                const query = data.query;
                if (!query) throw new Error("Missing required argument: query");
                const topK = parseInt(data.top_k, 10) || 5;
                const result = await wikiSearch(baseUrl, apiKey, query, topK);
                output = { status: "success", result: result };
            }

        } catch (e) {
            let errorMessage = e instanceof Error ? e.message : "An unknown error occurred.";
            output = { status: "error", error: `LLM Wiki Error: ${errorMessage}` };
        }

        process.stdout.write(JSON.stringify(output, null, 2));
    });
}

main().catch(error => {
    process.stdout.write(JSON.stringify({ status: "error", error: `Unhandled Plugin Error: ${error.message || error}` }));
    process.exit(1);
});
