// Synthetic headless entry. No network is needed for timecode routing.
import { mount, signal } from "nsh";
import { createProject, type Project } from "../Core/timeline.mjs";
import { Editor } from "./editor";
function Harness() {
  const p = signal({
    ...createProject({duration:48}),
    segments:Array.from({length:96},(_,i)=>({start:i*.5,end:i*.5+.25,rate:1})),
  });
  const preview=signal("");
  return <Editor project={p} update={(changed:Project)=>{p.set(changed);preview.set("");}}
    videoURL={()=>"http://127.0.0.1:7462/media/source/test.mov"} previewURL={preview}
    previewMedia={()=>preview.set("http://127.0.0.1:7462/media/preview/test.mp4")}
    report={()=>{}} />;
}
mount(Harness);
