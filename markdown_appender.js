const fs = require('fs');

const trackerPath = '__PROJECT_DIR__/tracker.md';
const items = $input.all();

for (const item of items) {
  const job = item.json.job;
  const geminiResult = item.json.gemini_result;
  const geminiError = item.json.gemini_error;

  const title = job.title || "Unknown Title";
  const company = job.company || "Unknown Company";
  const url = job.url || "";

  let status, score, salary, location, notes;

  if (geminiError || !geminiResult) {
    status = "Error - Review";
    score = "N/A";
    salary = "Unknown";
    location = "Unknown";
    notes = geminiError || "Gemini response missing/unparsable";
  } else {
    status = "New";
    score = geminiResult.fit_score || "N/A";
    salary = geminiResult.extracted_salary || "Unknown";
    location = geminiResult.remote_status || "Unknown";
    notes = geminiResult.notes || "";
  }

  const row = `| ${status} | ${title} | ${company} | ${score} | ${salary} | ${location} | [Link](${url}) | ${notes} |\n`;

  fs.appendFileSync(trackerPath, row);
}

return items;
