// 256 KiB bounds both the SDK read and our decode, below 2,000,000
// UTF-16 code units and the 8,000,000-byte JSON limit even at sixfold
// escaping plus the request wrapper. Paste still uses its existing limits.
export const SRT_PICK_BYTES=256*1024;
export const SRT_PICK_OPTIONS={multiple:false,limit:1,maxSize:SRT_PICK_BYTES,
  filters:[{name:"SubRip subtitles",extensions:["srt"]}]};

export class SrtFileError extends Error {}

interface SelectedFile {
  name:string;
  size:number;
  status:string;
  file:{size:number;arrayBuffer:()=>Promise<ArrayBuffer>} | null;
}

export async function decodeSelectedSrt(picked:SelectedFile[]):Promise<string|null> {
  if(!Array.isArray(picked) || picked.length>1) throw new SrtFileError("Choose one SRT file.");
  if(!picked.length) return null;
  const item=picked[0];
  if(!item || typeof item.name!=="string" || !/\.srt$/i.test(item.name))
    throw new SrtFileError("Choose a file ending in .srt.");
  if(item.status==="tooLarge" || item.size>SRT_PICK_BYTES)
    throw new SrtFileError("The SRT file exceeds 256 KiB.");
  if(item.status!=="read" || !Number.isSafeInteger(item.size) || item.size<0 ||
      !item.file || item.file.size!==item.size)
    throw new SrtFileError("The SRT file could not be read.");
  const bytes=await item.file.arrayBuffer();
  if(bytes.byteLength!==item.size) throw new SrtFileError("The SRT file changed while reading.");
  let content:string;
  try { content=new TextDecoder("utf-8",{fatal:true}).decode(bytes); }
  catch { throw new SrtFileError("Choose an SRT file saved as UTF-8."); }
  if(!content.trim()) throw new SrtFileError("The SRT file is empty.");
  return content;
}
