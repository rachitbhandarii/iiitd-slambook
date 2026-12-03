const endpoint = import.meta.env.VITE_SUBMISSION_URL || '/api/responses';

export function standaloneHtml(markup) {
  const css = [...document.styleSheets].map(sheet => {
    try { return [...sheet.cssRules].map(rule => rule.cssText).join('\n'); }
    catch { return ''; }
  }).join('\n');
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>A slam book memory</title><style>${css.replace(/<\/style/gi, '<\\/style')}</style></head><body class="keepsake-replica">${markup}</body></html>`;
}

export async function submitResponse({answers, photo, memory, signature, html, submissionId}) {
  const payload = new FormData();
  payload.append('answers', JSON.stringify(answers));
  payload.append('idempotency_key', submissionId);
  payload.append('college_picture', photo, photo.name);
  payload.append('shared_picture', memory, memory.name);
  const signatureBlob = await (await fetch(signature)).blob();
  payload.append('shirt_signature', signatureBlob, 'shirt-signature.png');
  payload.append('response_html', new Blob([html], {type:'text/html;charset=utf-8'}), 'response.html');
  const response = await fetch(endpoint, {method:'POST', body:payload});
  if (!response.ok) {
    let detail='';
    try { const body=await response.json(); if(typeof body.detail==='string') detail=body.detail; } catch {}
    throw new Error(detail || `Submission failed (${response.status}). Please try again.`);
  }
  return await response.json();
}
