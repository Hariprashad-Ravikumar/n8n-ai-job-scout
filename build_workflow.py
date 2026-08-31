import json
import os

PROJECT = os.path.dirname(os.path.abspath(__file__))

# Fixed so re-running this script updates the same n8n workflow instead of
# creating a new one each time (`n8n import:workflow` upserts by id).
WORKFLOW_ID = "qok4dBJhpXLZIxKz"

with open(f"{PROJECT}/ghost_filter.js") as f:
    ghost_filter_js = f.read().replace("__PROJECT_DIR__", PROJECT)

companies = [
    ("anthropic", "greenhouse", "Anthropic"),
    ("stripe", "greenhouse", "Stripe"),
    ("databricks", "greenhouse", "Databricks"),
    ("scaleai", "greenhouse", "Scale AI"),
    ("figma", "greenhouse", "Figma"),
    ("airbnb", "greenhouse", "Airbnb"),
    ("coinbase", "greenhouse", "Coinbase"),
    ("robinhood", "greenhouse", "Robinhood"),
    ("affirm", "greenhouse", "Affirm"),
    ("brex", "greenhouse", "Brex"),
    ("pinterest", "greenhouse", "Pinterest"),
    ("lyft", "greenhouse", "Lyft"),
    ("cloudflare", "greenhouse", "Cloudflare"),
    ("xai", "greenhouse", "xAI"),
    ("samsara", "greenhouse", "Samsara"),
    ("instacart", "greenhouse", "Instacart"),
    ("discord", "greenhouse", "Discord"),
    ("asana", "greenhouse", "Asana"),
    ("dropbox", "greenhouse", "Dropbox"),
    ("gitlab", "greenhouse", "GitLab"),
    ("elastic", "greenhouse", "Elastic"),
    ("mongodb", "greenhouse", "MongoDB"),
    ("toast", "greenhouse", "Toast"),
    ("squarespace", "greenhouse", "Squarespace"),
    ("wayve", "greenhouse", "Wayve"),
    ("tenstorrent", "greenhouse", "Tenstorrent"),
    ("mistral", "lever", "Mistral AI"),
    ("palantir", "lever", "Palantir"),
    ("zoox", "lever", "Zoox"),
    ("cerebras", "ashby", "Cerebras"),
    ("cohere", "ashby", "Cohere"),
    ("character", "ashby", "Character.AI"),
    ("lumaai", "ashby", "Luma AI"),
    ("elevenlabs", "ashby", "ElevenLabs"),
    ("suno", "ashby", "Suno"),
]

company_list_js = f"""const companies = {json.dumps([{"token": t, "ats": a, "company": c} for t, a, c in companies], indent=2)};

return companies.map(c => ({{ json: c }}));
"""

normalize_js = """const companyItems = $('Company List').all();
const inputItems = $input.all();
const output = [];

for (let i = 0; i < inputItems.length; i++) {
  const respItem = inputItems[i];
  const idx = (respItem.pairedItem && typeof respItem.pairedItem.item === 'number') ? respItem.pairedItem.item : i;
  const meta = companyItems[idx] ? companyItems[idx].json : {};
  const ats = meta.ats;
  const companyName = meta.company || meta.token || 'Unknown';
  const body = respItem.json;

  if (!body || body.error) continue;

  let jobs = [];

  if (ats === 'greenhouse') {
    jobs = (body.jobs || []).map(j => ({
      url: j.absolute_url,
      title: j.title,
      snippet: (j.content || '').replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ').trim().slice(0, 600)
    }));
  } else if (ats === 'lever') {
    const list = Array.isArray(body) ? body : [];
    jobs = list.map(j => ({
      url: j.hostedUrl,
      title: j.text,
      snippet: (j.descriptionPlain || j.description || '').replace(/\\s+/g, ' ').trim().slice(0, 600)
    }));
  } else if (ats === 'ashby') {
    jobs = (body.jobs || []).map(j => ({
      url: j.jobUrl || j.applyUrl,
      title: j.title,
      snippet: (j.descriptionPlain || '').replace(/\\s+/g, ' ').trim().slice(0, 600)
    }));
  }

  for (const j of jobs) {
    if (j.url && j.title) {
      output.push({ json: { url: j.url, title: j.title, company: companyName, snippet: j.snippet || '' } });
    }
  }
}

return output;
"""

relevance_js = f"""const fs = require('fs');
const prefs = JSON.parse(fs.readFileSync('{PROJECT}/resume_and_prefs.json', 'utf8'));

const terms = [...prefs.roles, ...prefs.keywords].map(t => t.toLowerCase());

const items = $input.all();
const relevant = [];

for (const item of items) {{
  const title = (item.json.title || '').toLowerCase();
  const snippet = (item.json.snippet || '').toLowerCase();
  const isRelevant = terms.some(t => title.includes(t) || snippet.includes(t));
  if (isRelevant) {{
    relevant.push(item);
  }}
}}

return relevant;
"""

filter_unseen_js = f"""const fs = require('fs');
const seenPath = '{PROJECT}/seen_urls.json';

let seen = [];
try {{
  seen = JSON.parse(fs.readFileSync(seenPath, 'utf8'));
}} catch (e) {{
  seen = [];
}}
const seenSet = new Set(seen);

const items = $input.all();
return items.filter(item => item.json.url && !seenSet.has(item.json.url));
"""

cap_batch_js = f"""const fs = require('fs');
const seenPath = '{PROJECT}/seen_urls.json';
const MAX_PER_RUN = 15;

const items = $input.all();
const batch = items.slice(0, MAX_PER_RUN);

let seen = [];
try {{
  seen = JSON.parse(fs.readFileSync(seenPath, 'utf8'));
}} catch (e) {{
  seen = [];
}}
const seenSet = new Set(seen);
for (const item of batch) {{
  if (item.json.url) seenSet.add(item.json.url);
}}
fs.writeFileSync(seenPath, JSON.stringify(Array.from(seenSet), null, 2));

return batch;
"""

build_prompt_js = f"""const fs = require('fs');

const prefs = JSON.parse(fs.readFileSync('{PROJECT}/resume_and_prefs.json', 'utf8'));
const template = fs.readFileSync('{PROJECT}/gemini_prompt.txt', 'utf8');

function replaceAll(str, search, repl) {{
  return str.split(search).join(repl);
}}

function renderPrompt(tpl, prefs, job) {{
  let rendered = tpl;
  rendered = replaceAll(rendered, "{{{{ $json.prefs.roles.join(', ') }}}}", prefs.roles.join(', '));
  rendered = replaceAll(rendered, "{{{{ $json.prefs.keywords.join(', ') }}}}", prefs.keywords.join(', '));
  rendered = replaceAll(rendered, "{{{{ $json.prefs.locations.join(', ') }}}}", prefs.locations.join(', '));
  rendered = replaceAll(rendered, "{{{{ $json.prefs.salary_floor }}}}", String(prefs.salary_floor));
  rendered = replaceAll(rendered, "{{{{ $json.prefs.no_list.join(', ') }}}}", prefs.no_list.join(', '));
  rendered = replaceAll(rendered, "{{{{ $json.prefs.resume_text }}}}", prefs.resume_text);
  rendered = replaceAll(rendered, "{{{{ $json.job.title }}}}", job.title || '');
  rendered = replaceAll(rendered, "{{{{ $json.job.company }}}}", job.company || '');
  rendered = replaceAll(rendered, "{{{{ $json.job.description || $json.job.snippet }}}}", job.description || job.snippet || '');
  return rendered;
}}

const items = $input.all();
const output = [];

for (const item of items) {{
  const job = item.json;
  const promptText = renderPrompt(template, prefs, job);
  output.push({{ json: {{ prefs, job, promptText }} }});
}}

return output;
"""

parse_gemini_js = """const promptItems = $('Build Gemini Prompt').all();
const items = $input.all();
const output = [];

for (let i = 0; i < items.length; i++) {
  const respItem = items[i];
  const idx = (respItem.pairedItem && typeof respItem.pairedItem.item === 'number') ? respItem.pairedItem.item : i;
  const orig = promptItems[idx] ? promptItems[idx].json : {};
  const job = orig.job || {};

  let geminiResult = null;
  let errorText = null;

  try {
    const resp = respItem.json;
    if (resp.error) {
      const msg = typeof resp.error === 'string' ? resp.error
        : (resp.error.message || JSON.stringify(resp.error));
      throw new Error(String(msg).slice(0, 300));
    }
    let text = resp.candidates[0].content.parts[0].text;
    text = text.trim();
    text = text.replace(/^```json\\s*/i, '').replace(/^```\\s*/, '').replace(/```\\s*$/, '');
    geminiResult = JSON.parse(text);
  } catch (e) {
    errorText = e.message || String(e);
  }

  output.push({ json: { job, gemini_result: geminiResult, gemini_error: errorText } });
}

return output;
"""

with open(f"{PROJECT}/markdown_appender.js") as f:
    appender_js = f.read().replace("__PROJECT_DIR__", PROJECT)

fetch_url_expr = (
    "={{ ({greenhouse: `https://api.greenhouse.io/v1/boards/${$json.token}/jobs?content=true`, "
    "lever: `https://api.lever.co/v0/postings/${$json.token}?mode=json`, "
    "ashby: `https://api.ashbyhq.com/posting-api/job-board/${$json.token}`})[$json.ats] }}"
)

def node(name, ntype, tv, params, pos, on_error=False):
    n = {
        "parameters": params,
        "type": ntype,
        "typeVersion": tv,
        "position": pos,
        "name": name,
    }
    if on_error:
        n["onError"] = "continueRegularOutput"
    return n

nodes = [
    node("Schedule Trigger", "n8n-nodes-base.scheduleTrigger", 1.4,
         {"rule": {"interval": [{"field": "hours", "hoursInterval": 12}]}},
         [0, 0]),
    node("Company List", "n8n-nodes-base.code", 2,
         {"jsCode": company_list_js},
         [220, 0]),
    node("Fetch Jobs", "n8n-nodes-base.httpRequest", 4.5,
         {"url": fetch_url_expr, "options": {}},
         [440, 0], on_error=True),
    node("Normalize", "n8n-nodes-base.code", 2,
         {"jsCode": normalize_js},
         [660, 0]),
    node("Relevance Filter", "n8n-nodes-base.code", 2,
         {"jsCode": relevance_js},
         [880, 0]),
    node("Ghost Filter", "n8n-nodes-base.code", 2,
         {"jsCode": ghost_filter_js},
         [1100, 0]),
    node("Filter Unseen", "n8n-nodes-base.code", 2,
         {"jsCode": filter_unseen_js},
         [1320, 0]),
    node("Cap Batch", "n8n-nodes-base.code", 2,
         {"jsCode": cap_batch_js},
         [1540, 0]),
    node("Build Gemini Prompt", "n8n-nodes-base.code", 2,
         {"jsCode": build_prompt_js},
         [1760, 0]),
    node("Call Gemini", "n8n-nodes-base.httpRequest", 4.5,
         {
             "method": "POST",
             "url": "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.6-flash:generateContent",
             "sendHeaders": True,
             "headerParameters": {
                 "parameters": [
                     {"name": "x-goog-api-key", "value": "={{$env.GEMINI_API_KEY}}"},
                     {"name": "Content-Type", "value": "application/json"}
                 ]
             },
             "sendBody": True,
             "specifyBody": "json",
             "jsonBody": "={{ { \"contents\": [ { \"parts\": [ { \"text\": $json.promptText } ] } ] } }}",
             "options": {
                 "batching": {
                     "batch": {
                         "batchSize": 1,
                         "batchInterval": 4000
                     }
                 }
             }
         },
         [1980, 0], on_error=True),
    node("Parse Gemini Response", "n8n-nodes-base.code", 2,
         {"jsCode": parse_gemini_js},
         [2200, 0]),
    node("Append to Tracker", "n8n-nodes-base.code", 2,
         {"jsCode": appender_js},
         [2420, 0]),
    # Lets `n8n execute --id ...` (and the UI's "Execute workflow" button) run
    # the pipeline on demand, independent of the 12h Schedule Trigger.
    node("Manual Trigger", "n8n-nodes-base.manualTrigger", 1,
         {},
         [0, 160]),
]

def conn(target):
    return {"main": [[{"node": target, "type": "main", "index": 0}]]}

order = [n["name"] for n in nodes if n["name"] != "Manual Trigger"]
connections = {}
for i in range(len(order) - 1):
    connections[order[i]] = conn(order[i + 1])
connections["Manual Trigger"] = conn("Company List")

workflow = {
    "id": WORKFLOW_ID,
    "name": "Job Search Pipeline",
    "active": False,
    "nodes": nodes,
    "connections": connections,
    "settings": {"executionOrder": "v1"},
}

with open(f"{PROJECT}/workflow.json", "w") as f:
    json.dump(workflow, f, indent=2)

print("wrote workflow.json with", len(nodes), "nodes")
