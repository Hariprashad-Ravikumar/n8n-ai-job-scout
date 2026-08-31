const fs = require('fs');

// Read blocklist
const blocklistPath = '__PROJECT_DIR__/blocklist.json';
const blocklist = JSON.parse(fs.readFileSync(blocklistPath, 'utf8'));

// n8n returns an array of items
const items = $input.all();
const validJobs = [];

for (const item of items) {
  const job = item.json;
  const title = (job.title || '').toLowerCase();
  const company = (job.company || '').toLowerCase();
  const description = (job.snippet || job.description || '').toLowerCase();
  const url = job.url || '';

  let isGhost = false;

  // 1. Check Company Blocklist
  if (blocklist.companies.some(c => company.includes(c.toLowerCase()) || title.includes(c.toLowerCase()))) {
    isGhost = true;
  }

  // 2. Check Keywords
  if (!isGhost && blocklist.keywords.some(k => title.includes(k.toLowerCase()) || description.includes(k.toLowerCase()))) {
    isGhost = true;
  }

  // 3. (Optional) Check reposted threshold - would require querying SQLite for date_added of similar titles, 
  // but for now we skip this item if it failed 1 and 2.

  if (!isGhost) {
    validJobs.push({ json: job });
  }
}

return validJobs;
