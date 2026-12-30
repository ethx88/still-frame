// Delay the real Editor's modal result to exercise ownership under state changes.
import { mount, signal, Text, View } from "nsh";
import { AlertDialog, type AlertDialogResult } from "nsh/base";
import { createProject, type Project } from "../Core/timeline.mjs";
import { Editor } from "./editor";

function Harness() {
  const original=createProject({duration:8,events:[]},{
    captions:[{start:1,end:3,text:"Alpha"},{start:5,end:6.5,text:"Beta"}],
  });
  const project=signal(original), busy=signal(false), mounted=signal(true), asked=signal(0), updates=signal(0);
  const profile=signal<"draft30"|"motion60">("draft30"), owner=signal<object|undefined>();
  let resolve:(result:AlertDialogResult)=>void=()=>{}, firstResolve:(result:AlertDialogResult)=>void=()=>{};
  AlertDialog.show=()=>new Promise<AlertDialogResult>(answer=>{
    if(!asked()) firstResolve=answer;
    asked.set(asked()+1); resolve=answer;
  });
  function hold(token:object){if(owner())return false;owner.set(token);return true;}
  function release(token:object){if(owner()===token)owner.set(undefined);}
  function update(value:Project){updates.set(updates()+1);project.set(value);}
  return <View style={{flex:1}}>
    <View style={{flexDirection:"row",gap:7}}>
      <Text>{"Asked "+asked()+"; updates "+updates()+"; saved "+project().captions[0].text+" / "+project().captions[1].text}</Text>
      <Text>{owner()?"Owner acquired":"Owner clear"}</Text>
      <View testID="toggle-job" onPress={()=>busy.set(!busy())}><Text>Job</Text></View>
      <View testID="toggle-profile" onPress={()=>profile.set(profile()==="draft30"?"motion60":"draft30")}><Text>Profile</Text></View>
      <View testID="replace-target" onPress={()=>project.set({...project(),captions:[project().captions[0],{...project().captions[1],text:"Replacement"}]})}><Text>Replace target</Text></View>
      <View testID="restore-target" onPress={()=>project.set(original)}><Text>Restore target</Text></View>
      <View testID="leave" onPress={()=>mounted.set(false)}><Text>Leave</Text></View>
      <View testID="return" onPress={()=>mounted.set(true)}><Text>Return</Text></View>
      <View testID="accept-old" onPress={()=>firstResolve({action:"discard"})}><Text>Old answer</Text></View>
      <View testID="accept" onPress={()=>resolve({action:"discard"})}><Text>Discard</Text></View>
      <View testID="unknown" onPress={()=>resolve({action:"yes"})}><Text>Other</Text></View>
    </View>
    <If when={mounted()}>
      <Editor project={project} update={update} busy={busy} report={()=>{}}
        holdCaptionNavigation={hold} releaseCaptionNavigation={release}
        videoURL={()=>"http://127.0.0.1:7462/media/source/test.mov"}
        previewURL={()=>"http://127.0.0.1:7462/media/source/test.mov"} draftProfile={profile} importSRT={async()=>undefined} />
    </If>
  </View>;
}
mount(Harness);
