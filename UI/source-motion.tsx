import { cleanup, effect, signal, Text, untracked, View } from "nsh";
import { Action, C, Hint, Section, clock, mono, ring, row } from "./editor-controls";

export type MotionReport = {samples:number; intervals:number; longIntervals:number;
  meanMs:number|null; worstMs:number|null; worstAt:number|null};
export type MotionHandle = {result:Promise<MotionReport>; cancel:()=>void};
type Target = 30|60;

// Keep these two choices as buttons: Tab reaches each one, and Space or
// Return chooses it. NSH exposes "pressed" to assistive technology for
// buttons; "selected" alone does not surface on a Web button.
function MotionTarget(props:{fps:Target; pressed:boolean; choose:()=>void}) {
  const label=props.fps+" fps";
  return (
    <View testID={"motion-fps-"+props.fps} role="button" accessibilityLabel={label}
      accessibilityState={{pressed:props.pressed}} onPress={props.choose}
      hoverStyle={{opacity:0.82}} activeStyle={{opacity:0.6}} focusVisibleStyle={ring}
      style={{flex:1,minWidth:0,height:31,justifyContent:"center",alignItems:"center",borderRadius:7,
        paddingHorizontal:10,cursor:"pointer",backgroundColor:props.pressed ? "#55332f" : C.key}}>
      <Text style={{fontSize:12,fontWeight:"600",numberOfLines:1,color:props.pressed ? C.warm : C.label}}>{label}</Text>
    </View>
  );
}

function sourceTime(seconds:number) {
  const ms=Math.round(seconds*1000);
  return clock(Math.floor(ms/1000),false)+"."+String(ms%1000).padStart(3,"0");
}

export function SourceMotion(props:{
  source:()=>boolean; available:()=>boolean; identity:()=>string;
  range:()=>[number,number]; run:(fps:Target,startUs:number,endUs:number)=>MotionHandle;
  jump:(at:number)=>void;
}) {
  const target=signal<Target|null>(null);
  const pending=signal(false), summary=signal<MotionReport|null>(null), message=signal("");
  let current:MotionHandle|null=null;
  const interval=()=>{
    const [a,b]=props.range();
    return [Math.round(a*1e6),Math.round(b*1e6)] as const;
  };
  const key=()=>[props.source(),props.identity(),target(),...interval()].join(":");
  const valid=()=>{ const [a,b]=interval(); return b>a && b-a<=30e6; };
  const canCheck=()=>props.source() && props.available() && !!props.identity() && valid() && !!target() && !pending();
  function clear() {
    current?.cancel(); current=null;
    pending.set(false); summary.set(null); message.set("");
  }
  // A normal status heartbeat replaces the parent status object even when
  // its source epoch is unchanged. Only an actual selection change is stale.
  let selectedKey=key();
  effect(()=>{
    const next=key();
    if (next===selectedKey) return;
    selectedKey=next;
    untracked(clear);
  });
  cleanup(()=>{current?.cancel();current=null;});
  async function check() {
    const fps=target();
    if (!fps || !canCheck()) return;
    const [a,b]=interval(), identity=key();
    pending.set(true); summary.set(null); message.set("");
    const handle=current=props.run(fps,a,b);
    try {
      const result=await handle.result;
      if (current===handle && key()===identity) summary.set(result);
    } catch (error) {
      if (current===handle && key()===identity)
        message.set(error instanceof Error ? error.message : "Could not check this Source.");
    } finally {
      if (current===handle) {current=null;pending.set(false);}
    }
  }
  const showMs=(v:number|null)=>v===null?"—":v.toFixed(2)+" ms";
  const displayRange=()=>{const [a,b]=interval();return sourceTime(a/1e6)+" – "+sourceTime(b/1e6);};
  return (
    <Section title="Motion check" note="Source">
      <Hint text="Check the saved screen recording. No Draft or export is created." />
      <If when={props.source()} else={<Hint text="Switch to Source to check the original recording." />}>
        <Text testID="motion-range" style={{...mono,color:C.label}}>{"In / Out: "+displayRange()}</Text>
        <Hint text="Only gaps between two frame times inside In / Out count." />
        <If when={!valid()}><Hint text="Set In and Out around a motion range of up to 30 seconds." /></If>
        <Hint text="Select the target used when recording." />
        <View style={row}>
          <MotionTarget fps={30} pressed={target()===30} choose={()=>target.set(30)} />
          <MotionTarget fps={60} pressed={target()===60} choose={()=>target.set(60)} />
        </View>
        <View style={row}>
          <Action id="motion-check" grow tone="primary" label="Check motion" disabled={!canCheck()} run={()=>{void check();}} />
          <If when={pending()}><Action id="motion-cancel" label="Cancel" run={clear} /></If>
        </View>
        <If when={pending()}>
          <Text testID="motion-pending" accessibilityLiveRegion="polite" style={{fontSize:12,color:C.quiet}}>Reading original timestamps…</Text>
        </If>
        <If when={!!message()}>
          <Text testID="motion-error" accessibilityLiveRegion="polite" style={{fontSize:12,color:C.warm}}>{message()}</Text>
        </If>
        <If when={!!summary()}>
          <View testID="motion-result" accessibilityLiveRegion="polite"
            style={{gap:8,padding:10,borderRadius:8,backgroundColor:C.field,borderWidth:1,borderColor:C.line}}>
            <If when={!!summary()?.intervals} else={<Hint text="Not enough recorded samples in this range to measure an interval." />}>
              <View style={{...row,justifyContent:"space-between"}}>
                <Text style={{fontSize:12,color:C.quiet}}>Mean interval</Text>
                <Text testID="motion-mean" style={{...mono,color:C.label}}>{showMs(summary()?.meanMs??null)}</Text>
              </View>
              <View style={{...row,justifyContent:"space-between"}}>
                <Text style={{fontSize:12,color:C.quiet}}>Longest interval</Text>
                <Text testID="motion-worst" style={{...mono,color:C.label}}>{showMs(summary()?.worstMs??null)}</Text>
              </View>
              <Text testID="motion-count" style={{fontSize:12,color:C.quiet}}>
                {(summary()?.longIntervals??0)+" long of "+(summary()?.intervals??0)+" intervals"}
              </Text>
              <Action small id="motion-worst-jump" label={"Go to "+sourceTime(summary()?.worstAt??0)}
                run={()=>{const at=summary()?.worstAt;if(at!==null&&at!==undefined&&props.source())props.jump(at);}} />
            </If>
          </View>
        </If>
        <Hint text="A long interval exceeds 1.5× the target period. A static screen can pause naturally; these are not dropped-frame counts." />
      </If>
    </Section>
  );
}
