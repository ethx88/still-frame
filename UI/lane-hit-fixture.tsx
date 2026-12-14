import { mount, signal } from "nsh";
import { createProject, type Project } from "../Core/timeline.mjs";
import { Editor } from "./editor";

function Harness() {
  // 128 separated groups, one wide singleton and overlapping narrow cues.
  const segments = Array.from({length:128}, (_,i) => ({start:i, end:i+.75, rate:i<64?1:2}));
  const captions = Array.from({length:640}, (_,i) => {
    const start = Math.floor(i/5) + i%5/8;
    return {start, end:start+(i===320 ? .9375 : .1875), text:"Cue "+i};
  });
  const project = signal<Project>({...createProject({duration:128}), segments, captions});
  return <Editor project={project} update={project.set} report={()=>{}}
    videoURL={()=>"http://127.0.0.1:7462/media/source/test.mov"} />;
}
mount(Harness);
