import { signal, computed, effect, untracked, View, Text, type GestureResponderEvent } from "nsh";
import { Input, Switch, type SelectItem } from "nsh/base";
import { Action, Label, Picker, Segments, ink, soft, edge, focus, accent, row, panel } from "./controls";

export type Source = {id:number; name:string; width:number; height:number};
type Device = {id:string; name:string};
export type Sources = {displays:Source[]; windows:Source[]; microphones:Device[]; cameras:Device[]};
export type StartRequest = {display?:number; window?:number; region?:number[]; fps:number; mic?:string; camera?:string; systemAudio:boolean};
type Mode = "Display"|"Window"|"Region";
type Box = {w:number;h:number};
const valid = (values:string[], target:Source|undefined) => {
  if (!target || values.length !== 4 || values.some(v => !/^\d{1,5}$/.test(v))) return false;
  const [x,y,w,h] = values.map(Number);
  return w >= 2 && h >= 2 && x + w <= target.width && y + h <= target.height;
};

function graphic(frame:Box, source?:Source) {
  const ratio = source ? source.width / Math.max(1,source.height) : 16 / 10;
  const w = Math.max(2, Math.min(frame.w, frame.h * ratio));
  return { w:Math.round(w), h:Math.max(2,Math.round(w/ratio)) };
}

// Proportional coordinate map, deliberately not a live preview. No captures before Record.
function AreaMap(p:{ mode:Mode; target?:Source; selection:string[]; set:(box:string[])=>void }) {
  const room = signal<Box>({w:320,h:180});
  const box = computed(() => graphic(room(),p.target));
  const display = () => p.target;
  const selectable = () => p.mode === "Region" && !!display();
  let anchor: number[]|null = null;
  function coord(e:GestureResponderEvent) {
    const src = display()!;
    return [Math.round(Math.min(1,Math.max(0,e.locationX / box().w))*src.width),
      Math.round(Math.min(1,Math.max(0,e.locationY / box().h))*src.height)];
  }
  function move(e:GestureResponderEvent) {
    if (!selectable() || !anchor) return;
    const [x0,y0] = anchor, [x1,y1] = coord(e);
    const w=Math.abs(x0-x1), h=Math.abs(y0-y1);
    if (w>=2 && h>=2) p.set([Math.min(x0,x1), Math.min(y0,y1), w, h].map(String));
  }
  const outline = () => {
    const [x,y,w,h] = p.selection.map(Number), src = display()!;
    return { left:x*box().w/src.width, top:y*box().h/src.height, width:w*box().w/src.width, height:h*box().h/src.height };
  };
  return (
    <View style={{ flex:1, minHeight:96, marginVertical:4, justifyContent:"center", alignItems:"center" }}
      onLayout={({bounds})=>room.set({w:Math.max(2,bounds.size.width-8),h:Math.max(2,bounds.size.height-8)})}>
      <View testID="coordinate-map" accessibilityLabel="Source layout"
        style={{ width:box().w, height:box().h, overflow:"hidden", borderRadius:8,
          backgroundImage:"linear-gradient(130deg, #fb9778 0%, #b26074 35%, #54406c 69%, #25274a 100%)",
          backgroundColor:"#514367", cursor:selectable()?"crosshair":"default", boxShadow:"0 8px 18px #08090d80" }}
        onStartShouldSetResponder={selectable}
        onResponderGrant={e=>{ if(selectable()) anchor = coord(e); return true; }}
        onResponderMove={move} onResponderRelease={e=>{ move(e); anchor=null; }} onResponderTerminate={()=>{anchor=null;}}>
        <View style={{ flex:1, pointerEvents:"none", alignItems:"center", justifyContent:"center" }}>
          <View style={{position:"absolute", left:"-13%", bottom:"-70%", width:"120%", height:"128%", borderRadius:300,
            backgroundImage:"linear-gradient(90deg, #221e42 0%, #714c86 65%, #c88194 100%)", transform:[{rotate:"-22deg"}]}} />
          <If when={p.mode === "Window"}>
            <View style={{ position:"absolute", top:0,left:0,right:0,height:20,backgroundColor:"#262432" }}>
              <View style={{...row, gap:4,paddingLeft:8,flex:1}}><Each of={["#fc7964","#f7be52","#72bd87"]}>{(c)=>
                <View style={{width:7,height:7,borderRadius:4,backgroundColor:c()}}/>
              }</Each></View>
            </View>
          </If>
          <If when={!selectable()}>
            <View style={{ paddingHorizontal:14, paddingVertical:9, backgroundColor:"#151521a8", borderRadius:10,maxWidth:"94%" }}>
              <Text style={{fontWeight:600, color:ink, fontSize:14,numberOfLines:1}}>
                {display() ? display()!.width + " × " + display()!.height + " pt" : "Source layout"}
              </Text>
            </View>
          </If>
          <If when={selectable() && valid(p.selection,display())}>
            <View style={{ position:"absolute", ...outline(), borderWidth:2, borderColor:ink, borderRadius:3,
              backgroundColor:"#ffffff15", boxShadow:"0 0 0 1200px #101018a8" }}>
              <Each of={[0,1,2,3]}>{(i)=>
                <View style={{ position:"absolute", top:i()<2?-2:"100%",left:i()%2===0?-2:"100%",
                  width:6,height:6,marginTop:-2,marginLeft:-2,borderRadius:1,backgroundColor:ink }}/>
              }</Each>
            </View>
          </If>
        </View>
      </View>
    </View>
  );
}

const deviceItems = (devices:Device[],kind:string):SelectItem[] => [
  {title:"Off",value:"off"}, {title:"Default " + kind,value:"default"},
  ...devices.filter(x=>x.id !== "default" && x.id !== "off").map(x=>({title:x.name,value:x.id}))
];

export function Recorder(p:{
  sources:Sources|null; disabled:boolean; loadSources:()=>void;
  start:(request:StartRequest,delay:number,source:string)=>void
}) {
  const mode=signal<Mode>("Display"), sourceID=signal("");
  const mic=signal("off"), camera=signal("off"), sound=signal(false), fps=signal("30 fps"), delay=signal("3 s");
  const choices=computed(() => mode()==="Window" ? p.sources?.windows ?? [] : p.sources?.displays ?? []);
  const current = computed(() => sourceID() ? choices().find(s=>String(s.id)===sourceID()) : choices()[0]);
  const audioScope = () => !current() ? null
    : mode()==="Region" ? "Region crops the picture, not system audio."
    : mode()==="Window" ? "May include sound from the app’s other windows."
    : null;
  const region=signal<string[]>(["0","0","0","0"]);
  const regionOK=()=>mode()!=="Region" || valid(region(),current());
  const micItems = computed(()=>deviceItems(p.sources?.microphones ?? [],"microphone"));
  const cameraItems = computed(()=>deviceItems(p.sources?.cameras ?? [],"camera"));
  const micOK = computed(()=>micItems().some(item=>item.value===mic()));
  const cameraOK = computed(()=>cameraItems().some(item=>item.value===camera()));
  const ready = () => !!current() && regionOK() && micOK() && cameraOK() && !p.disabled;

  // A refresh can reorder windows or unplug a camera. Pin the first source
  // once; do not silently switch to another window, mic or camera if lost.
  effect(()=>{
    const options=choices();
    untracked(()=>{
      if (!sourceID() && options.length) {
        sourceID.set(String(options[0].id));
        if (mode()==="Region") centerRegion();
      }
    });
  });

  function centerRegion() {
    const s = current();
    if (!s) return;
    const w = Math.round(s.width*.75), h = Math.round(s.height*.75);
    region.set([Math.floor((s.width-w)/2), Math.floor((s.height-h)/2), w, h].map(String));
  }
  function chooseMode(name:string) {
    if (name==="Region" && mode()==="Region") return;
    if ((name==="Window") !== (mode()==="Window")) sourceID.set("");
    mode.set(name as Mode);
    if (name==="Region") centerRegion();
  }
  function begin() {
    const s=current();
    if (!s || !ready()) return;
    const req:StartRequest = {
      ...(mode()==="Window" ? {window:s.id} : {display:s.id}),
      ...(mode()==="Region" ? {region:region().map(Number)} : {}),
      ...(mic()!=="off" ? {mic:mic()} : {}), ...(camera()!=="off" ? {camera:camera()} : {}),
      systemAudio:sound(), fps:parseInt(fps(),10)
    };
    p.start(req,parseInt(delay(),10)||0,mode() + "  ·  " + s.name);
  }

  return (
    <View style={{flex:1, justifyContent:"center",alignItems:"center",paddingHorizontal:38,paddingVertical:12}}>
      <View style={{width:"100%",maxWidth:950,flex:1,maxHeight:554,gap:18}}>
        <View style={{...row,justifyContent:"space-between"}}>
          <Text role="header" style={{fontSize:26,fontWeight:650,letterSpacing:-.7,color:ink}}>New recording</Text>
          <If when={!!p.sources}><Action label="Refresh sources" run={p.loadSources} disabled={p.disabled}/></If>
        </View>
        <View style={{...row,alignItems:"stretch",flex:1,gap:16}}>
          <View style={{...panel,flex:1,minWidth:0,gap:12}}>
            <Segments label="Source" selected={mode()} options={["Display","Window","Region"]} choose={chooseMode} disabled={p.disabled}/>
            <If when={!!p.sources} else={
              <View style={{flex:1,justifyContent:"center",alignItems:"center",gap:14}}>
                <View style={{width:90,height:60,borderColor:"#898c9d",borderWidth:3,borderRadius:8,alignItems:"center",justifyContent:"center"}}>
                  <View style={{width:20,height:20,borderRadius:10,backgroundColor:accent}} />
                </View>
                <Text style={{color:ink,fontSize:17,fontWeight:600}}>Choose what to record</Text>
                <Text style={{color:soft,fontSize:13,textAlign:"center",lineHeight:19,maxWidth:350}}>macOS may ask for Screen Recording access to list your displays and windows. Nothing is recorded yet.</Text>
                <Action label="Load sources" testID="load-sources" run={p.loadSources} disabled={p.disabled}/>
              </View>
            }>
              <Picker label="Recording source" testID="source-picker" value={String(current()?.id??"")}
                items={choices().map(s=>({ title:s.name + "   ·   " + s.width + " × " + s.height, value:String(s.id) }))}
                onChange={id=>{ sourceID.set(id); centerRegion(); }} placeholder={choices().length?"Select a source":"No sources available"}
                searchable={choices().length>7} disabled={p.disabled}/>
              <If when={!!current()} else={
                <View style={{flex:1, justifyContent:"center",alignItems:"center",gap:12}}>
                  <Text style={{fontSize:14,color:soft,textAlign:"center"}}>{choices().length
                    ? "The previous source is no longer available. Choose a new one."
                    : "Open a window or check Screen Recording permission, then refresh."}</Text>
                </View>
              }>
                <AreaMap mode={mode()} target={current()} selection={region()} set={region.set} />
                <If when={mode()==="Region"} else={<Label text="Layout only · dimensions in macOS points"/>}>
                  <View style={{...row,gap:8}}>
                    <Each of={["Left","Top","Width","Height"]}>{(label,i)=>
                      <View style={{flex:1,gap:4}}>
                        <Label text={label()}/>
                        <Input testID={"region-"+i()} accessibilityLabel={label()} value={region()[i()]} autoCorrect={false}
                          selectTextOnFocus={true} maxLength={5} onChange={({value})=>{
                            const next=region().slice(); next[i()]=value; region.set(next);
                          }}
                          style={{height:31,fontSize:13,paddingHorizontal:8,borderRadius:7,borderWidth:1,borderColor:regionOK()?edge:accent,color:ink,backgroundColor:"#101115"}}/>
                      </View>
                    }</Each>
                    <View style={{alignSelf:"flex-end"}}><Action label="Reset" run={centerRegion}/></View>
                  </View>
                  <Text style={{color:regionOK()?soft:"#ffab97",fontSize:12}}>
                    {regionOK()?"Drag on the layout or enter macOS points from the top left.":"Use whole numbers within the display, at least 2 × 2 pt."}
                  </Text>
                </If>
              </If>
            </If>
          </View>
          <View style={{...panel,width:332,justifyContent:"space-between",gap:11}}>
            <View style={{gap:6}}>
              <Label text={micOK()?"Microphone":"Microphone disconnected · select a device or Off"}/>
              <Picker label="Microphone" testID="microphone" disabled={!p.sources || p.disabled}
                items={micItems()} placeholder="Unavailable" value={mic()} onChange={mic.set}/>
            </View>
            <View style={{gap:6}}>
              <Label text={cameraOK()?"Camera":"Camera disconnected · select a device or Off"}/>
              <Picker label="Camera" testID="camera" disabled={!p.sources || p.disabled}
                items={cameraItems()} placeholder="Unavailable" value={camera()} onChange={camera.set}/>
            </View>
            <View style={{gap:5}}>
              <View style={{...row,justifyContent:"space-between"}}>
                <Text style={{fontSize:14,color:ink}}>System audio</Text>
                <Switch testID="system-audio" accessibilityLabel="System audio" checked={sound()} onChange={({checked})=>sound.set(checked)} disabled={p.disabled}
                  style={{width:37,height:22,justifyContent:"center"}} focusVisibleStyle={focus}
                  trackStyle={{...row,width:37,height:22,padding:2,borderRadius:11,
                    justifyContent:sound()?"flex-end":"flex-start",backgroundColor:sound()?accent:"#545761"}}
                  thumbStyle={{width:18,height:18,borderRadius:9,backgroundColor:ink}}/>
              </View>
              <If when={!!audioScope()}>
                <View style={{minHeight:16}}>
                  <If when={sound()}>
                    <Text testID="system-audio-scope" style={{fontSize:12,lineHeight:16,color:soft}}>{audioScope()}</Text>
                  </If>
                </View>
              </If>
            </View>
            <View style={{height:1,backgroundColor:edge}}/>
            <View style={{gap:7}}>
              <Label text="Capture frame rate"/>
              <Segments label="Capture" selected={fps()} options={["30 fps","60 fps"]} choose={fps.set} disabled={p.disabled}/>
            </View>
            <View style={{gap:7}}>
              <Label text="Countdown"/>
              <Segments label="Countdown" selected={delay()} options={["Off","3 s","5 s"]} choose={delay.set} disabled={p.disabled}/>
            </View>
            <Action testID="start" label="Start recording" strong large run={begin} disabled={!ready()}/>
          </View>
        </View>
      </View>
    </View>
  );
}
