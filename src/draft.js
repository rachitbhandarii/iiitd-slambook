const DB='slam-book-draft', STORE='draft', KEY='current';
let queue=Promise.resolve();
function open(){return new Promise((resolve,reject)=>{const request=indexedDB.open(DB,1);request.onupgradeneeded=()=>request.result.createObjectStore(STORE);request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error)})}
export async function loadDraft(){const db=await open();try{return await new Promise((resolve,reject)=>{const transaction=db.transaction(STORE,'readonly');const request=transaction.objectStore(STORE).get(KEY);request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error)})}finally{db.close()}}
function write(operation){const work=queue.then(async()=>{const db=await open();try{await new Promise((resolve,reject)=>{const transaction=db.transaction(STORE,'readwrite');operation(transaction.objectStore(STORE));transaction.oncomplete=()=>resolve();transaction.onerror=()=>reject(transaction.error);transaction.onabort=()=>reject(transaction.error)})}finally{db.close()}});queue=work.catch(()=>{});return work}
export function saveDraft(value){return write(store=>store.put(value,KEY))}
export function clearDraft(){return write(store=>store.delete(KEY))}
