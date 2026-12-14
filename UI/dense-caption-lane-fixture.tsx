import {mount,signal,View} from "nsh";
import {createProject} from "../Core/timeline.mjs";
import {Editor} from "./editor";
const count=3000;
function Harness(){
 const captions=Array.from({length:count},(_,i)=>({start:i*.5,end:i*.5+.62,text:"Cue "+i}));
 const project=signal({...createProject({duration:count/2+.5,events:[]}),captions});
 return <View style={{flex:1}}><Editor project={project} update={project.set} report={()=>{}}
  videoURL={()=>"http://127.0.0.1:7462/media/source/test.mov"} exportMedia={()=>{}} /></View>;
}
mount(Harness);
