import { mount, signal } from "nsh";
import { createProject, type Project } from "../Core/timeline.mjs";
import { Editor } from "./editor";

function Harness() {
  const p=signal({...createProject({duration:48}),
    segments:Array.from({length:96},(_,i)=>({start:i*.5,end:i*.5+.25,rate:i<48?1:2}))});
  return <Editor project={p} update={(x:Project)=>p.set(x)}
    videoURL={()=>"http://127.0.0.1:7462/media/source/test.mov"} report={()=>{}} />;
}
mount(Harness);
