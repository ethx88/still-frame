import { Text, View, type ViewRef } from "nsh";
import { Button, Select, type SelectItem } from "nsh/base";

export const ink = "#f8f9fb", soft = "#a6acb9", accent = "#ff7357", edge = "#32343c";
export const row = { flexDirection: "row", alignItems: "center" } as const;
export const focus = { outlineColor: "#ffad96", outlineWidth: 2, outlineOffset: 2 } as const;
export const panel = {
  backgroundColor: "#1a1b20", borderWidth: 1, borderColor: edge, borderRadius: 16, padding: 20
} as const;

export function Action(p: {
  label: string; run: () => void; disabled?: boolean; strong?: boolean;
  testID?: string; large?: boolean; selected?: boolean; hint?: string; accessibilityLabel?: string; buttonRef?: (node: ViewRef) => void
}) {
  return (
    <Button ref={node=>p.buttonRef?.(node)} testID={p.testID} accessibilityLabel={p.accessibilityLabel ?? p.label} accessibilityHint={p.hint}
      disabled={!!p.disabled} selected={!!p.selected} onPress={() => p.run()}
      hoverStyle={{ backgroundColor: p.strong ? "#ff9279" : "#40434e" }}
      activeStyle={{ opacity: 0.75 }} disabledStyle={{ opacity: 0.45 }} focusVisibleStyle={focus}
      style={{
        ...row, justifyContent:"center", gap:8, minHeight: p.large ? 44 : 32, borderRadius:p.large ? 11 : 8,
        paddingHorizontal:p.large ? 20 : 12, backgroundColor:p.strong ? accent : p.selected ? "#4d302a" : "#2a2b32"
      }}>
      <Text style={{ numberOfLines:1, fontWeight:600, fontSize:p.large ? 15 : 13, color:p.strong ? "#27110d" : p.selected ? "#ffaf99" : ink }}>{p.label}</Text>
    </Button>
  );
}

export function Label(p: { text: string }) {
  return <Text style={{ fontSize:12, fontWeight:550, color:soft }}>{p.text}</Text>;
}

export function Picker(p: {
  value: string; items: SelectItem[]; label: string; onChange:(value:string)=>void;
  width?: number; disabled?: boolean; placeholder?: string; searchable?:boolean; testID?:string;
  visualContext?: string
}) {
  const selected = () => p.items.find(o => o.value === p.value)?.title ?? p.placeholder ?? "Select…";
  return (
    <Select accessibilityLabel={p.label} testID={p.testID}
      items={p.items} value={p.value} disabled={!!p.disabled || !p.items.length}
      onChange={({value}) => { if(value !== null) p.onChange(value); }}
      style={{ minHeight:34, borderRadius:8, borderWidth:1, borderColor:"#373a44", backgroundColor:"#25262e",
        opacity: p.disabled || !p.items.length ? 0.56 : 1, width: p.width ?? "100%" }}
      hoverStyle={{ backgroundColor:"#30323a" }} focusVisibleStyle={focus}
      popupStyle={{ padding:5, borderWidth:1, borderColor:"#454754", borderRadius:10, backgroundColor:"#24252e", boxShadow:"0 10px 32px #0007" }}
      listStyle={{ maxHeight:240 }}
      itemClass="rounded-md px-2.5 py-2 text-[13px] text-[#f8f9fb] selected:bg-[#4d302a] focus:bg-[#414450]"
      searchable={!!p.searchable} searchPlaceholder="Filter…" searchAccessibilityLabel={"Find " + p.label}
      searchStyle={{ height:34, color:ink, paddingHorizontal:8, fontSize:13, backgroundColor:"#17181d", borderRadius:7, marginBottom:4 }}
      trigger={
        <View style={{ ...row, gap:7, flex:1, paddingHorizontal:11 }}>
          {p.visualContext ? <View style={{ flex:1, minWidth:0 }}>
            <Text accessibilityElementsHidden style={{ numberOfLines:1, fontSize:11, lineHeight:12, color:soft }}>
              {p.visualContext}
            </Text>
            <Text style={{ numberOfLines:1, fontSize:13, lineHeight:15, color:ink }}>{selected()}</Text>
          </View> : <Text style={{ numberOfLines:1, flex:1, fontSize:13, color:ink }}>{selected()}</Text>}
          <Text style={{ color:soft, fontSize:12 }}>▾</Text>
        </View>
      } />
  );
}

export function Segments(p:{ options:string[]; selected:string; choose:(s:string)=>void; disabled?:boolean; label:string }) {
  return (
    <View role="group" accessibilityLabel={p.label} style={{...row, gap:3, padding:3, backgroundColor:"#111216", borderRadius:10}}>
      <Each of={p.options}>{(option) =>
        <Button onPress={() => p.choose(option())} selected={option() === p.selected}
          disabled={!!p.disabled} accessibilityLabel={option()} testID={p.label + "-" + option()}
          hoverStyle={{ backgroundColor:"#353842" }} focusVisibleStyle={focus} activeStyle={{ opacity:0.75 }}
          style={{ flex:1, alignItems:"center", justifyContent:"center", minHeight:29, borderRadius:7,
            backgroundColor:option() === p.selected ? "#3b3c45" : "#111216" }}>
          <Text style={{ color:option() === p.selected ? ink : soft, fontWeight:560, fontSize:13 }}>{option()}</Text>
        </Button>
      }</Each>
    </View>
  );
}

export function clockText(seconds:number) {
  const time = Math.max(0, Math.floor(seconds || 0));
  const h = Math.floor(time / 3600), m = Math.floor(time / 60) % 60, s = time % 60;
  return [String(h).padStart(2,"0"),String(m).padStart(2,"0"),String(s).padStart(2,"0")].join(":");
}
