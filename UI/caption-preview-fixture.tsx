import { mount, signal, View } from "nsh";
import { createProject } from "../Core/timeline.mjs";
import { Editor } from "./editor";

function Harness() {
  const initial = createProject({duration:12,events:[]});
  const captions = [
    {start:0,end:.5,text:"First cue"},
    {start:.2,end:.9,text:"Second cue"},
    ...Array.from({length:72},(_,i)=>({start:1+i/8,end:1.18+i/8,text:"Cue "+i})),
  ];
  const project = signal({...initial,captions});
  const draft = signal("");
  return <View style={{flex:1}}>
    <Editor project={project} update={project.set} exportMedia={()=>{}} report={()=>{}}
      videoURL={()=>"http://127.0.0.1:7462/media/source/test.mov"} previewURL={draft}
      previewMedia={()=>draft.set("http://127.0.0.1:7462/media/preview/test.mp4")} />
  </View>;
}
mount(Harness);
