const endpoint = import.meta.env.VITE_SUBMISSION_URL || '/api/responses';

export function standaloneHtml(markup) {
  const css = [...document.styleSheets].map(sheet => {
    try { return [...sheet.cssRules].map(rule => rule.cssText).join('\n'); }
    catch { return ''; }
  }).join('\n');
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>A slam book memory</title><style>${css.replace(/<\/style/gi, '<\\/style')}</style></head><body class="keepsake-replica">${markup}</body></html>`;
}

export async function submitResponse({answers, photo, memory, signature, html, submissionId}) {
  if (import.meta.env.VITE_CHUNKED_UPLOAD === 'true') {
    return submitChunked({answers, photo, memory, signature, html, submissionId});
  }
  const payload = new FormData();
  payload.append('answers', JSON.stringify(answers));
  payload.append('idempotency_key', submissionId);
  if (photo) payload.append('college_picture', photo, photo.name);
  if (memory) payload.append('shared_picture', memory, memory.name);
  if (signature) payload.append('shirt_signature', await (await fetch(signature)).blob(), 'shirt-signature.png');
  payload.append('response_html', new Blob([html], {type:'text/html;charset=utf-8'}), 'response.html');
  const response = await fetch(endpoint, {method:'POST', body:payload});
  if (!response.ok) {
    let detail='';
    try { const body=await response.json(); if(typeof body.detail==='string') detail=body.detail; } catch {}
    throw new Error(detail || `Submission failed (${response.status}). Please try again.`);
  }
  return await response.json();
}


// Each request is below Vercel's request body limit. Keep the local draft until
// the server confirms both storage and email delivery.
async function submitChunked({answers, photo, memory, signature, html, submissionId}) {
  const base = endpoint.replace(/\/api\/responses\/?$/, '');
  const signatureBlob = signature ? await (await fetch(signature)).blob() : null;
  const uploads = {college_picture:photo, shared_picture:memory, shirt_signature:signatureBlob, response_html:new Blob([html], {type:'text/html;charset=utf-8'})};
  const jsonRequest = async (url, body) => {
    const response = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
    if (!response.ok) { let detail; try { detail=(await response.json()).detail; } catch {} throw new Error(typeof detail==='string' ? detail : 'Upload failed. Please retry.'); }
    return response.json();
  };
  for (const [kind, file] of Object.entries(uploads)) {
    if (!file) continue;
    const {ticket} = await jsonRequest(`${base}/api/uploads/start`, {idempotency_key:submissionId,full_name:answers.full_name,kind,size:file.size});
    let offset=0;
    while (offset < file.size) {
      const chunk=file.slice(offset, Math.min(offset+3*1024*1024,file.size));
      const response=await fetch(`${base}/api/uploads/chunk`, {method:'PUT', headers:{'X-Upload-Ticket':ticket,'X-Upload-Offset':String(offset),'Content-Type':'application/octet-stream'},body:chunk});
      if (!response.ok) throw new Error('Photo upload failed. Please try submitting again.');
      const result=await response.json();
      const next=result.complete ? file.size : result.next_offset;
      if (!Number.isInteger(next) || next<=offset || next>file.size) throw new Error('Upload could not resume. Please try again.');
      offset=next;
    }
  }
  return jsonRequest(`${base}/api/uploads/finish`, {idempotency_key:submissionId, answers});
}
