import {useEffect,useState} from 'react';

// Keep original uploads intact; convert only when a browser cannot preview HEIC.
export function usePhotoPreview(file){
  const [url,setUrl]=useState('');const [previewError,setPreviewError]=useState('');
  useEffect(()=>{
    let cancelled=false;let objectUrl='';setUrl('');setPreviewError('');
    if(!file)return;
    async function prepare(){
      let blob=file;let candidate=URL.createObjectURL(blob);
      const canDisplay=await new Promise(resolve=>{const image=new Image();image.onload=()=>resolve(true);image.onerror=()=>resolve(false);image.src=candidate});
      if(!canDisplay){
        URL.revokeObjectURL(candidate);
        if(!/\.heic$|\.heif$/i.test(file.name)&&!/^image\/hei[cf]$/i.test(file.type))throw new Error('Unsupported photo');
        const {default:heic2any}=await import('heic2any');
        const converted=await heic2any({blob:file,toType:'image/jpeg',quality:0.85});
        blob=Array.isArray(converted)?converted[0]:converted;
        candidate=URL.createObjectURL(blob);
      }
      if(cancelled){URL.revokeObjectURL(candidate);return}
      objectUrl=candidate;setUrl(candidate);
    }
    prepare().catch(()=>{if(!cancelled)setPreviewError('Could not preview this photo. Please try another image.')});
    return()=>{cancelled=true;if(objectUrl)URL.revokeObjectURL(objectUrl)};
  },[file]);
  return {url,previewError};
}
