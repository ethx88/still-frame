// Headless NSH test entry only. No requests or media files are required.
import { mount, signal, Text, View } from "nsh";
import { createProject, outputDuration, type Project } from "../Core/timeline.mjs";
import { Editor } from "./editor";

function Harness() {
  const p = signal(createProject({ duration: 12, events: [{ kind: "click", t: 5, x: 0.3, y: 0.7 }] },
    { camera: "camera.mov", mic: "mic.m4a" }));
  const message = signal("Ready");
  const draft = signal("");
  const revision = signal(0);
  const update = (changed: Project) => {
    // Simulate an immutable project round trip through the bridge.
    p.set(JSON.parse(JSON.stringify(changed))); draft.set("");
    revision.update(n => n + 1);
  };
  // Simulate a completed local job with one gap. Only these fixtures supply
  // synthetic motion; the editor always consumes the saved project path.
  const tracking = signal<{state:string; index?:number; message?:string}>({state:"idle"});
  const trackMask = (index: number, anchor?: number) => {
    const mask = p().masks![index], span = mask.end - mask.start;
    if (mask.width < 0.02) {
      tracking.set({state:"error", index, message:"Box too small."});
      return;
    }
    const shifted = Math.min(1 - mask.width, mask.x + 0.15);
    const path = {
      keyframes:[
        { t:mask.start, x:mask.x, y:mask.y },
        { t:mask.start + span*0.25, x:shifted, y:mask.y },
        { t:mask.start + span*0.75, x:mask.x, y:mask.y },
      ],
      lost:[{ start:mask.start + span*5/12, end:mask.start + span*7/12 }],
    };
    message.set("Track: " + index + " at " + anchor);
    tracking.set({state:"done", index});
    update({...p(), masks:p().masks!.map((m,i) => i === index ? {...m, tracking:path} : m)});
  };
  const state = () => [
    p().style.aspect, p().style.background, p().style.padding, p().style.showCursor, p().style.cameraPosition,
    p().style.micVolume, p().segments.length + " clips", p().zooms.length + " zooms", p().captions.length + " cues",
    outputDuration(p()).toFixed(2) + "s",
  ].join(" ");
  return (
    <View style={{ flex: 1 }}>
      <View style={{ height: 42 }}>
        <Text testID="fixture-state" accessibilityLabel={JSON.stringify({revision:revision(), project:p()})}>{state()}</Text>
        <Text>{message()}</Text>
      </View>
      <Editor project={p} update={update} tracking={tracking} trackMask={trackMask} report={(v: string) => message.set(v)}
        videoURL={() => "http://127.0.0.1:7462/media/source/test.mov"} previewURL={draft}
        previewMedia={() => draft.set("http://127.0.0.1:7462/media/preview/test.mp4")}
        regenerateZooms={() => update({ ...p(), zooms: [{ start: 4, end: 5, x: 0.33, y: 0.44, scale: 2 }] })}
        exportMedia={(kind: string) => message.set("Export: " + kind)}
        canTranscribe={() => true} transcribe={() => message.set("Transcribe")}
        exportSRT={() => message.set("Export: srt")} importSRT={(s: string) => message.set("Import: " + s)} />
    </View>
  );
}
mount(Harness);
