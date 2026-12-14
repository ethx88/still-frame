// Test the real Editor while a platform dialog's answer is in flight.
// This test-only surface can change state behind the delayed response.
import { mount, signal, Text, View } from "nsh";
import { AlertDialog, type AlertDialogResult } from "nsh/base";
import { createProject, type Project } from "../Core/timeline.mjs";
import { Editor } from "./editor";

function Harness() {
  const project=signal(createProject({duration:8,events:[]},{
    captions:[{start:1,end:3,text:"Original"}],
  }));
  const busy=signal(false), mounted=signal(true), asked=signal(0), updates=signal(0);
  let resolve:(result:AlertDialogResult)=>void=()=>{};
  AlertDialog.show=()=>new Promise<AlertDialogResult>(answer=>{
    asked.set(asked()+1);
    resolve=answer;
  });
  function update(value:Project){updates.set(updates()+1);project.set(value);}
  return <View style={{flex:1}}>
    <View style={{flexDirection:"row",gap:10}}>
      <Text>{"Asked "+asked()+"; updates "+updates()+"; saved "+project().captions[0].text}</Text>
      <View testID="toggle-job" onPress={()=>busy.set(!busy())}><Text>Job</Text></View>
      <View testID="external" onPress={()=>project.set({...project(),title:"changed"})}><Text>Edit</Text></View>
      <View testID="leave" onPress={()=>mounted.set(false)}><Text>Leave</Text></View>
      <View testID="accept" onPress={()=>resolve({action:"discard"})}><Text>Discard</Text></View>
      <View testID="unknown" onPress={()=>resolve({action:"yes"})}><Text>Other</Text></View>
    </View>
    <If when={mounted()}>
      <Editor project={project} update={update} busy={busy} report={()=>{}}
        videoURL={()=>"http://127.0.0.1:7462/media/source/test.mov"} />
    </If>
  </View>;
}
mount(Harness);

